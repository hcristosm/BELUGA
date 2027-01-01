from __future__ import annotations

import pytest
import requests
import responses
from typer.testing import CliRunner

import src.cli
from src.http import Cliente
from tests.conftest import FONTE_BASE, fazer_fonte

URL = FONTE_BASE["acesso"]["url"]
ROBOTS = "https://dados.exemplo.gov.br/robots.txt"


def _coletar(monkeypatch, tmp_path, instavel: bool):
    fonte = fazer_fonte(acesso_instavel=instavel)
    monkeypatch.setattr(src.cli, "carregar_catalogo", lambda: [fonte])
    monkeypatch.setattr(src.cli, "Cliente", lambda: Cliente(max_tentativas=2, backoff=0.0, dormir=lambda _s: None))
    return CliRunner().invoke(src.cli.app, ["coletar", "--diretorio", str(tmp_path)])


@responses.activate
@pytest.mark.parametrize(("instavel", "codigo"), [(True, 0), (False, 1)])
def test_host_sem_resposta_so_e_tolerado_em_fonte_instavel(monkeypatch, tmp_path, instavel, codigo):
    responses.get(ROBOTS, body=requests.ConnectTimeout("timed out"))
    r = _coletar(monkeypatch, tmp_path, instavel)
    assert r.exit_code == codigo
    assert ("::warning::mg-teste-municipal" in r.output) is instavel
    assert ("FALHA mg-teste-municipal" in r.output) is not instavel


@responses.activate
@pytest.mark.parametrize("quebra", ["404", "robots_proibe"])
def test_fonte_instavel_com_outra_falha_reprova(monkeypatch, tmp_path, quebra):
    if quebra == "404":
        responses.get(ROBOTS, status=404)
        responses.get(URL, status=404)
    else:
        responses.get(ROBOTS, body="User-agent: *\nDisallow: /")
    r = _coletar(monkeypatch, tmp_path, True)
    assert r.exit_code == 1 and "FALHA mg-teste-municipal" in r.output
