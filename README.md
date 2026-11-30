# Flooding Mapping

Como a chuva transforma o território? O Flooding Mapping é um **estudo** de como o escoamento superficial tende a se distribuir em Porto Alegre e de onde há condições mais favoráveis à concentração e à retenção de água. Estima, por trecho de rua e para chuvas hipotéticas de 10, 20 e 30 mm, a **geração** de escoamento, a **concentração** (contribuição acumulada a montante) e a **propensão topográfica à retenção**, e mostra a **drenagem cadastrada** como contexto. O produto reúne uma landing page com os resultados, um WebGIS (mapa 3D com alternativa 2D), um simulador de cenários e uma frente experimental de **GeoAI**.

**O que não é:** previsão de alagamentos, de profundidade ou de duração da água; serviço em tempo real; substituto da Defesa Civil. Os resultados são estimativas condicionadas a uma chuva hipotética e uniforme.

**Dados:** O estudo utiliza dados geoespaciais públicos, provenientes de bases governamentais e iniciativas de dados abertos, reutilizados para fins de pesquisa, análise e desenvolvimento de produtos geoespaciais. As fontes originais são referenciadas na documentação técnica. Isso descreve a abordagem do estudo e **não** significa que todas as bases, dados derivados ou produtos processados tenham licença aberta irrestrita: a condição de cada fonte (inclusive as licenças ainda por confirmar) está em [`docs/inventario_fontes.md`](docs/inventario_fontes.md). A licença MIT cobre o código do projeto, não os dados de terceiros.

**Documentação:** [metodologia](docs/metodologia.md) · [glossário](docs/glossario.md) · [catálogo de dados](docs/catalogo_dados.md) · [inventário de fontes](docs/inventario_fontes.md) · [referências bibliográficas](docs/referencias_bibliograficas.md) · [aderência ao Capstone](docs/capstone_requisitos.md) · [análise de mobilidade](docs/analise_mobilidade.md) · [documentação técnica final](docs/documentacao_tecnica_final.md) · [estado final](docs/estado_final_projeto.md) · [índice de documentos](docs/README.md).

## Território e escopo

O produto ativo cobre **exclusivamente o município de Porto Alegre (RS)**: território, dados, resultados, mapas, simulador e documentação. O experimento de GeoAI usa o recorte territorial do município. A interface atual tem a landing (`inicio/`) e o painel
com quatro áreas: Resultados, Mapa (dimensões A a D: geração, concentração, propensão topográfica à retenção e drenagem cadastrada), Simulador e Proveniência.

Arquitetura, stack, fluxo de dados, decisões, regras de classificação e limitações estão na [documentação técnica](docs/documentacao_tecnica_final.md); este README resume só o que está ativo.

## Escoamento superficial e GeoAI (Fases 3 a 5)

O projeto responde: **dada uma chuva (cenários de 10, 20 e 30 mm), como o escoamento superficial tende a se distribuir pelo território e onde há condições mais favoráveis à concentração e à retenção de água?**

- **Motor determinístico (Fase 3):** V = P × A × C ÷ 1000 sobre a grade de 30 m, com contribuição acumulada a montante e indicador topográfico por trecho de rua. É a referência oficial e não é alterado pela GeoAI. Método e limites: [`docs/fase3_motor.md`](docs/fase3_motor.md).
- **Aplicação (Fases 4 e 4.1):** landing page (`/inicio/`), mapa de análise (dimensões A a D: geração, concentração, topografia e drenagem), aba Resultados, Simulador de cenários e Proveniência, em um site estático (`make site`): a raiz leva à landing e o painel é `painel.html`. Não há servidor nem API na versão atual. Ver [`docs/mapa_simulador_pwa.md`](docs/mapa_simulador_pwa.md) e [`docs/resultados_executivos.md`](docs/resultados_executivos.md).
- **GeoAI experimental (Fase 5):** estima, a partir do Sentinel-2 (Random Forest) e de embeddings AlphaEarth, a **fração construída por célula de 30 m**, com incerteza, e compara com a Profill 2022 em blocos espaciais não vistos. Módulo independente `src/flooding_mapping/geoai/`; **não alimenta o motor nem a interface**. Hipótese, protocolo, resultados e decisão: [`docs/geoai_fase5.md`](docs/geoai_fase5.md) e [`docs/geoai_resultados.md`](docs/geoai_resultados.md).

Reproduzir o experimento (precisa de internet para as imagens; os dados ficam em `data/interim/geoai/` e `data/processed/geoai/`, fora do Git; ~3,3 GB de imagens e ~0,8 GB de embeddings):

