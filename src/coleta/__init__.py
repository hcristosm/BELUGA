"""Coletores. O cliente HTTP vem do KRILL (`src/http.py`)."""

from __future__ import annotations

from typing import Any

from src.http import Cliente, ColetaError, erro_na_chave_error


def get_json_objeto(
    cliente: Cliente, url: str, params: dict[str, Any] | None = None, intervalo_minimo: float = 1.0,
) -> dict[str, Any]:
    """`get_json` com `{"error": ...}` retentado (o ArcGIS erra com HTTP 200) e
    exigência de objeto JSON: lista ou escalar no lugar de objeto é `ColetaError`."""
    corpo = cliente.get_json(
        url, params, intervalo_minimo=intervalo_minimo, validar_corpo=erro_na_chave_error,
    )
    if not isinstance(corpo, dict):
        raise ColetaError(f"{url} devolveu JSON que não é objeto")
    return corpo
