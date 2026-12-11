"""Testes da guarda anti-regressão compartilhada (scripts/conferir_publicacao.py).

O que estes testes protegem não é o cálculo (trivial), e sim as duas
propriedades que os runs #23 e #29 ensinaram: toda recusa grava
`publicar=false` ANTES de sinalizar falha, e toda recusa sinaliza falha.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.conferir_publicacao import contar_manifesto, main


@pytest.fixture
def saida(tmp_path, monkeypatch) -> Path:
    caminho = tmp_path / "github_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(caminho))
    return caminho


def _publicar(saida: Path) -> str | None:
    if not saida.exists():
        return None
    for linha in saida.read_text().splitlines():
        if linha.startswith("publicar="):
            return linha.split("=", 1)[1]
    return None


UFS_27 = [
    "ac", "al", "am", "ap", "ba", "ce", "df", "es", "go", "ma", "mg", "ms", "mt", "pa",
    "pb", "pe", "pi", "pr", "rj", "rn", "ro", "rr", "rs", "sc", "se", "sp", "to",
]


def _manifesto(
    tmp_path: Path, nome: str, por_uf: dict[str, int] | None = None, total: int | None = None,
) -> Path:
    """Manifest com as 27 UFs (100 setores cada), salvo o que `por_uf` trocar."""
    ufs = dict.fromkeys(UFS_27, 100) | (por_uf or {})
    caminho = tmp_path / nome
    caminho.write_text(json.dumps({
        "total_setores": sum(ufs.values()) if total is None else total,
        "ufs": {uf: {"setores": n} for uf, n in ufs.items()},
    }))
    return caminho


def _rodar(atual: Path, anterior: Path) -> int:
    return main(["--atual-manifesto", str(atual), "--anterior-manifesto", str(anterior)])


def test_recusa_conjunto_vazio(tmp_path, saida):
    atual = _manifesto(tmp_path, "atual.json", dict.fromkeys(UFS_27, 0))
    assert main(["--atual-manifesto", str(atual), "--anterior", "0"]) == 1
    assert _publicar(saida) == "false"


@pytest.mark.parametrize("anterior", ["", "vinte"])
def test_recusa_quando_anterior_indisponivel(tmp_path, saida, anterior):
    atual = _manifesto(tmp_path, "atual.json")
    assert main(["--atual-manifesto", str(atual), "--anterior", anterior]) == 1
    assert _publicar(saida) == "false"


def test_manifest_anterior_ausente_ou_ilegivel_recusa(tmp_path, saida):
    """Ausente é indeterminado, não zero: zero autorizaria sobrescrever no escuro."""
    atual = _manifesto(tmp_path, "atual.json")
    quebrado = tmp_path / "quebrado.json"
    quebrado.write_text("{isto não é json")
    for anterior in (tmp_path / "nao_existe.json", quebrado):
        assert contar_manifesto(anterior) is None
        assert _rodar(atual, anterior) == 1
        assert _publicar(saida) == "false"


def test_recusa_quando_atual_indisponivel(tmp_path, saida):
    assert _rodar(tmp_path / "nao_existe.json", _manifesto(tmp_path, "anterior.json")) == 1
    assert _publicar(saida) == "false"


def test_recusa_grava_saida_antes_de_falhar(tmp_path, saida):
    """A ordem é o ponto: é o output que pula a publicação, não o exit code."""
    codigo = _rodar(
        _manifesto(tmp_path, "atual.json", {"mg": 1}), _manifesto(tmp_path, "anterior.json"),
    )
    assert _publicar(saida) == "false", "output precisa existir mesmo com a recusa"
    assert codigo == 1, "a recusa precisa ser visível como falha do run"


def test_sem_github_output_nao_quebra(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    m = _manifesto(tmp_path, "m.json")
    assert _rodar(m, m) == 0


def test_manifesto_conta_setores(tmp_path, saida):
    atual = _manifesto(tmp_path, "atual.json", {"pe": 1510})
    anterior = _manifesto(tmp_path, "anterior.json", {"pe": 1500})
    assert _rodar(atual, anterior) == 0
    assert _publicar(saida) == "true"


def test_manifesto_com_menos_setores_e_recusado(tmp_path, saida):
    atual = _manifesto(tmp_path, "atual.json", {"pe": 10})
    anterior = _manifesto(tmp_path, "anterior.json", {"pe": 1500})
    assert _rodar(atual, anterior) == 1
    assert _publicar(saida) == "false"


def test_manifesto_com_total_que_nao_bate_e_indeterminado(tmp_path):
    assert contar_manifesto(_manifesto(tmp_path, "m.json", total=99)) is None
    assert contar_manifesto(tmp_path / "nao_existe.json") is None


def test_uf_que_some_e_recusada_mesmo_com_total_maior(tmp_path, saida):
    """Total maior não basta: uma UF trocada por outra passaria pela contagem."""
    atual = _manifesto(tmp_path, "atual.json", {"sp": 5000, "xx": 1})
    dados = json.loads(atual.read_text())
    del dados["ufs"]["to"]
    dados["total_setores"] -= 100
    atual.write_text(json.dumps(dados))
    anterior = _manifesto(tmp_path, "anterior.json")
    assert _rodar(atual, anterior) == 1
    assert _publicar(saida) == "false"


@pytest.mark.parametrize("siglas", [UFS_27[:26], [*UFS_27, "xx"]])
def test_manifest_atual_sem_27_ufs_e_recusado(tmp_path, saida, siglas):
    """O ORCA recusa manifest que não tenha 27 UFs: publicar pararia o ORCA."""
    atual = tmp_path / "atual.json"
    atual.write_text(json.dumps({
        "total_setores": 1000 * len(siglas),
        "ufs": {uf: {"setores": 1000} for uf in siglas},
    }))
    assert main(["--atual-manifesto", str(atual), "--anterior", "0"]) == 1
    assert _publicar(saida) == "false"


def test_ufs_indeterminadas_no_atual_recusa(tmp_path, saida):
    """Manifest atual sem `ufs` é indeterminado (None), nunca conjunto vazio."""
    atual = tmp_path / "atual.json"
    atual.write_text(json.dumps({"total_setores": 2700}))
    assert main(["--atual-manifesto", str(atual), "--anterior", "0"]) == 1
    assert _publicar(saida) == "false"


def test_primeira_publicacao_usa_anterior_zero(tmp_path, saida):
    """Sem nada no ar o workflow passa --anterior 0 explícito, nunca ausência."""
    atual = _manifesto(tmp_path, "atual.json")
    assert main(["--atual-manifesto", str(atual), "--anterior", "0"]) == 0


def test_aceitar_queda_libera_so_o_total_menor(tmp_path, saida):
    atual = _manifesto(tmp_path, "atual.json", {"pe": 10})
    anterior = _manifesto(tmp_path, "anterior.json", {"pe": 1500})
    argv = ["--atual-manifesto", str(atual), "--anterior-manifesto", str(anterior), "--aceitar-queda"]
    assert main(argv) == 0
    assert _publicar(saida) == "true"


def test_aceitar_queda_nao_libera_uf_sumida_nem_indeterminado(tmp_path, saida):
    atual = tmp_path / "atual.json"
    atual.write_text(json.dumps({
        "total_setores": 2600, "ufs": {uf: {"setores": 100} for uf in UFS_27[:26]},
    }))
    anterior = _manifesto(tmp_path, "anterior.json")
    argv = ["--atual-manifesto", str(atual), "--anterior-manifesto", str(anterior), "--aceitar-queda"]
    assert main(argv) == 1
    assert _publicar(saida) == "false"
    assert main(["--atual-manifesto", str(atual), "--anterior", "", "--aceitar-queda"]) == 1
