# Estado final do projeto

Verificação de 2026-11-29 (branch `develop`, base `ae5a7f4`; as alterações listadas no fim entram em um único commit desta revisão, sem publicação). Só consta o que foi verificado nesta revisão.

## Diagnóstico

| Pergunta | Resposta |
|---|---|
| Pronto para demonstração? | **Sim, localmente**: build com `--mobilidade`, filtros desligados por padrão, camadas e consulta ao clicar funcionando em Chrome (capturas reais em `figuras/mobilidade_0*.png`). Exige os dados locais em `data/` e o `rs.pmtiles`. |
| Pronto para submissão? | **Código, testes e documentação: sim, com ressalvas.** A submissão em si (commit, push, publicação) não foi feita e depende de decisão da autora. |
| Pendências impeditivas | Nenhuma técnica. Dependem de ação da autora: (1) o deploy do Pages (`publicar-site.yml`, manual) para a mobilidade aparecer no site público; a camada já está enviada ao R2 e verificada (3.538 de 3.538 objetos) e `mobilidade_publicada` está ligada em `config/publicacao.json`; (2) a licença do GTFS da EPTC segue não relida: a autora decidiu publicar assim, com atribuição à EPTC, e o risco fica registrado; (3) `data/processed/fase3_web/` **não** será regenerado (decisão da autora; as 5 falhas ficam documentadas). |
| Riscos residuais | Ver "Riscos e inconsistências abertas". |

## Prontidão por funcionalidade (quatro estados)

| Funcionalidade | Implementado | Testado | Demonstrável | Publicado |
|---|---|---|---|---|
| Motor da Fase 3, drenagem, landing, painel (4 abas), site estático | sim | sim | sim | configurado para `https://flooding-mapping-capstone.pages.dev` (não verificado nesta revisão) |
| Classes `triagem_territorial` e `sinal_combinado_prioritario` | sim | sim (`test_analise_mobilidade_espinha.py`) | sim | dados **no R2, verificados** (`mobilidade-9219c7c26844`); **site: deploy do Pages pendente** |
| Coletivo, pedestres e carros por trecho (offline) | sim | sim (`test_analise_mobilidade_modais.py`) | sim (tabelas em `outputs/`) | dados **no R2, verificados** (`mobilidade-9219c7c26844`); **site: deploy do Pages pendente** |
| Camada e filtros de mobilidade no mapa | sim | sim (`test_camada_mobilidade.py`, regressão do build e do escopo) | sim, local | dados **no R2, verificados** (`mobilidade-9219c7c26844`); **site: deploy do Pages pendente** |
| GeoAI, fração construída (E) | sim | sim | sim | experimental |
| Frentes arquivadas | preservadas | fora da suíte atual | não | não |

## Testes (execução de 2026-11-29)

`pytest -q`: **942 passaram, 22 ignorados, 5 falharam** (294,5 s). Na primeira rodada completa eram 925 passando (com os 18 testes de espinha e modais já incluídos); desde então entraram 17 testes (9 da camada de mobilidade e 8 da publicação), sem nenhuma falha nova. As falhas são as mesmas cinco.

### As 5 falhas (preexistentes, não corrigidas de propósito)

| Teste | Causa |
|---|---|
| `test_fase4_camada.py::test_the_distributed_files_correspond_to_the_phase_3_parquets`, `::test_identifiers_are_preserved_unique_and_in_the_order_of_the_index`, `::test_values_equal_the_parquets_and_absence_stays_absence`, `::test_tiles_have_every_stretch_and_the_classes_of_the_data` | `data/processed/fase3_web/` foi gerado em 26/11 sem o recorte municipal (`meta.json` com 176.836 trechos e sem `recorte_municipal`); os testes esperam 143.149 (143.081 com dados, 68 sem). O gerador atual recorta por padrão. |
| `test_landing.py::test_the_page_is_exactly_what_the_generator_produces_from_the_reports` | `tools/gerar_landing.py` lê o `meta.json` do mesmo `fase3_web/` e gera cortes diferentes dos do `inicio/index.html` versionado, que já tem os números do recorte. |

Reprodução: `.venv/bin/python -m pytest tests/test_fase4_camada.py tests/test_landing.py -q` (5 falhas, 32 passam). Confirmado que nenhum arquivo de `data/` foi alterado nesta sessão e que as falhas persistem com os arquivos rastreados modificados revertidos. Comando que regeneraria (**não executado**): `PYTHONPATH=src .venv/bin/python tools/preparar_camada_fase3.py` (~75 s). Efeito: muda o hash local do `meta.json` e deixa de casar com o manifesto publicado `d-b7f6f03555d9` (`config/publicacao.json` ainda aponta para os tiles sem recorte no R2); publicar o mesmo estado exigiria uma nova versão e autorização separada.

