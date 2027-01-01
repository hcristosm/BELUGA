# Changelog

Todas as mudanças notáveis deste projeto serão documentadas neste arquivo.

As entradas são agrupadas por tipo (`FEATURES`, `FIXES`, `REFACTOR`, `CHORE`)
e cada item usa o prefixo do commit correspondente, no padrão
[Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/).
O projeto segue [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não publicado]

### FIXES
- fix(coleta): host que não responde nem ao `robots.txt`, em fonte com `acesso_instavel: true` no catálogo, gera aviso e mantém o dado anterior, sem reprovar o job. Vale só para Blumenau, que não respondeu ao runner do GitHub em três coletas seguidas (a última em 01/01/2027). 404, camada que mudou, bloqueio pelo robots.txt e queda de setores continuam reprovando, e as outras fontes não mudam

### CHORE
- docs: o `CLAUDE.md` diz o que o teste do contrato v1 cobre e o que fica de fora (tipo de coluna e cinco chaves do manifest)
- docs: o `CLAUDE.md` pede commits sem atribuição ao Claude, como no KRILL

## [1.2.1] - 2026-12-18

### FIXES
- docs(readme): o aviso do PMTiles dizia que a mudança viria em 1º/01/2027, mas ela vale desde a coleta de 13/12/2026

### REFACTOR
- refactor(guarda): `scripts/conferir_publicacao.py` passa a ser o do KRILL, adaptado para ler o manifest v1 (`total_setores` e `ufs.<uf>.setores`) e com `--chaves-esperadas` 27 por padrão. A CLI usada pelo `coletar.yml` e as decisões da guarda não mudam (conferido contra a guarda anterior numa matriz de entradas); os testes do KRILL entram adaptados ao v1
- refactor(export): hash e gravação atômica do manifest e do relatório vêm de `src/manifesto.py`, do KRILL. O manifest v1 continua montado pelo BELUGA, com o mesmo conteúdo byte a byte. O temporário agora vai para um nome único no mesmo diretório e é apagado se a gravação falhar
- refactor(coleta): o cliente HTTP passa a ser o do KRILL, em `src/http.py` (antes `src/coleta/http.py`), com o `src/limite_taxa.py` que ele importa e os testes dos dois. O comportamento da coleta não muda: o `get_json` do KRILL não trata `{"error": ...}` por padrão, então os chamadores do BELUGA (ArcGIS e malhas do IBGE) passam por `get_json_objeto`, que liga `validar_corpo=erro_na_chave_error` e continua recusando JSON que não é objeto. A API do IBGE segue com `robots_inacessivel_bloqueia=False`

### CHORE
- docs: `CLAUDE.md`, `CONTRIBUTING.md` e `docs/funcionamento.md` listam o que vem do KRILL (commit 678e0f6) e os caminhos novos (`src/http.py`, `src/limite_taxa.py`, `src/manifesto.py`, testes da guarda do KRILL)
- chore(ci): `dependabot.yml`, a action `preparar-python` e o `release.yml` alinhados com o KRILL (678e0f6). Só comentário muda; o `make_latest: "false"` e o porquê dele continuam
- docs(readme): aviso em "Usar os dados" de que o PMTiles muda para a Release, sem CORS, e de que só a coleta mais recente fica baixável
- docs: `CLAUDE.md` versionado, com os invariantes do contrato v1, a guarda de publicação e onde mora o estado, para quem chega ao código por um agente

## [1.2.0] - 2026-12-11

### FEATURES
- feat(catalogo): nove fontes novas, com 5.269 setores em oito municípios onde a CPRM não tem setor: São Paulo (GeoSampa, risco geológico e hidrológico), Petrópolis, Mendes, Engenheiro Paulo de Frontin e Valença (DRM-RJ), Salvador (FMLF), Niterói (SIGeo) e Taboão da Serra (PMRR 2024). O total vai de 21.429 para 26.698 setores. O PMRR 2025 de Serra (geodinâmico e hidrológico) entra como `quebrada`: o servidor da prefeitura responde do Brasil e não responde ao runner do GitHub. "Monitoramento" vira grau Baixo, com o rótulo original em `bl_grau_or`
- feat(catalogo): Joinville entra como `nao_verificada`. O portal lista os setores do PMGRD, mas o servidor de mapas fecha a conexão
- feat(coleta): o coletor de arquivo recusa GeoJSON de WFS com menos feições do que o `numberMatched` declarado pelo servidor, em vez de publicar uma resposta cortada pelo limite do GeoServer

