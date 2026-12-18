"""Guarda anti-regressão da publicação. O coração do KRILL.

Invariante: nenhuma publicação destrói dado bom. O deploy sobrescreve a
branch de destino, então publicar um conjunto vazio, ou menor do que o que já
está lá, apaga dado bom. Foi assim que os runs #23 e #29 do ORCA destruíram o
dashboard, os dois fechando como `success`.

Publicação PARCIAL é aceitável; publicar MENOS do que já está no ar, não. Na
dúvida (contagem anterior indisponível ou ilegível), recusa.

Recusa quando:
- a contagem anterior ou a atual é indeterminada (`None`, nunca 0);
- o total atual é zero;
- o total atual é menor que o anterior (salvo `--aceitar-queda`);
- alguma chave (partição) do manifest anterior some do atual;
- o manifest atual não tem `--chaves-esperadas` chaves, quando configurado.

Duas propriedades que nenhuma refatoração pode quebrar:

1. Toda recusa GRAVA `publicar=false` no `$GITHUB_OUTPUT` **antes** de sair
   com 1, nessa ordem. É o output que faz o passo de publicação ser pulado.
2. Toda recusa SAI COM 1. Guarda que recusa em silêncio num cron diário
   bloqueia a publicação por semanas sem ninguém notar.

A contagem vem do manifest do KRILL (`src/manifesto.py`) ou de inteiros
(`--atual`/`--anterior`), para projetos que contam de outro jeito.

No BELUGA (adaptação do KRILL 681689d): o manifest lido é o v1, com
`total_setores` e `ufs.<uf>.setores` no lugar de `total` e
`chaves.<k>.contagem`; as chaves são as UFs; e `--chaves-esperadas` vale 27
por padrão, porque o ORCA recusa manifest com outro número de UFs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

TOTAL_UFS = 27  # o ORCA recusa manifest com outro número


def _ler_manifesto(caminho: Path) -> dict[str, Any] | None:
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return dados if isinstance(dados, dict) else None


def chaves_do_manifesto(caminho: Path) -> set[str] | None:
    """Chaves de `ufs` de um manifest v1; `None` se indeterminado."""
    dados = _ler_manifesto(caminho)
    chaves = dados.get("ufs") if dados else None
    return set(chaves) if isinstance(chaves, dict) else None


def contar_manifesto(caminho: Path) -> int | None:
    """`total_setores` de um manifest v1; `None` se indeterminado.

    Confere que a soma por UF bate com o total: manifest com total escrito
    à mão ou cortado no meio não pode autorizar publicação.
    """
    dados = _ler_manifesto(caminho)
    if dados is None:
        return None
    total, chaves = dados.get("total_setores"), dados.get("ufs")
    if not isinstance(total, int) or isinstance(total, bool) or not isinstance(chaves, dict):
        return None
    try:
        soma = sum(int(c["setores"]) for c in chaves.values())
    except (TypeError, KeyError, ValueError):
        return None
    return total if soma == total else None


def _inteiro(valor: str | None) -> int | None:
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return None


def _gravar_saida(publicar: bool) -> None:
    caminho = os.environ.get("GITHUB_OUTPUT")
    if caminho:
        with open(caminho, "a", encoding="utf-8") as fh:
            fh.write(f"publicar={'true' if publicar else 'false'}\n")


def _recusar(mensagem: str) -> int:
    """Grava `publicar=false` e SÓ ENTÃO devolve 1. A ordem é a garantia."""
    print(f"::error::{mensagem}")
    _gravar_saida(False)
    return 1


def conferir(
    atual: int | None,
    anterior: int | None,
    rotulo: str = "itens",
    chaves_atual: set[str] | None = None,
    chaves_anterior: set[str] | None = None,
    chaves_esperadas: int | None = None,
    aceitar_queda: bool = False,
) -> int:
    """`aceitar_queda` libera só o total menor que o anterior (remoção real,
    pedida à mão). Indeterminado, vazio e chave faltando continuam recusados."""
    if anterior is None:
        return _recusar(
            "Contagem anterior indisponível ou inválida. Sem ela não dá para "
            "confirmar que não estamos regredindo -- publicação recusada."
        )
    if atual is None:
        return _recusar(
            f"Esta execução não gerou um conjunto legível de {rotulo} "
            f"(anterior={anterior}). Publicação recusada para não apagar o que está no ar."
        )

    print(f"{rotulo} nesta execução: {atual} (anterior: {anterior}).")

    if chaves_esperadas is not None and (
        chaves_atual is None or len(chaves_atual) != chaves_esperadas
    ):
        n = "indeterminado" if chaves_atual is None else len(chaves_atual)
        return _recusar(
            f"O manifest desta execução tem {n} chave(s); são esperadas "
            f"{chaves_esperadas}. Publicação recusada."
        )
    sumidas = sorted(chaves_anterior - (chaves_atual or set())) if chaves_anterior else []
    if sumidas:
        return _recusar(
            f"Chave(s) no ar que sumiriam desta publicação: {', '.join(sumidas)}. "
            "Publicação recusada."
        )

    if atual == 0:
        return _recusar(
            f"Conjunto atual está vazio (atual=0, anterior={anterior}). "
            "Publicação recusada para não apagar o que está no ar."
        )
    if atual < anterior and aceitar_queda:
        print(f"::warning::Queda aceita por --aceitar-queda: {anterior} -> {atual} {rotulo}.")
    elif atual < anterior:
        return _recusar(
            f"Regressão detectada: atual={atual} é menor que anterior={anterior}. "
            "Publicação recusada."
        )

    _gravar_saida(True)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    atual = parser.add_mutually_exclusive_group(required=True)
    atual.add_argument("--atual-manifesto", type=Path, help="manifest.json desta execução.")
    atual.add_argument("--atual", help="Contagem desta execução (inteiro).")
    parser.add_argument("--anterior", help="Contagem já publicada (inteiro); 0 na 1a publicação.")
    parser.add_argument("--anterior-manifesto", type=Path, help="manifest.json já publicado.")
    parser.add_argument("--rotulo", default="itens", help="Nome do que se conta, para as mensagens.")
    parser.add_argument(
        "--chaves-esperadas", type=int, default=TOTAL_UFS,
        help="Número exato de chaves que o manifest atual tem de ter (ex.: 27 UFs).",
    )
    parser.add_argument(
        "--aceitar-queda", action="store_true",
        help="Aceita total menor que o anterior (remoção real). As outras recusas seguem.",
    )
    args = parser.parse_args(argv)

    if args.atual_manifesto:
        n_atual = contar_manifesto(args.atual_manifesto)
        chaves_atual = chaves_do_manifesto(args.atual_manifesto)
    else:
        n_atual, chaves_atual = _inteiro(args.atual), None
    chaves_anterior = None
    if args.anterior_manifesto:
        n_anterior = contar_manifesto(args.anterior_manifesto)
        chaves_anterior = chaves_do_manifesto(args.anterior_manifesto)
    else:
        n_anterior = _inteiro(args.anterior)
    return conferir(
        n_atual, n_anterior, args.rotulo, chaves_atual, chaves_anterior,
        args.chaves_esperadas, args.aceitar_queda,
    )


if __name__ == "__main__":
    sys.exit(main())
