# Auditoria do backup no Drive (old/ e dados)

Data da auditoria: 2026-11-29. Somente leitura: nada foi baixado, movido ou apagado.

Backup auditado: `Backup_Flooding_Mapping_2026-11-27` (Drive), segundo o LEIAME: cópia completa, ramo `develop`, commit `32293cf`. O LEIAME cita `MANIFESTO_SHA256.txt`; o manifesto ainda não foi lido nem conferido.

## Estrutura

| Pasta | Conteúdo observado |
|---|---|
| `01_codigo_git/` | bundle do Git e árvore do `develop` (não listados em detalhe) |
| `02_dados/` | `raw`, `interim`, `processed`, `events` |
| `03_documentacao/` | documentação técnica (não listada em detalhe) |
| `old/` | `frente_estadual_arquivada`, `outputs`, `artifacts`, `notebooks`, `site`, `data_raw`, `data_interim` |

## Respostas às perguntas do plano

| Pergunta | Resposta | Base |
|---|---|---|
| Há GTFS mais novo que o local? | **Não encontrado.** Só há `gtfs_eptc.zip` (7.745.077 bytes, mod. 2026-10-25), em `old/data_raw` e `02_dados/raw`, com o mesmo tamanho do arquivo local. O feed continua expirado (calendário 2025-09-12 a 2025-12-12). | busca por `gtfs`/`eptc` no backup inteiro |
| Há mapa de áreas atingidas em 2024? | **Não encontrado.** Os arquivos com "2024" no nome são séries de precipitação (`precipitation_sum_2024_NN.json`) e `lead1_`/`lead2_2024-11-27_…parquet` (previsão). Nenhum é mancha de inundação. | busca por `2024`, `inunda`, `mancha`, `atingid` |
| Há camada de pedestres própria? | **Não encontrada.** Nenhum arquivo com `pedestre`, `walk`, `calcada`, `sidewalk`, `crossing` ou `travessia` no nome. A fonte continua sendo o OSM (`sul-latest.osm.pbf`, 428.367.327 bytes) e os flags `walk`/`foot` de `segments.parquet`. | idem |
| Há notebooks ou scripts reaproveitáveis? | **Sim, um:** `manchas_base.py` (grade de 100 m, 94 bairros, água do OSM, EPSG:31982), útil como base de mapas. Não traz mancha de inundação. A pasta `old/notebooks` aparece vazia na listagem (não confirmado: a consulta retornou vazio). | leitura do arquivo |

## Material arquivado relevante

- `old/frente_estadual_arquivada/README.md`: descreve o que foi arquivado (PWA, painel estadual, DAER, S2iD, CPRv BM, previsão de 72 h). Nada disso é usado pela interface atual.
- DAER: `daer_trechos.parquet` (17.980.545 bytes) e `daer_segmentos.parquet` (19.640.829 bytes), em `old/data_interim`. Licença não confirmada. Fora do escopo desta análise (Porto Alegre).
- Validação do GTFS: `gtfs_validation.{md,json}`, `gtfs_mobilitydata_validator.md` e o jar `gtfs-validator-8.0.1-cli.jar` (40 MB). Não executável aqui (sem Java).
- Outros: `waterways_sul.osm.pbf`, `municipios.parquet`, `old/outputs` (`tables`, `maps`, `web`).

## Limites desta auditoria

- Listei só alguns níveis. Subpastas de `02_dados/processed`, `02_dados/interim`, `old/outputs/tables` e `old/artifacts` não foram abertas.
- Algumas listagens vieram paginadas; não percorri todas as páginas.
- As buscas por nome não encontram arquivos com nomes diferentes dos termos usados.
- O manifesto SHA-256 não foi lido, então a integridade do backup não foi verificada.

## Consequências para a análise de mobilidade

1. Nada precisa ser baixado do Drive para as etapas 2 e 3: os dados locais são equivalentes ou mais completos.
2. O GTFS será usado como está, com a data do feed declarada como limitação.
3. **Não há mancha de inundação de 2024.** A comparação com eventos usará só `data/events/events.csv` e os pontos alagados de 2013–2014. Se a mancha de 2024 existir fora deste backup, precisa vir de outra fonte.
4. Pedestres: a cobertura de calçadas e travessias do OSM tem de ser medida antes de qualquer interpretação.