- feat(catalogo): fontes estaduais que cobrem mais de cem municípios sem setor da CPRM. Do DRM-RJ: setores de escorregamento dos atendimentos (390, 15 municípios), risco remanescente sem grau (774, 23), pontos das vistorias do NADE de 2021 a 2026 (1.823, 72). Do Instituto Geológico de SP, pelo WFS do DataGEO: setores de escorregamento, inundação, solapamento e erosão de 2005 a 2014 (1.672, cerca de 40 municípios, entre eles São Sebastião, Ubatuba, Ilhabela e Campos do Jordão). E Ponta Grossa (27 áreas sem grau). O total vai para 36.630 setores
- feat(catalogo): BATER do IBGE e Cemaden, com 8.308 áreas de risco ajustadas ao Censo 2010 em 872 municípios. É a única fonte aberta achada para Caraguatatuba, Santos, Cubatão, Mauá, Vitória, Natal, Governador Valadares e boa parte do Vale do Ribeira. O total vai para 44.938 setores em 1.743 municípios
- feat(coleta): formato `shapefile_zip` (shapefile compactado, lido pelo GDAL com o .prj) e município pelo código IBGE da fonte (`municipio: {codigo: X}`)
- feat(catalogo): Blumenau, com as 5.246 áreas de alto e muito alto perigo ou risco a deslizamento do mapa da Defesa Civil. A CPRM não tem setores em Blumenau
- feat(coleta): o coletor ArcGIS pede Esri JSON (`formato: esrijson`) a servidores antigos que recusam `f=geojson`, como o ArcGIS 10.7 de Blumenau, e aceita um filtro da fonte (`parametros.where`), somado ao da UF nas fontes particionadas
- fix(catalogo): o inventário de risco iminente do DRM-RJ (MPRJ) fica como `quebrada`: o servidor não responde ao runner do GitHub
- feat(coleta): a conferência de resposta cortada do WFS aceita também `totalFeatures`, que o GeoServer declara em WFS 1.0
- feat(ci): input booleano `aceitar_queda` no `workflow_dispatch`, desligado por padrão, que passa `--aceitar-queda` à coleta e à guarda de publicação. Na guarda ele libera só o total menor que o anterior; vazio, indeterminado, sem as 27 UFs e UF que some continuam recusados

### FIXES
- fix(export): **o PMTiles sai do Pages e vira asset da Release**, em `https://github.com/hcristosm/BELUGA/releases/latest/download/setores.pmtiles`, ao lado do GeoPackage, do GeoParquet e do CSV. A URL antiga, `https://hcristosm.github.io/BELUGA/v1/setores.pmtiles`, passa a dar 404. Na `gh-pages` o arquivo já tinha 84 MB e crescia um terço em nove dias; ao passar de 100 MiB o git recusaria o push da `gh-pages` depois de a `dados-base` já ter sido publicada. Como a URL de Release não serve com CORS, mapa no navegador precisa de cópia hospedada por quem consome (ver `docs/usar-os-dados.md`). A chave `arquivos.pmtiles` do manifest continua, com a URL nova. Os GeoJSON, o manifest e o relatório continuam onde estavam
- fix(export): `exportar` recusa, antes de gravar o manifest, qualquer arquivo do Pages acima de 90 MiB. Sem manifest a guarda de publicação recusa junto, e nada vai para `dados-base`, `gh-pages` nem Release
- fix(guarda): a guarda de publicação recusa quando alguma UF do manifest no ar some do atual e quando o manifest atual não tem as 27 UFs, que é o que o ORCA exige. Antes ela olhava só o total, que deixaria passar uma UF trocada por outra com mais setores e um manifest que o ORCA recusaria inteiro
- fix(ci): a Release de dados só sai se o push da `gh-pages` deu certo, e a `gh-pages` só é publicada se a `dados-base` deu certo. Antes, um push recusado da `gh-pages` (por exemplo, arquivo acima de 100 MiB) deixava sair uma Release `latest` de um dado que não estava no Pages. O job ganha `timeout-minutes: 60` e o comentário da poda deixa de dizer "todo dia" num cron mensal
- fix(normalizacao): com o código IBGE achado, `munic` sai com o nome oficial do IBGE. Antes, a grafia de cada fonte ("AÇU" e "ASSÚ", "SÃO LUÍZ" e "SÃO LUÍS DO PARAITINGA") fazia o mesmo município aparecer duas vezes para quem agrupa por nome, como o ORCA
- fix(normalizacao): data dd/mm/aaaa é lida com o dia primeiro; antes, 05/04/2022 virava 4 de maio
- fix(normalizacao): data no formato `2026-08-05Z` (com fuso e sem hora, como o GeoServer entrega) virava nula

