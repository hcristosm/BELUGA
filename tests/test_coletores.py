from __future__ import annotations

import json

import pytest
import responses
from responses import matchers

from src.coleta import arcgis_rest, arquivo
from src.coleta.http import ColetaError

BASE = "https://geo.exemplo.gov.br"
CAMADA = f"{BASE}/arcgis/rest/services/risco/MapServer/0"


def _feicao(oid: int) -> dict:
    return {"type": "Feature", "id": oid, "properties": {"OBJECTID": oid},
            "geometry": {"type": "Point", "coordinates": [-43.3, -21.7]}}


def _meta(max_registros: int = 2) -> dict:
    return {"objectIdField": "OBJECTID", "maxRecordCount": max_registros, "capabilities": "Map,Query,Data",
            "extent": {"spatialReference": {"wkid": 31983, "latestWkid": 31983}}}


def _preparar(total: int, paginas: list[list[int]]) -> None:
    responses.get(f"{BASE}/robots.txt", status=404)
    responses.get(CAMADA, json=_meta())
    responses.get(f"{CAMADA}/query", json={"count": total},
                  match=[matchers.query_param_matcher({"returnCountOnly": "true"}, strict_match=False)])
    for i, oids in enumerate(paginas):
        responses.get(
            f"{CAMADA}/query",
            json={"type": "FeatureCollection", "features": [_feicao(o) for o in oids]},
            match=[matchers.query_param_matcher(
                {"resultOffset": str(sum(len(p) for p in paginas[:i])), "orderByFields": "OBJECTID",
                 "outSR": "4326", "f": "geojson"}, strict_match=False)],
        )


@responses.activate
def test_arcgis_pagina_com_ordem_estavel(cliente):
    _preparar(3, [[1, 2], [3]])
    colecao, meta = arcgis_rest.coletar_camada(cliente, CAMADA, intervalo_minimo=0)
    assert [f["id"] for f in colecao["features"]] == [1, 2, 3]
    assert arcgis_rest.crs_da_camada(meta) == "EPSG:31983"


@responses.activate
def test_arcgis_paginacao_truncada_e_erro(cliente):
    _preparar(3, [[1, 2], []])
    with pytest.raises(ColetaError, match="truncada"):
        arcgis_rest.coletar_camada(cliente, CAMADA, intervalo_minimo=0)


@responses.activate
def test_arcgis_camada_vazia_e_erro(cliente):
    _preparar(0, [])
    with pytest.raises(ColetaError, match="vazia"):
        arcgis_rest.coletar_camada(cliente, CAMADA, intervalo_minimo=0)


@responses.activate
def test_arcgis_objectid_repetido_entre_paginas_e_erro(cliente):
    _preparar(4, [[1, 2], [2, 3]])
    with pytest.raises(ColetaError, match="repetido"):
        arcgis_rest.coletar_camada(cliente, CAMADA, intervalo_minimo=0)


@responses.activate
def test_arcgis_filtra_por_where(cliente):
    _preparar(1, [[7]])
    arcgis_rest.coletar_camada(cliente, CAMADA, where="uf='MG'", intervalo_minimo=0)
    assert all("uf%3D%27MG%27" in c.request.url for c in responses.calls if "/query" in c.request.url)


URL_ARQUIVO = "https://dados.exemplo.gov.br/recurso/setores.geojson"


@responses.activate
def test_arquivo_recusa_pagina_html_com_http_200(cliente):
    responses.get("https://dados.exemplo.gov.br/robots.txt", status=404)
    responses.get(URL_ARQUIVO, body="<!doctype html><html><title>Redirecting...</title></html>")
    with pytest.raises(ColetaError, match="HTML"):
        arquivo.baixar(cliente, URL_ARQUIVO, "geojson")


@responses.activate
def test_arquivo_geojson_sem_feicoes_e_erro(cliente):
    responses.get("https://dados.exemplo.gov.br/robots.txt", status=404)
    responses.get(URL_ARQUIVO, json={"type": "FeatureCollection", "features": []})
    with pytest.raises(ColetaError, match="sem feições"):
        arquivo.baixar(cliente, URL_ARQUIVO, "geojson")