```bash
export PYTHONPATH=src
.venv/bin/python tools/executar_geoai.py cenas          # catálogo STAC e qualidade de cada cena no município
.venv/bin/python tools/executar_geoai.py baixar         # recortes das 30 cenas escolhidas (~25 min)
.venv/bin/python tools/executar_geoai.py atributos      # composição mediana e atributos de 30 m (~14 min)
.venv/bin/python tools/executar_geoai.py aef-baixar     # embeddings AlphaEarth 2020 (~14 min)
.venv/bin/python tools/executar_geoai.py aef-atributos  # embeddings agregados à grade (~30 s)
.venv/bin/python tools/executar_geoai.py avaliar        # validação espacial, métricas, COG e manifesto (~1 h em 8 GB de RAM)
.venv/bin/python tools/gerar_relatorio_geoai.py         # docs/geoai_resultados.md
.venv/bin/python -m pytest tests/test_geoai.py          # testes das peças (dados sintéticos)
```

Pré-requisito: `data/processed/uso_solo/` (Profill) gerado como em `docs/fase3_motor.md`. Nada do experimento substitui os resultados oficiais.

## Mobilidade: filtros opcionais do mapa

Cruza a triagem territorial por trecho com o transporte coletivo, a rede caminhável e a malha dirigível de Porto Alegre. **Não é previsão de alagamento, risco, profundidade nem probabilidade**, e não mede a operação atual do transporte. Método, regras, números e limites: [`docs/analise_mobilidade.md`](docs/analise_mobilidade.md).

- **Classes por trecho:** `triagem_territorial` (A e B no terço superior, relativa à cidade) e `sinal_combinado_prioritario` (A e B simultaneamente no décimo superior; 3.144 trechos). A topografia (C) fica como dimensão independente e fora das classes.
- **No mapa (opcional, desligado por padrão):** trechos prioritários, linhas e paradas de ônibus (GTFS programado, feed vencido), rede caminhável em triagem elevada, consulta de atributos ao clicar (inclui desvio local para carros e registro de calçada no OpenStreetMap) e síntese por bairro. Sem a camada, nada disso aparece e o site é o mesmo de antes.

```bash
export PYTHONPATH=src
.venv/bin/python -m flooding_mapping.analise_mobilidade.executar --sem-triagem-local   # ~8 min; sem a flag, ~50 min (triagem local de desvio por trecho)
.venv/bin/python tools/preparar_camada_mobilidade.py                                   # data/processed/mobilidade_web/ (fora do Git)
.venv/bin/python -m flooding_mapping.app.build --out site --sem-publicacao --mobilidade data/processed/mobilidade_web
```

Pré-requisitos: dados da Fase 3, drenagem e GeoAI em `data/processed/`, `data/raw/gtfs_eptc.zip`, `data/interim/poa.osm.pbf` e GDAL (`ogr2ogr`). As saídas ficam em `outputs/tables/analise_mobilidade/` (fora do Git), com `manifesto.json` (fontes, SHA-256, regras).