### CHORE
- test(versao): `__version__`, o `pyproject.toml` e o `CITATION.cff` têm de trazer a mesma versão
- refactor(guarda): sai de `scripts/conferir_publicacao.py` o código copiado do ORCA que nenhum workflow usa (`--atual`, `--atual-json`, `--anterior-json` e `contar_json`). A guarda lê sempre o manifest desta execução (`--atual-manifesto`, agora obrigatório); `--anterior 0` fica para a primeira publicação. Os testes das propriedades da guarda passam a usar manifest
- docs: números velhos corrigidos. `usar-os-dados.md` trazia os tamanhos da coleta de 21.429 setores e passa a mostrar como ler `bytes` do `manifest.json`; o BATER tem 8.308 setores publicados, não 8.309, no README e aqui. Os 62 MB de PMTiles e 1,7 GB por ano de `funcionamento.md` saíram com o PMTiles
- chore(ci): a poda mantém só a Release de dados mais recente (eram duas), na mesma ordem de antes: cria a nova, confere que `latest` aponta para ela, baixa os arquivos nacionais por range request e só então apaga as outras. Coleta antiga deixa de ficar baixável; quem precisa dela regera da `dados-base`, que guarda histórico
- test(contrato): teste que trava o contrato v1 com a lista literal das 44 colunas publicadas, na ordem, e das chaves do manifest que o ORCA lê (`contrato`, `ufs` com `arquivo`, `setores`, `sha256` e `por_fonte`, `gerado_em`, `fontes[]`) e que a guarda compara (`total_setores`). Os testes antes comparavam com a própria constante `COLUNAS`, e renomear lá passaria

## [1.1.0] - 2026-11-27

### FEATURES
- feat(logo): ícone próprio para o visualizador. O `beluga-192.png` era a marca inteira, que é 2:1, encaixada num quadrado: sobravam tarjas, a beluga ficava com 20 px de altura e em 32 px virava borrão. O ícone passa a sair do recorte da cabeça com as ondas de sonar, sobre cartão arredondado claro com cantos transparentes, porque o miolo da cabeça é transparente na arte e sem fundo a beluga sumia no painel escuro. O `beluga-icone.png` vira `beluga-marca.png`, que é o que ele sempre foi, o header do README vira WebP e cai de 982 KB para 22 KB, e `scripts/gerar_logos.py` refaz tudo a partir da marca
- feat(workflow): a coleta poda as Releases de dados antigas, guardando as duas mais recentes com a tag junto. Cada coleta publica cerca de 120 MB de artefatos, e em um dia já havia três Releases empilhadas. A poda só roda depois de baixar de verdade, por range request, os arquivos nacionais de `releases/latest/download/`: apagar a coleta anterior antes dessa prova deixaria o país sem dado baixável se a Release nova tivesse subido incompleta. Release de código (`v*`) nunca entra na lista

### CHORE
- docs(readme): seção "Para quem é", com o uso por prefeituras, pesquisa e outros projetos, e seção "Como citar"
- chore(citation): nome completo do autor e ORCID no `CITATION.cff`, que antes trazia só "Hcristos" como sobrenome

## [1.0.0] - 2026-11-27

Primeira publicação do BELUGA: **21.429 setores em 27 UFs**, de 7 fontes, com
as 34 partições coletadas sem falha. Tamanhos medidos: `setores.pmtiles`
62,5 MB, `setores.gpkg` 61,3 MB, `setores.csv` 25,8 MB, `setores.parquet`
20,5 MB, e 143 MB em `v1/` no total.

