"""Manifest da publicação, no formato do contrato v1 do BELUGA, sem domínio.

    {
      "gerado_em": "2026-12-17T03:00:00+00:00",
      "total": 30,
      "chaves": {
        "a": {"arquivo": "itens_a.json", "contagem": 10, "sha256": "...", "bytes": 123},
        ...
      }
    }

Regras:
- O manifest é gravado POR ÚLTIMO e de forma atômica: quem lê o manifest
  encontra os arquivos já no lugar, e nunca um manifest pela metade.
- `chaves` são as partições (UF, fonte, dia...). A guarda
  (`scripts/conferir_publicacao.py`) confere `total` contra a soma das
  `contagem` e recusa chave que some.
- Chave nova no manifest é mudança compatível; renomear ou remover chave do
  formato não é: o teste `test_esquema_do_manifest` trava o formato com lista
  literal.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.config import caminho_manifesto

CAMPOS_MANIFESTO = ("gerado_em", "total", "chaves")
CAMPOS_CHAVE = ("arquivo", "contagem", "sha256", "bytes")


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as fh:
        for bloco in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def gravar_atomico(texto: str, destino: Path) -> None:
    """Grava num temporário do mesmo diretório e renomeia: ou sai inteiro, ou não sai."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=destino.parent, prefix=f".{destino.name}.")
    try:
        # mkstemp cria com 0600; o arquivo publicado fica com a permissão de
        # um arquivo comum (0666 menos o umask), como faria um write_text.
        umask = os.umask(0)
        os.umask(umask)
        os.chmod(tmp, 0o666 & ~umask)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(texto)
        os.replace(tmp, destino)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def descrever(caminho: Path, saida_dir: Path, contagem: int) -> dict[str, Any]:
    """Entrada de uma chave. `arquivo` é relativo a `saida_dir`."""
    return {
        "arquivo": caminho.resolve().relative_to(saida_dir.resolve()).as_posix(),
        "contagem": contagem,
        "sha256": sha256_arquivo(caminho),
        "bytes": caminho.stat().st_size,
    }


def agora_utc() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def montar_manifesto(
    saida_dir: Path,
    particoes: dict[str, tuple[Path, int]],
    extras: dict[str, Any] | None = None,
    gerado_em: str | None = None,
) -> dict[str, Any]:
    chaves = {
        chave: descrever(caminho, saida_dir, contagem)
        for chave, (caminho, contagem) in sorted(particoes.items())
    }
    return {
        "gerado_em": gerado_em or agora_utc(),
        "total": sum(c["contagem"] for c in chaves.values()),
        "chaves": chaves,
    } | (extras or {})


def escrever_manifesto(manifesto: dict[str, Any], saida_dir: Path) -> None:
    gravar_atomico(
        json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n",
        caminho_manifesto(saida_dir),
    )


def gravar_manifesto(
    saida_dir: Path,
    particoes: dict[str, tuple[Path, int]],
    extras: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Monta e grava o manifest. Chame só depois de TODOS os arquivos gravados."""
    manifesto = montar_manifesto(saida_dir, particoes, extras)
    escrever_manifesto(manifesto, saida_dir)
    return manifesto