@responses.activate
def test_arquivo_geojson_valido(cliente):
    responses.get("https://dados.exemplo.gov.br/robots.txt", status=404)
    corpo = {"type": "FeatureCollection", "features": [_feicao(1)]}
    responses.get(URL_ARQUIVO, json=corpo)
    assert json.loads(arquivo.baixar(cliente, URL_ARQUIVO, "geojson")) == corpo


def test_wfs_cortado_pelo_limite_de_feicoes_e_erro():
    corpo = {"type": "FeatureCollection", "numberMatched": 2, "features": [_feicao(1)]}
    with pytest.raises(ColetaError, match="cortada"):
        arquivo.conferir_conteudo(json.dumps(corpo).encode(), "geojson", {})
    corpo["numberMatched"] = 1
    arquivo.conferir_conteudo(json.dumps(corpo).encode(), "geojson", {})
    corpo = {"type": "FeatureCollection", "totalFeatures": 3, "features": [_feicao(1)]}
    with pytest.raises(ColetaError, match="cortada"):
        arquivo.conferir_conteudo(json.dumps(corpo).encode(), "geojson", {})


def test_csv_sem_separador_declarado_e_erro():
    with pytest.raises(ColetaError, match="separador"):
        arquivo.conferir_conteudo(b"a,b\n1,2", "csv_wkt", {"separador": ";"})


def test_filtro_da_fonte_combina_com_a_particao():
    from src.pipeline import PARTICAO_UNICA, filtro_arcgis
    assert filtro_arcgis({}, PARTICAO_UNICA) == "1=1"
    assert filtro_arcgis({"campo_uf": "uf"}, "MG") == "uf='MG'"
    assert filtro_arcgis({"where": "c IN ('A')"}, PARTICAO_UNICA) == "c IN ('A')"
    assert filtro_arcgis({"where": "c IN ('A')"}, "MG") == "(c IN ('A')) AND uf='MG'"


@responses.activate
def test_arcgis_esrijson_para_servidor_que_recusa_geojson(cliente):
    from src.normalizacao.leitura import ler_bruto
    responses.get(f"{BASE}/robots.txt", status=404)
    responses.get(CAMADA, json=_meta())
    responses.get(f"{CAMADA}/query", json={"count": 3},
                  match=[matchers.query_param_matcher({"returnCountOnly": "true"}, strict_match=False)])
    cabecalho = {"objectIdFieldName": "OBJECTID", "geometryType": "esriGeometryPoint",
                 "spatialReference": {"wkid": 4326},
                 "fields": [{"name": "OBJECTID", "type": "esriFieldTypeOID", "alias": "OBJECTID"}]}
    for offset, oids in ((0, [1, 2]), (2, [3])):
        responses.get(
            f"{CAMADA}/query",
            json={**cabecalho, "exceededTransferLimit": offset == 0, "features": [
                {"attributes": {"OBJECTID": o}, "geometry": {"x": -49.0, "y": -26.9}} for o in oids]},
            match=[matchers.query_param_matcher(
                {"resultOffset": str(offset), "f": "json"}, strict_match=False)],
        )
    colecao, _ = arcgis_rest.coletar_camada(cliente, CAMADA, intervalo_minimo=0, formato="esrijson")
    assert [f["attributes"]["OBJECTID"] for f in colecao["features"]] == [1, 2, 3]
    assert "exceededTransferLimit" not in colecao
    gdf = ler_bruto(json.dumps(colecao).encode(), "esrijson")
    assert len(gdf) == 3 and gdf.crs.to_epsg() == 4326
    assert gdf.geometry.iloc[0].x == -49.0


def test_shapefile_zip_le_e_reprojeta(tmp_path):
    import geopandas as gpd
    from shapely.geometry import Point

    from src.coleta.arquivo import conferir_conteudo
    from src.normalizacao.leitura import ler_bruto
    gpd.GeoDataFrame({"a": [1]}, geometry=[Point(-49.0, -26.9)], crs="EPSG:4674").to_file(
        tmp_path / "s.shp.zip", driver="ESRI Shapefile")
    conteudo = (tmp_path / "s.shp.zip").read_bytes()
    conferir_conteudo(conteudo, "shapefile_zip", {})
    gdf = ler_bruto(conteudo, "shapefile_zip")
    assert len(gdf) == 1 and gdf.crs.to_epsg() == 4326
    with pytest.raises(ColetaError):
        conferir_conteudo(b"nao sou zip", "shapefile_zip", {})