### FEATURES
- feat(export): GeoPackage, GeoParquet e CSV nacionais, e PMTiles do país inteiro, além do GeoJSON e do Shapefile por UF. Cada arquivo entra no `manifest.json` com tamanho, sha256 e URL estável, na chave nova `arquivos`. O PMTiles fica no Pages, porque é lido por requisição Range e precisa de CORS; os agregados vão para a Release, porque o `gh-pages` guarda histórico e cada megabyte publicado ali fica no repositório para sempre
- feat(export): `exportar` recusa gerar a publicação quando o PMTiles foi pedido e o `tippecanoe` não está no PATH, em vez de publicar sem os tiles. Quem não tem a ferramenta passa `--sem-pmtiles` de propósito. As opções `--sem-agregados` e `--sem-pmtiles` acompanham as `--sem-malha` e `--sem-shapefile` que já existiam
- feat(ci): o workflow de coleta instala o `tippecanoe` e anexa os agregados nacionais à Release de dados. A Release de dados passa a ser a `latest`, e a de código deixa de ser, para `releases/latest/download/` resolver sempre para a coleta mais recente
- docs: `docs/usar-os-dados.md`, para quem consome: o que tem, as URLs de cada formato, como conferir o sha256, exemplos em QGIS, Python com geopandas, DuckDB, R com sf e MapLibre com PMTiles, as licenças por fonte e o versionamento. Mais `CITATION.cff`, validado contra o esquema 1.2.0
- docs: `docs/funcionamento.md`, com o caminho do dado, os comandos, a coleta responsável, as cinco camadas que protegem a publicação, os workflows passo a passo, como reverter cada situação e a ordem da primeira publicação

- feat(catalogo): três fontes municipais novas, todas em ArcGIS REST: Suzano/SP (178 setores de 2019, município sem setor da CPRM), Congonhas/MG (73 setores do PMRR) e o levantamento próprio de Contagem/MG de 2024 (265 pontos geológicos e hidrológicos). A publicação passa de 20.913 para 21.429 setores
- feat(normalizacao): `tipologia.palavras_chave` extrai a tipologia de processo em texto livre por expressão regular, ignorando maiúsculas e acentos, na ordem das regras e sem repetir a mesma tipologia geral
- fix(visualizador): a ficha do setor mostra as tipologias 4 e 5
- feat(catalogo): catálogo de fontes em YAML, um arquivo por fonte, validado por JSON Schema e por regras entre arquivos (id, pasta, sigla única, código IBGE na UF declarada, vocabulário). Primeira versão com 8 fontes: CPRM/SGB, Juiz de Fora, Belo Horizonte, Recife e Contagem verificadas; GeoSampa e DataGEO/IPT não verificadas; GEO-RIO sem setores abertos
- feat(coleta): cliente HTTP com User-Agent identificado, `robots.txt` respeitado (com `Crawl-Delay`), intervalo mínimo por host e retentativa com espera exponencial; coletores `arcgis_rest` (paginação com ordem estável e conferência da contagem) e `arquivo` (recusa HTML e arquivo vazio com HTTP 200)
- feat(normalizacao): esquema comum com as colunas da CPRM que o ORCA usa e colunas de proveniência `bl_*`, todas com até 10 caracteres para sair em Shapefile. Mapeamento declarativo no YAML de cada fonte; valor sem correspondência vira nulo e aviso, com o original preservado
- feat(normalizacao): códigos de setor repetidos viram um setor só quando os atributos são iguais (setor multiparte) ou ganham o id da fonte como sufixo quando são setores diferentes; o código original fica em `bl_num_or`
- feat(cprm): marcação de sobreposição com setores da CPRM (`bl_sob_cp`, `bl_cp_set`, `bl_cp_frac`), sem descartar setor; faixas de borda abaixo de 1% da área não contam
- feat(validacao): checagem de esquema e geometria antes de publicar (erro tira o setor, aviso só reporta) e teste de município pela malha do IBGE, com relatório por fonte
- feat(export): publicação v1 com `setores_<uf>.geojson`, `manifest.json` (contagem, sha256 e fontes) e `relatorio_validacao.json`; Shapefile por UF para as Releases
- feat(visualizador): mapa estático (HTML/JS, Leaflet) para conferir os setores agregados, com filtros por fonte, grau e sobreposição, ficha de proveniência, catálogo e relatório de validação
- feat(ci): workflow mensal de coleta e publicação (dados-base, gh-pages e Release de dados) com a guarda anti-regressão do ORCA, e CI com ruff, mypy, bandit, catálogo e pytest

