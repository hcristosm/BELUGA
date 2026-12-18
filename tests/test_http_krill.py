from __future__ import annotations

import pytest
import requests
import responses

from src.config import USER_AGENT
from src.http import (
    BloqueadoPorRobots,
    Cliente,
    ColetaError,
    erro_na_chave_error,
)
from src.limite_taxa import LimiteTaxa

URL = "https://fonte.exemplo/api/dados"
ROBOTS = "https://fonte.exemplo/robots.txt"


def _cliente(**kw):
    esperas: list[float] = []
    kw.setdefault("backoff", 1.0)
    c = Cliente(dormir=esperas.append, relogio=lambda: 0.0, **kw)
    return c, esperas


@responses.activate
def test_user_agent_identificado():
    responses.get(ROBOTS, status=404)
    responses.get(URL, json={"ok": True})
    c, _ = _cliente()
    c.get(URL)
    assert responses.calls[-1].request.headers["User-Agent"] == USER_AGENT


@responses.activate
def test_retenta_5xx_com_backoff_exponencial():
    responses.get(ROBOTS, status=404)
    responses.get(URL, status=503)
    responses.get(URL, status=502)
    responses.get(URL, json={"ok": True})
    c, esperas = _cliente()
    assert c.get_json(URL, intervalo_minimo=0) == {"ok": True}
    assert esperas == [1.0, 2.0]


@responses.activate
def test_desiste_depois_do_maximo_de_tentativas():
    responses.get(ROBOTS, status=404)
    responses.get(URL, status=500)
    c, esperas = _cliente(max_tentativas=3)
    with pytest.raises(ColetaError, match="3 tentativas"):
        c.get(URL, intervalo_minimo=0)
    assert len(esperas) == 2  # não dorme depois da última


@responses.activate
def test_4xx_falha_na_hora_sem_retentar():
    responses.get(ROBOTS, status=404)
    responses.get(URL, status=404)
    c, esperas = _cliente()
    with pytest.raises(ColetaError, match="HTTP 404"):
        c.get(URL)
    assert esperas == []
    assert len([x for x in responses.calls if x.request.url.startswith(URL)]) == 1


@responses.activate
def test_erro_de_rede_e_timeout_sao_retentados():
    responses.get(ROBOTS, status=404)
    responses.get(URL, body=requests.ConnectionError("caiu"))
    responses.get(URL, json={"ok": True})
    c, _ = _cliente()
    assert c.get_json(URL) == {"ok": True}


@responses.activate
def test_timeout_e_repassado_a_requisicao():
    responses.get(ROBOTS, status=404)
    responses.get(URL, json={})
    c, _ = _cliente(timeout=7.0)
    c.get(URL)
    assert responses.calls[-1].request.req_kwargs["timeout"] == 7.0


@responses.activate
def test_erro_disfarcado_de_200_e_retentado():
    responses.get(ROBOTS, status=404)
    responses.get(URL, json={"error": {"code": 500, "message": "ocupado"}})
    responses.get(URL, json={"features": []})
    c, _ = _cliente()
    assert c.get_json(URL, validar_corpo=erro_na_chave_error) == {"features": []}


@responses.activate
def test_html_com_200_onde_se_esperava_json_e_retentado():
    responses.get(ROBOTS, status=404)
    responses.get(URL, body="<html>manutenção</html>", status=200)
    c, _ = _cliente(max_tentativas=2)
    with pytest.raises(ColetaError, match="não é JSON"):
        c.get_json(URL)


@responses.activate
def test_robots_proibe_sem_tocar_na_url():
    responses.get(ROBOTS, body="User-agent: *\nDisallow: /api/\n")
    c, _ = _cliente()
    with pytest.raises(BloqueadoPorRobots):
        c.get(URL)
    assert all(x.request.url == ROBOTS for x in responses.calls)


@responses.activate
def test_robots_inacessivel_bloqueia_por_padrao():
    responses.get(ROBOTS, status=503)
    c, _ = _cliente()
    with pytest.raises(ColetaError, match="robots.txt"):
        c.get(URL)


@responses.activate
def test_robots_inacessivel_liberado_explicitamente():
    responses.get(ROBOTS, status=503)
    responses.get(URL, json={})
    c, _ = _cliente(robots_inacessivel_bloqueia=False)
    assert c.get_json(URL) == {}


@responses.activate
def test_robots_e_lido_uma_vez_por_host():
    responses.get(ROBOTS, status=404)
    responses.get(URL, json={})
    c, _ = _cliente()
    c.get(URL)
    c.get(URL)
    assert sum(x.request.url == ROBOTS for x in responses.calls) == 1


@responses.activate
def test_sem_robots_quando_desligado():
    responses.get(URL, json={})
    c, _ = _cliente(respeitar_robots=False)
    c.get(URL)
    assert len(responses.calls) == 1


@responses.activate
def test_intervalo_minimo_por_host_e_crawl_delay():
    responses.get(ROBOTS, body="User-agent: *\nCrawl-delay: 4\n")
    responses.get(URL, json={})
    c, esperas = _cliente()
    c.get(URL, intervalo_minimo=1.0)
    c.get(URL, intervalo_minimo=1.0)
    assert esperas == [4.0]  # o maior entre intervalo e Crawl-Delay


@responses.activate
def test_limite_de_taxa_e_liberado_mesmo_em_falha():
    responses.get(ROBOTS, status=404)
    responses.get(URL, status=500)
    responses.get(URL, json={})

    class Contador(LimiteTaxa):
        def __init__(self):
            super().__init__()
            self.adq = self.lib = 0

        def adquirir(self):
            self.adq += 1

        def liberar(self):
            self.lib += 1

    limite = Contador()
    c, _ = _cliente(limite=limite)
    c.get(URL)
    assert limite.adq == limite.lib == 2


@responses.activate
def test_robots_respeita_max_tentativas_e_registra_a_falha(caplog):
    responses.get(ROBOTS, status=503)
    c, esperas = _cliente(max_tentativas=1)
    with pytest.raises(ColetaError, match="robots.txt"):
        c.get(URL)
    assert sum(x.request.url == ROBOTS for x in responses.calls) == 1
    assert esperas == []
    assert "robots.txt (tentativa 1/1)" in caplog.text


@responses.activate
def test_robots_tenta_no_maximo_duas_vezes():
    responses.get(ROBOTS, status=503)
    c, esperas = _cliente(max_tentativas=5)
    with pytest.raises(ColetaError):
        c.get(URL)
    assert sum(x.request.url == ROBOTS for x in responses.calls) == 2
    assert esperas == [1.0]
