# BELUGA

Base nacional de setores de risco geológico, publicada sob o contrato v1 em
https://hcristosm.github.io/BELUGA/v1/. Dev único; prioridade é confiabilidade
e simplicidade: apagar antes de acrescentar, sem abstração nova, diff mínimo.

## Invariantes do contrato v1 (docs/contrato-dados.md)
- Nunca renomear, remover ou mudar o tipo de coluna (`COLUNAS`, 44, na ordem)
  nem chave do manifest. Mudança incompatível sai em `/v2/`. Coluna ou chave
  nova sobe `versao_esquema` (semver menor).
- `tests/test_pipeline_publicacao.py::test_contrato_v1_*` trava com lista
  literal os nomes e a ordem das colunas e as principais chaves do manifest. Se
  ele quebrar, o erro está no código, não no teste. Não cobre tipo de coluna nem
  as chaves `versao_esquema`, `beluga_versao`, `crs`, `bytes` e `por_grau`:
  confira à mão.
- O manifest é gravado por último. Toda publicação tem as 27 UFs.
- Nenhum arquivo acima de 90 MiB vai para o Pages (`LIMITE_PAGES_BYTES`).

## Guarda de publicação (scripts/conferir_publicacao.py)
- Toda recusa grava `publicar=false` no `$GITHUB_OUTPUT` ANTES de sair com 1.
- Toda recusa sai com 1 (nada de recusar em silêncio).
- Contagem indeterminada (ausente, ilegível, soma por UF != total) é `None`,
  nunca 0. Anterior indeterminado recusa.
- Recusa: total menor que o anterior (salvo `--aceitar-queda`), total zero,
  manifest sem 27 UFs, UF do manifest anterior que some do atual.
- Nunca julgue um run pelo status: confira as contagens no log.

## Onde mora o estado
- `dados-base` (branch, com histórico): normalizado por fonte. É o estado
  entre coletas e a rede de segurança (`git revert`).
- `gh-pages` (branch, com histórico): `v1/` com GeoJSON por UF, manifest,
  relatório, e o visualizador. Só isso.
- Release `dados-AAAA-MM-DD-<run>`: bruto, Shapefiles, GeoPackage, GeoParquet,
  CSV e PMTiles. Só a mais recente é mantida (poda depois de conferir latest).
- `data/` e `docs/visualizador/v1/` são gerados e não vão para a main.

## Quem consome
- [ORCA](https://github.com/hcristosm/ORCA) (`src/ingest/beluga.py`): lê `contrato == "v1"`,
  exige 27 `ufs` e, por UF, `arquivo`, `setores` e `sha256`. O dashboard dele
  (`src/export/dashboard_data.py`) lê `gerado_em`, `por_fonte` e `fontes[]`.
- Usuários externos pelas URLs de docs/usar-os-dados.md.

## Workflows
- `ci.yml`: ruff, mypy, bandit, validar-catalogo, pytest.
- `coletar.yml`: mensal (dia 1, 03:00 UTC) ou dispatch. dados-base, depois
  gh-pages, depois Release; cada passo só roda se o anterior deu certo.
- `release.yml`: tag `v*`, notas do CHANGELOG, `make_latest: false`.

## Comandos
```
source .venv/bin/activate
ruff check src tests scripts && mypy src scripts \
  && bandit -c pyproject.toml -r src scripts \
  && python -m src.cli validar-catalogo && pytest
python -m src.cli coletar --diretorio data [--fonte ID] [--ufs MG,PE]
python -m src.cli exportar --diretorio data --saida docs/visualizador/v1 [--sem-pmtiles]
```

## Peças do KRILL
Vêm do [KRILL](https://github.com/hcristosm/KRILL), commit `678e0f6`: `src/http.py`,
`src/limite_taxa.py`, `src/manifesto.py`, `scripts/notas_release.py`,
`scripts/conferir_publicacao.py` (adaptado ao manifest v1), `.github/actions/*`,
`dependabot.yml`, `ci.yml` e `release.yml`. Diferença do KRILL só onde o
BELUGA precisa (lista em docs/funcionamento.md).

## Rotina
Trabalhar na main local, sem PR; conferir `git fetch` antes. Conventional
Commits em português, **sem atribuição ao Claude** (nada de `Co-Authored-By`),
entrada no CHANGELOG em [Não publicado]. A versão está em `src/__init__.py`,
`pyproject.toml` e `CITATION.cff` (teste confere).