### FIXES
- fix(export): o PMTiles publicado era MBTiles. O tippecanoe escolhe o formato de saída pela extensão do arquivo, e o temporário da escrita atômica terminava em `.tmp`, então ele gravou SQLite com nome `.pmtiles`, saiu com 0 e o arquivo foi para o ar com tamanho plausível e conteúdo que nenhum leitor de PMTiles abre. O temporário passa a manter a extensão `.pmtiles`, e a exportação confere a assinatura `PMTiles\x03` do arquivo gerado antes de aceitá-lo, porque o formato é decidido por ferramenta externa e extensão não é prova
- fix(export): o PMTiles passa `-n` e `-N` ao tippecanoe. Sem eles, o `name` e o `description` do metadata publicado vinham do nome do arquivo de saída, ou seja, levavam o caminho do temporário
- fix(ci): o manifest anexado a cada Release de dados passa a apontar para a tag daquela coleta, não para `releases/latest/download/`. Release é imutável, e o ponteiro móvel entregaria, no mês seguinte, arquivo cujo sha256 não bate com o manifest que a pessoa está lendo
- fix(ci): a Release de dados só é criada se o empacotamento passou. A condição era `!cancelled()`, que é verdadeiro depois de um passo que falhou, então um `cp` que falhasse criaria uma Release incompleta com `make_latest: true`, e as URLs documentadas dariam 404 por um mês sem nenhuma guarda recusar
- fix(ci): `scripts/empacotar_release.py` copia exatamente o que o manifest lista e reprova se faltar algum arquivo, com teste. Era `cp` em glob, que não conferia nada. Um passo novo confere pela API que `releases/latest` é mesmo a Release de dados, porque input desconhecido em `with:` só gera warning no Actions
- fix(export): a higiene que apaga arquivo de coleta anterior só apaga o que esta execução vai regerar. Antes, `--sem-pmtiles` destruía o PMTiles publicado sem substituto
- fix(export): os cinco escritores limpam o `.tmp` em caminho de erro
- fix(export): o PMTiles deixa de usar `--extend-zooms-if-still-dropping`, que estenderia o zoom além do `-z14` justamente quando ainda há descarte. O arquivo vai para a `gh-pages`, que guarda histórico, então tamanho previsível vale mais que detalhe extra
- fix(export): `num_edif`, `num_domi` e `num_pess` saem como inteiro no CSV, não como `12.0`
- fix(export): `_gravar_atomico` grava com `encoding="utf-8"` explícito. Dependia do locale do processo, e o manifest tem acento
- fix(docs): o exemplo de `geopandas.read_parquet` por URL não funcionava sem `fsspec`, e o de MapLibre não desenhava os pontos de Recife e de Contagem, porque `type: "fill"` ignora ponto e as duas geometrias estão na mesma camada do PMTiles

### CHORE
- chore(ci): as notas da Release de código saem do `CHANGELOG.md` (`scripts/notas_release.py`, com teste), em vez das notas automáticas do GitHub, que listam commits e PRs já visíveis no histórico. Falha se a versão não tiver seção no CHANGELOG
- docs(readme): README reorganizado em torno de propósito, como usar os dados, fontes e créditos, diferenças de produto, como rodar localmente, limitações e licença. O detalhe de operação foi para `docs/funcionamento.md` e o roadmap saiu
- chore(deps): dependabot agrupado, um PR por ecossistema e por mês, em vez de um PR por dependência e por semana. Incorpora os bumps que estavam abertos: jsonschema 4.26.0, pyyaml 6.0.3, typer 0.29.2 e ruff 0.17.5
- chore(deps): `pyarrow` entra como dependência de runtime (GeoParquet) e `duckdb` como de desenvolvimento, com teste que roda a consulta que a documentação promete: exemplo que ninguém executa é exemplo que apodrece