## Como executar (clone limpo)

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]"   # versões exatas testadas: requirements.lock.txt
make site                         # monta site/ (interface estática); camadas derivadas e mapa-base não vão no Git: --fase3 e --drenagem os acrescentam
python -m http.server -d site     # abre a landing; o painel é painel.html
.venv/bin/python -m pytest -p no:cacheprovider -q
```

Um clone limpo executa os testes compatíveis com os dados que tem: os que dependem de dados que **não vão ao Git** (rede de ruas, Parquets derivados, tiles, mapa-base e a lista de alagamentos da Prefeitura) são ignorados com uma mensagem clara, e os testes com
dados **sintéticos** (`tests/sinteticos.py`, `tests/dados/alagamentos_sinteticos.csv`) rodam sempre. Os testes de navegador exigem `PLAYWRIGHT_CORE` (caminho do `playwright-core`) e `CHROME_PATH`. As análises com dados reais rodam no ambiente local, quando os dados autorizados estão no disco (`data/raw/`, ver `docs/inventario_fontes.md`).

## Fontes de dados do estudo atual e licenças

| Fonte | Uso | Licença / atribuição |
|---|---|---|
| Sentinel-2 L2A (Copernicus; COG na AWS Open Data via catálogo Element 84 Earth Search) | Imagens da GeoAI (Fase 5) | Dados Copernicus Sentinel: livres, completos e abertos (aviso legal do Copernicus); contém dados Copernicus Sentinel modificados |
| Satellite Embedding V1 anual / AlphaEarth Foundations (Google e Google DeepMind; `gs://alphaearth_foundations`) | Embeddings da GeoAI (Fase 5) | CC BY 4.0. Atribuição exigida: "The AlphaEarth Foundations Satellite Embedding dataset is produced by Google and Google DeepMind." |
| Uso e ocupação do solo, Profill 2022 (Prefeitura de Porto Alegre) | Rótulos e referência da GeoAI; coeficientes do motor | Direitos: "PROFILL, 2023". Licença não declarada pelo serviço; regularização documental conduzida à parte pela responsável; derivados agregados publicados com atribuição (`docs/base_legal_dados.md`); os parquets e os tiles ficam fora do Git por tamanho |
| Copernicus DEM GLO-30 (AWS Open Data) | Relevo | © DLR e.V. 2010–2014 e © Airbus Defence and Space GmbH 2014–2018, fornecido no âmbito do COPERNICUS pela União Europeia e ESA |
| OpenStreetMap via [Geofabrik](https://download.geofabrik.de/south-america/brazil/sul.html) | Rede viária (trechos), rede caminhável, calçadas e travessias (incompletas), água e mapa-base | ODbL — © colaboradores do OpenStreetMap |
| Drenagem cadastrada (Prefeitura de Porto Alegre) | Camada de contexto, fora do cálculo | Licença não declarada pelo serviço; regularização documental conduzida à parte pela responsável; derivados agregados publicados com atribuição (`docs/base_legal_dados.md`); os parquets e os tiles ficam fora do Git por tamanho |
| GTFS da EPTC (feed 3.5@20250918, vigência até 2025-12-18, **vencido**) | Itinerários e paradas programados (mobilidade) | CC Atribuição segundo o portal; **licença não relida** (a publicação das linhas e paradas foi decidida pela autora, com atribuição à EPTC; ver `docs/inventario_fontes.md`) |
| Open-Meteo (reanálise baseada em ERA5) | Posição dos cenários de 10, 20 e 30 mm entre os eventos de 2017 a 2026 | Registro do software em CC BY 4.0; termos da API de dados não relidos; só números agregados |

Condição de cada fonte, derivados e pendências de licença: [`docs/inventario_fontes.md`](docs/inventario_fontes.md). Avisos de terceiros do mapa-base: `src/flooding_mapping/app/static/vendor/mapa/AVISOS.md`. O código está sob licença MIT (`LICENSE`); essa licença
**não** cobre os dados de terceiros.

## Estrutura do repositório (estudo atual)

```text
config/                     fase3_motor.yaml, geoai.yaml, referencias.yaml (59 referências), coeficientes do uso do solo
src/flooding_mapping/       escoamento.py, fluxo.py, motor_acumulo.py (motor da Fase 3), camada_fase3.py, camada_drenagem.py e camada_mobilidade.py (distribuição),
                            analise_mobilidade/ (classes, coletivo, pedestres e carros por trecho; offline),
                            resultados.py, geoai/ (experimento da Fase 5), dados_restritos.py (dados que não vão ao Git)
src/flooding_mapping/app/   static/ (interface atual), entrada/ (raiz do site), build.py (montagem)
tools/                      executar_fase3.py, preparar_camada_*.py (fase3, drenagem, geoai, mobilidade), gerar_landing.py, gerar_referencias.py, executar_geoai.py, ...
docs/                       metodologia.md, glossario.md, inventario_fontes.md, referencias_bibliograficas.md, fase3_*.md, geoai_*.md
tests/                      pytest (com dados sintéticos) e tests/e2e (navegador)
reports/qa/                 relatórios de qualidade e de resultados (números agregados)
data/                       dados brutos, intermediários e derivados: NÃO versionados (só data/raw/manifest.json)
```

## Limitações para quem usa o projeto

- Os resultados da Fase 3 são estimativas condicionadas a chuvas hipotéticas e uniformes de 10, 20 e 30 mm; não validam alagamentos reais. Os dados de acumulação de água cotidianos georreferenciados não são públicos; não há evidência de campo no repositório.
- Mobilidade: o GTFS está **vencido** (serviço programado de 2025), o casamento dos itinerários com as ruas é por proximidade (a exposição do coletivo é limite inferior), as calçadas do OpenStreetMap são incompletas e os desvios de carros usam pares sorteados, sem demanda. Detalhes em [`docs/analise_mobilidade.md`](docs/analise_mobilidade.md).
- A camada C (topografia) tem 77% dos trechos com o mesmo valor e não entra nas classes.
- Cinco testes falham por um artefato local desatualizado (`data/processed/fase3_web/` sem o recorte municipal); causa e comando de regeneração na [documentação técnica](docs/documentacao_tecnica_final.md) e em [`docs/estado_final_projeto.md`](docs/estado_final_projeto.md).
- Os dados derivados e as saídas ficam fora do Git; várias fontes têm licença não confirmada (`docs/inventario_fontes.md`, `docs/base_legal_dados.md`).

## Aplicação

Endereço de publicação configurado em `config/publicacao.json`: <https://flooding-mapping-capstone.pages.dev> (não verificado nesta revisão). Os filtros de mobilidade são opcionais e ficam desligados por padrão. Os dados da camada estão no R2 (prefixo `mobilidade-9219c7c26844`, conferidos) e declarados em `config/publicacao.json`, então o build de produção os liga; eles aparecem no site público depois do próximo deploy do Pages. Procedimento: [`docs/r2_cache.md`](docs/r2_cache.md); mais informações na [documentação técnica](docs/documentacao_tecnica_final.md).