## Verificações feitas

- Manifesto de `outputs/tables/analise_mobilidade/`: os 9 SHA-256 das fontes batem com os arquivos; 176.836 trechos únicos, 3.144 de sinal combinado, 5.234 paradas, 276 linhas, 94 bairros.
- O `meta.json` da camada distribuível não tem caminho de máquina, `NaN`, infinito, m² de A e B nem texto de notícias (testado).
- Sem `--mobilidade`, `build_site` devolve `{"territorio":"poa","cabecalhos":True}`, os arquivos são os mesmos e `static/data/` continua com os mesmos 7 arquivos (testado).
- Varredura por `risco alto`, `previsão de enchente`, `probabilidade de alagamento`, `profundidade prevista`, `volume retido`, `rua alagada`, `ponto de alagamento` em README, documentos novos, `mobilidade.js` e `camada_mobilidade.py`: nenhuma ocorrência (as palavras "risco", "previsão", "probabilidade" só aparecem em negações).
- Links relativos de README e dos documentos novos conferidos: nenhum quebrado.

## Reprodução

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]"
make analise-mobilidade SEM_TRIAGEM_LOCAL=1   # ~8 min (sem a variável, ~50 min); precisa de data/ local, GTFS e poa.osm.pbf
make camada-mobilidade                         # data/processed/mobilidade_web/ (~30 s; precisa de GDAL)
make site-mobilidade                           # site/ local com os filtros opcionais
.venv/bin/python -m pytest -p no:cacheprovider -q
```

Capturas: [`tools/demo_mobilidade/README.md`](../tools/demo_mobilidade/README.md).

## Riscos e inconsistências abertas

- Os alvos `make all`, `help`, `servir` e `demo` ainda citam frentes arquivadas (`mobilidade`, `robustez`, PWA); só acrescentei alvos, não mudei os existentes.
- `no_municipio` soma 143.374 trechos e o recorte oficial tem 143.149 (+225 de bairros que passam do limite); 17 trechos do sinal combinado não têm bairro. Documentado, não alterado.
- Os filtros só aparecem com o motor GL (sem WebGL/Leaflet não aparecem). Não foram testados combinados com `--fase3` e `--drenagem` ligadas nem em celular; o clique de mobilidade e o de outras camadas podem coincidir no mesmo ponto (a seleção mostrada é a do último tratador).
- Em Chrome headless o mapa-base de ruas não apareceu nas capturas.
- Em um trecho de via movimentada (Avenida da Azenha) o casamento não achou linha (`Linhas programadas: 0`): é o limite inferior documentado do casamento por proximidade, não ausência de ônibus.
- O manifesto da análise foi gerado antes das alterações do fechamento (o código da análise não mudou depois); o commit de referência nele é `ae5a7f4` (o código novo entra no commit desta revisão).
- Licenças: o GTFS da EPTC segue **não relido** e será publicado por decisão da autora (com atribuição à EPTC); Profill e drenagem seguem o que está em `base_legal_dados.md`. Se a EPTC contestar, a remoção é trocar a chave `mobilidade_publicada` e apagar o prefixo `mobilidade-9219c7c26844` do bucket.
- Não há evidência de campo nem mapa de áreas atingidas de 2024.

## Arquivos novos e alterados (`git status --short`, antes do commit)

```text
 M Makefile
 M README.md
 M docs/README.md
 M docs/documentacao_tecnica_final.md
 M docs/inventario_fontes.md
 M src/flooding_mapping/app/build.py
 M tools/consolidar_documentacao.py
?? docs/analise_mobilidade.md
?? docs/auditoria_old_drive.md
?? docs/checklist_submissao.md
?? docs/estado_final_projeto.md
?? docs/figuras/mobilidade_01_filtros_desligados.png
?? docs/figuras/mobilidade_02_filtros_ligados.png
?? docs/figuras/mobilidade_03_consulta_do_trecho.png
?? docs/historico_frentes_arquivadas.md
?? docs/storytelling_entrega.md
?? src/flooding_mapping/analise_mobilidade/
?? src/flooding_mapping/app/static/mobilidade.js
?? src/flooding_mapping/camada_mobilidade.py
?? tests/arquivo/README.md
?? tests/e2e/arquivo/README.md
?? tests/test_analise_mobilidade_espinha.py
?? tests/test_analise_mobilidade_modais.py
?? tests/test_camada_mobilidade.py
?? tools/demo_mobilidade/
?? tools/preparar_camada_mobilidade.py
```
