"""Cliente HTTP robusto (o `Cliente` do BELUGA, sem domínio).

Regras que valem para toda requisição:

1. User-Agent identificado (`src.config.USER_AGENT`), com link do projeto.
2. robots.txt respeitado, lido uma vez por host. Caminho proibido levanta
   `BloqueadoPorRobots` sem tocar na URL; `Crawl-Delay` vira intervalo mínimo.
   robots.txt ausente (4xx) libera o host; robots.txt que não responde (5xx,
   rede) bloqueia, porque na dúvida não se coleta. Para API pública feita para
   consumo automatizado, passe `respeitar_robots=False` ou
   `robots_inacessivel_bloqueia=False`, explicitamente.
3. Taxa limitada: `intervalo_minimo` por host e, opcionalmente, um
   `LimiteTaxa` compartilhado (janelas, concorrência).
4. Falha transitória (rede, 429, 5xx, corpo inválido com HTTP 200) é
   retentada com espera exponencial. 4xx falha na hora.

Fontes externas devolvem erro com HTTP 200. `validar_corpo` recebe o JSON já
decodificado e levanta `FalhaTransitoria` quando o corpo é um erro disfarçado;
`erro_na_chave_error` é o caso do ArcGIS (`{"error": ...}`).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests

from src.config import USER_AGENT
from src.limite_taxa import LimiteTaxa

logger = logging.getLogger(__name__)

STATUS_RETENTAVEIS = {429, 500, 502, 503, 504}
_INACESSIVEL = "inacessivel"


class ColetaError(RuntimeError):
    """A fonte não entregou o dado (fora do ar, vazia, truncada, formato mudou)."""


class BloqueadoPorRobots(ColetaError):
    """O robots.txt do host proíbe o caminho para o nosso User-Agent."""


class HostSemResposta(ColetaError):
    """O host não respondeu nem ao robots.txt (fora do ar ou inacessível daqui)."""


class FalhaTransitoria(Exception):
    """Falha que vale tentar de novo."""


def erro_na_chave_error(corpo: Any) -> None:
    """Validador do ArcGIS: erro transitório chega com HTTP 200 e `{"error": ...}`."""
    if isinstance(corpo, dict) and "error" in corpo:
        raise FalhaTransitoria(f"serviço devolveu erro: {corpo['error']}")


def _base(url: str) -> str:
    partes = urlsplit(url)
    return f"{partes.scheme}://{partes.netloc}"


class Cliente:
    def __init__(
        self,
        session: requests.Session | None = None,
        timeout: float = 120.0,
        max_tentativas: int = 5,
        backoff: float = 5.0,
        user_agent: str = USER_AGENT,
        limite: LimiteTaxa | None = None,
        respeitar_robots: bool = True,
        robots_inacessivel_bloqueia: bool = True,
        timeout_robots: float = 20.0,
        dormir: Callable[[float], None] = time.sleep,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = user_agent
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_tentativas = max_tentativas
        self.backoff = backoff
        self.limite = limite
        self.respeitar_robots = respeitar_robots
        self.robots_inacessivel_bloqueia = robots_inacessivel_bloqueia
        self.timeout_robots = timeout_robots
        self._dormir = dormir
        self._relogio = relogio
        # None = host sem robots.txt; _INACESSIVEL = não respondeu.
        self._robots: dict[str, RobotFileParser | str | None] = {}
        self._ultima: dict[str, float] = {}

    # ------------------------------------------------------------ robots.txt
    def _robots_do_host(self, base: str) -> RobotFileParser | str | None:
        """Guardado por host, inclusive a falha: sem isso cada URL repetiria a espera."""
        if base in self._robots:
            return self._robots[base]
        resultado: RobotFileParser | str | None = _INACESSIVEL
        # No máximo 2 tentativas (nunca mais que `max_tentativas`): o robots.txt
        # é só a licença para coletar, e cada URL do host esperaria por ele.
        tentativas = min(self.max_tentativas, 2)
        for tentativa in range(1, tentativas + 1):
            try:
                resp = self.session.get(f"{base}/robots.txt", timeout=self.timeout_robots)
                falha = f"HTTP {resp.status_code}" if resp.status_code in STATUS_RETENTAVEIS else ""
            except requests.RequestException as exc:
                resp, falha = None, str(exc)
            if resp is not None and not falha:
                if resp.status_code >= 400:
                    resultado = None
                else:
                    resultado = RobotFileParser()
                    resultado.parse(resp.text.splitlines())
                break
            espera = self.backoff * (2 ** (tentativa - 1))
            logger.warning(
                "Falha em %s/robots.txt (tentativa %d/%d): %s. Aguardando %.1fs.",
                base, tentativa, tentativas, falha, espera,
            )
            if tentativa < tentativas:
                self._dormir(espera)
        self._robots[base] = resultado
        return resultado

    def checar_robots(self, url: str) -> None:
        if not self.respeitar_robots:
            return
        base = _base(url)
        parser = self._robots_do_host(base)
        if parser == _INACESSIVEL:
            if self.robots_inacessivel_bloqueia:
                raise HostSemResposta(f"robots.txt de {base} não respondeu; coleta bloqueada")
            logger.warning("robots.txt de %s não respondeu; seguindo (exceção explícita).", base)
            return
        if isinstance(parser, RobotFileParser) and not parser.can_fetch(self.user_agent, url):
            raise BloqueadoPorRobots(f"robots.txt de {base} proíbe {urlsplit(url).path}")

    def _crawl_delay(self, base: str) -> float:
        parser = self._robots.get(base)
        if not isinstance(parser, RobotFileParser):
            return 0.0
        valor = parser.crawl_delay(self.user_agent)
        return float(valor) if valor else 0.0

    # ------------------------------------------------------------- requisição
    def _esperar_vez(self, base: str, intervalo_minimo: float) -> None:
        intervalo = max(intervalo_minimo, self._crawl_delay(base))
        anterior = self._ultima.get(base)
        if anterior is not None:
            falta = intervalo - (self._relogio() - anterior)
            if falta > 0:
                self._dormir(falta)
        self._ultima[base] = self._relogio()

    def _uma_tentativa(
        self, url: str, params: dict[str, Any] | None,
        validar: Callable[[requests.Response], None] | None,
    ) -> requests.Response:
        if self.limite is not None:
            self.limite.adquirir()
        try:
            try:
                resp = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                raise FalhaTransitoria(str(exc)) from exc
            if resp.status_code in STATUS_RETENTAVEIS:
                raise FalhaTransitoria(f"HTTP {resp.status_code}")
            if resp.status_code < 400 and validar is not None:
                validar(resp)
            return resp
        finally:
            if self.limite is not None:
                self.limite.liberar()

    def _get(
        self, url: str, params: dict[str, Any] | None, intervalo_minimo: float,
        validar: Callable[[requests.Response], None] | None,
    ) -> requests.Response:
        self.checar_robots(url)
        base = _base(url)
        ultimo: Exception | None = None
        for tentativa in range(1, self.max_tentativas + 1):
            self._esperar_vez(base, intervalo_minimo)
            try:
                resp = self._uma_tentativa(url, params, validar)
            except FalhaTransitoria as exc:
                ultimo = exc
                espera = self.backoff * (2 ** (tentativa - 1))
                logger.warning(
                    "Falha em %s (tentativa %d/%d): %s. Aguardando %.1fs.",
                    url, tentativa, self.max_tentativas, exc, espera,
                )
                if tentativa < self.max_tentativas:
                    self._dormir(espera)
                continue
            if resp.status_code >= 400:
                raise ColetaError(f"{url} respondeu HTTP {resp.status_code}")
            return resp
        raise ColetaError(f"{url} não respondeu após {self.max_tentativas} tentativas: {ultimo}")

    def get(
        self, url: str, params: dict[str, Any] | None = None, intervalo_minimo: float = 1.0,
    ) -> requests.Response:
        """GET com robots.txt, taxa e retentativa. 4xx vira `ColetaError` na hora."""
        return self._get(url, params, intervalo_minimo, None)

    def get_json(
        self, url: str, params: dict[str, Any] | None = None, intervalo_minimo: float = 1.0,
        validar_corpo: Callable[[Any], None] | None = None,
    ) -> Any:
        """GET que espera JSON. Corpo que não é JSON, ou que `validar_corpo`
        recusa, é falha transitória: é assim que fonte externa erra com HTTP 200."""

        def validar(resp: requests.Response) -> None:
            try:
                corpo = resp.json()
            except ValueError as exc:
                raise FalhaTransitoria(f"resposta não é JSON: {resp.text[:120]!r}") from exc
            if validar_corpo is not None:
                validar_corpo(corpo)

        return self._get(url, params, intervalo_minimo, validar).json()
