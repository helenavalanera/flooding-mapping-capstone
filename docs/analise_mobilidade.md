# Análise de mobilidade: triagem territorial e exposição por trecho viário

Análise **offline** (não alimenta o app, não altera as camadas A–E, não treina modelo). Código em `src/flooding_mapping/analise_mobilidade/`, execução com
`.venv/bin/python -m flooding_mapping.analise_mobilidade.executar` (cerca de 50 minutos; `--sem-triagem-local` leva cerca de 8). Saídas em `outputs/tables/analise_mobilidade/`
(fora do Git), com `manifesto.json` (fonte, SHA-256, data, commit do código, parâmetros e regras de cada execução).

Nenhuma classe daqui é risco, previsão de alagamento, profundidade, volume retido ou probabilidade de inundação. São cruzamentos de camadas e de rede.

## Classes por trecho (143.374 trechos de Porto Alegre, 4.922,5 km)

Percentis de A e B calculados **só entre trechos de Porto Alegre** (vias de municípios vizinhos ficam como `fora_do_municipio`). C fica como dimensão independente (`pct_retencao`)
e **não entra em nenhuma classe**: 77% dos trechos têm preenchimento topográfico zero e dividem o mesmo posto; a distribuição precisa de revisão antes de qualquer uso.

| Coluna | Regra | Resultado |
|---|---|---|
| `triagem_territorial` | triagem ampla e relativa: `elevada` = A e B no terço superior (posto ≥ 2/3); `intermediaria` = só um dos dois; `baixa` = nenhum; `sem_dado` = A ou B ausente | elevada 26.473 · intermediária 42.563 · baixa 74.270 · sem dado 68 |
| `sinal_combinado_prioritario` | A e B **simultaneamente** no décimo superior (posto ≥ 0,9) | 3.144 trechos, 382,4 km |

A = geração local (`local_aeq_m1_max_m2`), B = concentração (`contrib_aeq_m1_max_m2`), ambos da Fase 3. Os valores originais de A–E ficam ao lado das classes.
A mudança em relação à primeira versão da espinha (que usava A, B e C e chamava a coluna `suscetibilidade`) é intencional: a coluna agora se chama `triagem_territorial` e usa só A e B.
D (drenagem cadastrada a até 20 m) e E (fração construída do GeoAI, experimental) são contexto e não entram nas classes.

## Transporte coletivo (`coletivo.py`)

- Fonte: `data/raw/gtfs_eptc.zip` (feed `3.5@20250918`, vigência até 2025-12-18). **O feed está vencido há 346 dias na data da execução.** Dia de referência: 2025-10-30 (quinta-feira), 13.085 viagens programadas, 276 linhas, 487 itinerários, 5.234 paradas.
- É serviço **programado** de um período passado. Não é operação atual, atraso, interrupção nem passageiros afetados. Não deve ser apresentado como situação atual.
- Casamento itinerário × trecho por proximidade (pontos a cada 10 m, trecho mais próximo, mínimo de 2 pontos), sem distinguir sentido. Os vértices do GTFS ficam a ~60 m e fora do eixo das ruas: a 15 m casa só 45% dos pontos, a 30 m (adotado) 71%, a 50 m 90%.
  Sensibilidade dos trechos do sinal combinado com linha: 794 (15 m), 905 (30 m), 977 (50 m). **A exposição do coletivo é um limite inferior** e depende da tolerância.
- Saídas: `gtfs_n_linhas`, `gtfs_n_viagens_dia_ref`, `gtfs_n_paradas` por trecho; `coletivo_linhas.csv` (km de cada linha em Porto Alegre, em triagem elevada e em sinal combinado); `coletivo_paradas.parquet`.

## Pedestres (`pedestres.py`)

- Rede caminhável: flag `walk` de `rede_poa.parquet` (4.374,3 km em Porto Alegre).
- **Cobertura de calçadas do OSM é baixa:** 12,3% das vias de tráfego (497,2 km de 4.037,4 km) têm calçada registrada; 140,9 km declaram ausência; **3.399,3 km não têm nenhum registro**. 1.899 trechos têm travessia mapeada.
  Ausência de registro não significa ausência de calçada. Nenhum resultado deve ser lido como "falta de calçada".
- Acesso a paradas: rede caminhável alcançada a até 150 m de caminhada da parada (raio de análise, não medida empírica) e quanto dela está em triagem elevada e em sinal combinado. 1.477 das 5.234 paradas têm trecho de sinal combinado nesse raio; 536 têm o próprio trecho nele.

## Carros (`carros.py`)

- Malha dirigível e sentido: `rede_poa.parquet`. **Sem dados de demanda ou tráfego.** Foram sorteados 3.000 pares origem-destino (semente 20261129) entre os nós do maior componente fortemente conexo de Porto Alegre; `carro_uso_rotas_amostra` é a presença do trecho nas rotas mais curtas dessa amostra, não volume de veículos.
- Triagem local por trecho (reaproveita `criticality.screen_segment`) para os 2.764 trechos dirigíveis do sinal combinado: 199 sem alternativa dentro de 3 km, 165 com nós isolados. Entre os com alternativa, desvio extra mediano de 342 m (p90 1.087 m, máximo 7.824 m). A razão de desvio é relativa ao comprimento do trecho; use `carro_desvio_extra_m` para comparar.
- Cenários de `carros_cenarios.csv` indisponibilizam **todos os trechos de uma classe ao mesmo tempo**. São testes de estresse hipotéticos, não hipóteses sobre eventos reais; parte das rotas "sem alternativa" tem origem ou destino dentro da área bloqueada. A triagem local por trecho é a leitura mais útil.

## Eventos (referência, não validação)

`data/events/events.csv`: 24 bloqueios noticiados (2019-09-17 a 2025-06-18), 19 com coordenada, 5 sem. `evento_referencia_n` conta eventos a até 50 m do trecho: 355 trechos, 28 no sinal combinado e 135 em triagem elevada. São geocodificações aproximadas de fontes oficiais e secundárias e não servem como rótulo, taxa de acerto nem validação. Não há mapa de áreas atingidas de 2024 nos dados (`auditoria_old_drive.md`).

## Agregação por bairro

`matriz_bairros.csv`: por bairro, quilômetros e contagens de triagem elevada, sinal combinado, trechos com linha, linhas e paradas, trechos caminháveis e dirigíveis em sinal combinado, calçada mapeada e eventos de referência. Sem índice único. 756 trechos de Porto Alegre ficaram sem bairro (borda entre as fontes).

## Limitações

1. A triagem é relativa à cidade: "elevada" significa estar no terço superior dos trechos, não ter nível absoluto de alguma coisa.
2. GTFS vencido e casamento por proximidade (limite inferior).
3. Calçadas e travessias do OSM incompletas.
4. Pares de carros sorteados sem demanda; cenários simultâneos são estresse.
5. C sem uso até revisão; D e E são contexto.
6. Licença não confirmada de parte das fontes (`base_legal_dados.md`): nada novo vai para o Git.

## Pendências

- Revisar a distribuição de C (77% de empates) antes de decidir se entra em alguma classe.
- Obter um feed GTFS vigente (ação externa, exige decisão) para falar de itinerários atuais.
- Mapa de áreas atingidas em 2024 ou outra base georreferenciada de ocorrências, se existir fora do backup.
- Sentido de circulação no casamento dos itinerários (hoje ignorado) e casamento por rota em vez de proximidade.
- Mapas dos produtos (suscetibilidade, coletivo, pedestres, carros): ainda não gerados.
- Conectividade a pé por trecho (a triagem local foi feita só para carros).
