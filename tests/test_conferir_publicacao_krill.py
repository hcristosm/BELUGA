"""Testes da guarda anti-regressão (scripts/conferir_publicacao.py), os do KRILL.

Adaptados ao BELUGA: o manifest é o v1 (`total_setores`, `ufs.<uf>.setores`),
as chaves são as 27 UFs e `--chaves-esperadas` vale 27 por padrão. Os testes
próprios do BELUGA estão em `test_conferir_publicacao.py`.

O que estes testes protegem não é o cálculo (trivial), e sim as duas
propriedades que os runs #23 e #29 do ORCA ensinaram: toda recusa grava
`publicar=false` ANTES de sinalizar falha, e toda recusa sinaliza falha.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import conferir_publicacao as guarda
from scripts.conferir_publicacao import contar_manifesto, main

CHAVES = [
    "ac", "al", "am", "ap", "ba", "ce", "df", "es", "go", "ma", "mg", "ms", "mt", "pa",
    "pb", "pe", "pi", "pr", "rj", "rn", "ro", "rr", "rs", "sc", "se", "sp", "to",
]


@pytest.fixture
def saida(tmp_path, monkeypatch) -> Path:
    caminho = tmp_path / "github_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(caminho))
    return caminho


def _publicar(saida: Path) -> str | None:
    if not saida.exists():
        return None
    linhas = [x for x in saida.read_text().splitlines() if x.startswith("publicar=")]
    return linhas[-1].split("=", 1)[1] if linhas else None


def _manifesto(tmp_path: Path, nome: str, por_chave: dict[str, int] | None = None,
               total: int | None = None) -> Path:
    chaves = dict.fromkeys(CHAVES, 10) if por_chave is None else por_chave
    caminho = tmp_path / nome
    caminho.write_text(json.dumps({
        "total_setores": sum(chaves.values()) if total is None else total,
        "ufs": {k: {"setores": n} for k, n in chaves.items()},
    }))
    return caminho


def _rodar(atual: Path, anterior: Path, *extra: str) -> int:
    return main(["--atual-manifesto", str(atual), "--anterior-manifesto", str(anterior), *extra])


# ------------------------------------------------------------------ aprova
def test_aprova_igual_ou_maior(tmp_path, saida):
    anterior = _manifesto(tmp_path, "ant.json")
    atual = _manifesto(tmp_path, "atu.json", dict.fromkeys(CHAVES, 10) | {"ac": 11})
    assert _rodar(atual, anterior) == 0
    assert _publicar(saida) == "true"


def test_primeira_publicacao_com_anterior_zero(tmp_path, saida):
    atual = _manifesto(tmp_path, "atu.json")
    assert main(["--atual-manifesto", str(atual), "--anterior", "0"]) == 0
    assert _publicar(saida) == "true"


def test_contagens_inteiras_sem_manifest_recusam(saida):
    """No BELUGA as 27 UFs são esperadas por padrão, e contagem inteira não tem UF."""
    assert main(["--atual", "5", "--anterior", "5"]) == 1
    assert _publicar(saida) == "false"


# ----------------------------------------------------------------- recusas
def test_recusa_vazio(tmp_path, saida):
    atual = _manifesto(tmp_path, "atu.json", dict.fromkeys(CHAVES, 0))
    assert main(["--atual-manifesto", str(atual), "--anterior", "0"]) == 1
    assert _publicar(saida) == "false"


def test_recusa_regressao(tmp_path, saida):
    anterior = _manifesto(tmp_path, "ant.json")
    atual = _manifesto(tmp_path, "atu.json", dict.fromkeys(CHAVES, 10) | {"ac": 9})
    assert _rodar(atual, anterior) == 1
    assert _publicar(saida) == "false"


def test_aceitar_queda_libera_so_a_queda(tmp_path, saida):
    anterior = _manifesto(tmp_path, "ant.json")
    atual = _manifesto(tmp_path, "atu.json", dict.fromkeys(CHAVES, 10) | {"ac": 1})
    assert _rodar(atual, anterior, "--aceitar-queda") == 0
    sumiu = _manifesto(tmp_path, "sumiu.json", dict.fromkeys(CHAVES[:26], 50))
    assert _rodar(sumiu, anterior, "--aceitar-queda") == 1


def test_recusa_chave_que_sumiu_mesmo_com_total_maior(tmp_path, saida):
    """O total sozinho deixaria passar uma chave trocada por outra maior."""
    anterior = _manifesto(tmp_path, "ant.json")
    atual = _manifesto(tmp_path, "atu.json", dict.fromkeys(CHAVES[:26], 10) | {"xx": 100})
    assert _rodar(atual, anterior) == 1
    assert _publicar(saida) == "false"


def test_chaves_esperadas_e_configuracao(tmp_path, saida):
    anterior = _manifesto(tmp_path, "ant.json")
    atual = _manifesto(tmp_path, "atu.json")
    assert _rodar(atual, anterior) == 0
    assert _rodar(atual, anterior, "--chaves-esperadas", "27") == 0
    assert _rodar(atual, anterior, "--chaves-esperadas", "3") == 1
    assert _publicar(saida) == "false"


def test_chaves_esperadas_sem_manifest_recusa(saida):
    assert main(["--atual", "5", "--anterior", "1", "--chaves-esperadas", "2"]) == 1


@pytest.mark.parametrize("anterior", ["", "vinte"])
def test_anterior_indeterminado_recusa(tmp_path, saida, anterior):
    atual = _manifesto(tmp_path, "atu.json")
    assert main(["--atual-manifesto", str(atual), "--anterior", anterior]) == 1
    assert _publicar(saida) == "false"


def test_manifest_ausente_ou_ilegivel_e_none_nunca_zero(tmp_path, saida):
    atual = _manifesto(tmp_path, "atu.json")
    quebrado = tmp_path / "quebrado.json"
    quebrado.write_text("{isto não é json")
    for anterior in (tmp_path / "nao_existe.json", quebrado):
        assert contar_manifesto(anterior) is None
        assert _rodar(atual, anterior) == 1
        assert _rodar(anterior, atual) == 1


def test_soma_por_chave_diferente_do_total_e_indeterminado(tmp_path):
    assert contar_manifesto(_manifesto(tmp_path, "m.json", total=999)) is None


def test_total_booleano_e_indeterminado(tmp_path):
    caminho = tmp_path / "m.json"
    caminho.write_text(json.dumps({"total_setores": True, "ufs": {"ac": {"setores": 1}}}))
    assert contar_manifesto(caminho) is None


# ------------------------------------------- as duas propriedades da recusa
CASOS_DE_RECUSA = [
    (None, 10, {}),
    (10, None, {}),
    (0, 0, {}),
    (5, 10, {}),
    (10, 10, {"chaves_atual": {"a"}, "chaves_anterior": {"a", "b"}}),
    (10, 10, {"chaves_atual": {"a"}, "chaves_esperadas": 2}),
    (0, 10, {"aceitar_queda": True}),
]


@pytest.mark.parametrize(("atual", "anterior", "kw"), CASOS_DE_RECUSA)
def test_toda_recusa_sai_com_1(saida, atual, anterior, kw):
    assert guarda.conferir(atual, anterior, **kw) == 1
    assert _publicar(saida) == "false"


@pytest.mark.parametrize(("atual", "anterior", "kw"), CASOS_DE_RECUSA)
def test_recusa_grava_publicar_false_antes_de_sair(monkeypatch, atual, anterior, kw):
    """A saída é gravada ANTES de `_recusar` devolver: registra a ordem dos eventos."""
    eventos: list[str] = []
    monkeypatch.setattr(guarda, "_gravar_saida", lambda p: eventos.append(f"saida={p}"))
    codigo = guarda.conferir(atual, anterior, **kw)
    eventos.append(f"retorno={codigo}")
    assert eventos == ["saida=False", "retorno=1"]


def test_main_propaga_o_codigo_ao_processo(tmp_path, saida):
    """`sys.exit(main())`: o 1 da recusa tem de chegar ao shell."""
    import subprocess  # nosec B404

    script = Path(__file__).resolve().parents[1] / "scripts" / "conferir_publicacao.py"
    r = subprocess.run(  # nosec B603
        [sys.executable, str(script), "--atual", "0", "--anterior", "0"],
        env={"GITHUB_OUTPUT": str(saida)}, capture_output=True, text=True, check=False,
    )
    assert r.returncode == 1
    assert _publicar(saida) == "false"
