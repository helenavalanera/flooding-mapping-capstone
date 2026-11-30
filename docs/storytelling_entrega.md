# Storytelling da entrega

Roteiro para a apresentação e a submissão. **Cada afirmação está marcada:** **[C]** confirmada (há arquivo, manifesto ou teste que a sustenta), **[H]** hipótese ou interpretação, **[F]** possibilidade futura (não existe hoje). Nada aqui é validação preditiva.

## 1. Problema e motivação
- **[C]** Porto Alegre tem uma base pública georreferenciada de alagamentos cotidianos incompleta; o estudo parte do território (relevo, uso do solo, drenagem cadastrada), não de ocorrências ([`metodologia.md`](metodologia.md), [`auditoria_fontes_drenagem_poa.md`](auditoria_fontes_drenagem_poa.md)).
- **[H]** Saber onde condições de escoamento e topografia favorecem o acúmulo de água, e quais elementos da mobilidade passam por esses lugares, ajuda a priorizar investigação e planejamento.

## 2. Pergunta de pesquisa
**Dada uma chuva hipotética (10, 20 e 30 mm), como o escoamento superficial tende a se distribuir por trecho de rua em Porto Alegre e onde essa distribuição coincide com corredores do transporte coletivo, rotas caminháveis e a malha dirigível?** A segunda parte é uma análise de exposição potencial, não de interrupções reais.

## 3. Metodologia
- **[C]** Motor determinístico V = P × A × C ÷ 1000 sobre grade de 30 m, com contribuição acumulada a montante e indicador topográfico por trecho ([`fase3_motor.md`](fase3_motor.md)). A (geração), B (concentração), C (topografia), D (drenagem cadastrada, contexto) e E (GeoAI, experimental).
- **[C]** Classes por trecho só com A e B: `triagem_territorial` (terço superior) e `sinal_combinado_prioritario` (décimo superior de A e B ao mesmo tempo); C fora das classes ([`analise_mobilidade.md`](analise_mobilidade.md)).
- **[C]** Cruzamento por trecho com GTFS (itinerários e paradas programados), rede caminhável do OpenStreetMap e malha dirigível; desvio local e cenários de indisponibilidade são hipotéticos.

## 4. Fontes e cobertura
- **[C]** Fontes, versões, datas e SHA-256 em `outputs/tables/analise_mobilidade/manifesto.json` (nove hashes conferidos) e em [`inventario_fontes.md`](inventario_fontes.md).
- **[C]** GTFS da EPTC `3.5@20250918`, **vencido** na data da execução (346 dias); o casamento de itinerários cobre cerca de 71% dos pontos a 30 m (limite inferior).
- **[C]** Calçadas registradas no OpenStreetMap em 12,3% das vias de tráfego de Porto Alegre; travessias em 1.899 trechos.
- **[C]** Não há mapa de áreas atingidas de 2024 nem evidência de campo no repositório nem no backup do Drive ([`auditoria_old_drive.md`](auditoria_old_drive.md)).

## 5. Arquitetura
**[C]** Site estático (landing + painel de quatro abas), camadas derivadas opcionais (Fase 3, drenagem, GeoAI e, agora, mobilidade), todas com `meta.json` e SHA-256. A mobilidade é um grupo de filtros dentro do mapa, desligado por padrão, sem nova aba ([`documentacao_tecnica_final.md`](documentacao_tecnica_final.md), seção 12).

## 6. Indicadores efetivamente confirmados
| Indicador | Valor | Evidência |
|---|---|---|
| Trechos analisados (Porto Alegre) | 143.374 (4.922,5 km) | `manifesto.json` |
| Triagem territorial | elevada 26.473 · intermediária 42.563 · baixa 74.270 · sem dado 68 | `manifesto.json` |
| Sinal combinado prioritário | 3.144 trechos, 382,4 km | `manifesto.json` |
| Sinal combinado com linha de ônibus programada | 905 trechos (794 a 15 m, 977 a 50 m) | `manifesto.json` |
| Paradas com sinal combinado a 150 m de caminhada | 1.477 de 5.234 (536 no próprio trecho) | `coletivo_paradas.parquet` |
| Trechos prioritários dirigíveis sem alternativa local (3 km) | 199 de 2.764; desvio extra mediano de 342 m entre os que têm | `matriz_trechos.parquet` |
| Eventos noticiados a até 50 m | 355 trechos (28 no sinal combinado, 135 em triagem elevada) | `matriz_trechos.parquet` |

## 7. Resultados territoriais e de mobilidade
- **[C]** Ranking exploratório por quilômetros de sinal combinado: Sarandi (28,5 km), Partenon (22,2), Restinga (17,5), São Geraldo (11,9) e Navegantes (11,5); em parcela da malha do bairro, São Geraldo (31,8%) e Navegantes (21,2%) ficam à frente dos demais dessa lista (`matriz_bairros.csv`). É contagem do que foi cruzado, não ordem de risco.
- **[C]** Os filtros do mapa mostram essas camadas e o atributo de cada trecho ao clicar (capturas reais: [`figuras/mobilidade_01_filtros_desligados.png`](figuras/mobilidade_01_filtros_desligados.png), [`02`](figuras/mobilidade_02_filtros_ligados.png), [`03`](figuras/mobilidade_03_consulta_do_trecho.png)).
- **[H]** Trechos do sinal combinado que coincidem com linhas e paradas são lugares em que uma ocorrência de acúmulo de água *poderia* afetar o transporte; isto exige dados operacionais para ser testado.

## 8. Evidências de campo
**[C]** Não existe. Os 24 eventos de `events.csv` são bloqueios noticiados (EPTC e imprensa) e servem só como referência espacial. **[F]** Observações de campo e uma base de ocorrências georreferenciadas permitiriam comparar o sinal com o que de fato acumulou água.

## 9. Limitações
Estimativas condicionadas a chuvas hipotéticas e uniformes; triagem relativa à cidade; GTFS vencido e casamento por proximidade; calçadas do OpenStreetMap incompletas; desvios sem demanda; C com 77% de empates; licenças de parte das fontes não confirmadas. Cinco testes de um artefato local desatualizado falham e estão documentados ([`estado_final_projeto.md`](estado_final_projeto.md)).

## 10. Contribuição e próximos passos
- **[C]** Contribuição: uma cadeia rastreável do território à exposição da mobilidade por trecho, com classes transparentes, avisos de uso e sem índice único.
- **[F]** Próximos passos: GTFS vigente (e confirmar a licença), revisar a distribuição de C, considerar o sentido de circulação no casamento dos itinerários, conectividade a pé por trecho, evidência de campo e uma nova versão dos dados distribuídos com o recorte municipal (exige autorização).
