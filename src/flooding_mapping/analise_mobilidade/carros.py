"""Exposição e conectividade de carros: uso dos trechos em rotas amostradas e cenário hipotético de indisponibilidade.

LIMITES:
- Não há dados de demanda nem de tráfego. Os pares origem-destino são **sorteados uniformemente** entre os nós do maior componente
  fortemente conexo de Porto Alegre (semente fixa). `carro_uso_rotas_amostra` mede a presença do trecho em rotas mais curtas
  dessa amostra, não volume de veículos.
- O cenário é **hipotético**: indisponibiliza um conjunto de trechos e mede o desvio das rotas amostradas que os usavam.
  Não prevê onde nem quando um trecho ficará indisponível.
- A malha e o sentido de circulação vêm de `rede_poa.parquet` (regras de `rede_poa.construir`); sem restrições de conversão.
"""

from __future__ import annotations

import math

import networkx as nx
import numpy as np
import pandas as pd

from ..criticality import screen_segment
from ..robustness import build_graph, remove_segments

N_PARES = 3000
SEMENTE = 20261129


def grafo_dirigivel(trechos: pd.DataFrame) -> nx.DiGraph:
    t = trechos.rename(columns={"segmento_id": "segment_id", "comprimento_m": "length_m", "dirigivel": "drive", "caminhavel": "walk", "sentido": "oneway"})
    return build_graph(t, "drive")


def nos_amostraveis(grafo: nx.DiGraph, nos_em_poa: set) -> list:
    """Nós do maior componente fortemente conexo que pertencem a Porto Alegre (ordenados, para reprodutibilidade)."""
    maior = max(nx.strongly_connected_components(grafo), key=len)
    return sorted(maior & nos_em_poa)


def sortear_pares(nos: list, n: int, semente: int = SEMENTE) -> list[tuple]:
    rng = np.random.default_rng(semente)
    origem, destino = rng.choice(nos, n), rng.choice(nos, n)
    return [(int(o), int(d)) for o, d in zip(origem, destino) if o != d]


def _segmento_da_aresta(grafo: nx.DiGraph, a, b) -> str:
    ids = grafo[a][b]["ids"]
    return min(ids, key=ids.get)


def rota(grafo: nx.DiGraph, origem, destino):
    """(comprimento_m, ids dos trechos) da rota mais curta, ou None se não houver."""
    try:
        d, nos = nx.bidirectional_dijkstra(grafo, origem, destino, weight="length")
    except nx.NetworkXNoPath:
        return None
    return d, [_segmento_da_aresta(grafo, a, b) for a, b in zip(nos[:-1], nos[1:])]


def rotas_base(grafo: nx.DiGraph, pares: list[tuple]) -> pd.DataFrame:
    linhas = []
    for i, (o, d) in enumerate(pares):
        r = rota(grafo, o, d)
        if r:
            linhas.append({"par": i, "origem": o, "destino": d, "comprimento_m": r[0], "ids": r[1]})
    return pd.DataFrame(linhas)


def uso_por_trecho(base: pd.DataFrame) -> pd.DataFrame:
    """Fração das rotas amostradas que usam cada trecho."""
    uso = pd.Series([i for ids in base["ids"] for i in set(ids)]).value_counts()
    return pd.DataFrame({"segmento_id": uso.index, "carro_uso_rotas_amostra": uso.to_numpy() / len(base)})


def cenario_indisponivel(grafo: nx.DiGraph, base: pd.DataFrame, bloqueados: set, nome: str) -> dict:
    """Desvio das rotas amostradas que atravessavam algum trecho de `bloqueados` quando todos eles ficam indisponíveis."""
    afetadas = base[base["ids"].map(lambda ids: not bloqueados.isdisjoint(ids))]
    g = remove_segments(grafo, bloqueados)
    razoes, sem_rota = [], 0
    for r in afetadas.itertuples():
        nova = rota(g, r.origem, r.destino) if r.origem in g and r.destino in g else None
        if nova is None:
            sem_rota += 1
        else:
            razoes.append(nova[0] / r.comprimento_m)
    q = lambda p: round(float(np.quantile(razoes, p)), 3) if razoes else None
    return {"cenario": nome, "trechos_indisponibilizados": len(bloqueados), "rotas_amostradas": len(base),
            "rotas_que_usavam_algum_trecho": len(afetadas), "parcela_das_rotas_afetadas": round(len(afetadas) / len(base), 4),
            "afetadas_sem_rota_alternativa": sem_rota, "afetadas_com_desvio": len(razoes),
            "razao_desvio_mediana": q(0.5), "razao_desvio_p90": q(0.9), "razao_desvio_max": q(1.0),
            "aviso": "Cenário hipotético sobre pares sorteados; não é previsão nem demanda real."}


def desvio_por_trecho(grafo: nx.DiGraph, trechos: pd.DataFrame, ids: list, semente: int = SEMENTE) -> pd.DataFrame:
    """Triagem local de cada trecho isolado (reaproveita `criticality.screen_segment`): razão de desvio e nós isolados.

    `razao_desvio` infinita = sem alternativa dentro da região local de 3 km do trecho, não necessariamente na cidade.
    A razão é relativa ao comprimento do trecho (trechos curtos têm razão alta com desvio pequeno): ver `carro_desvio_extra_m`."""
    por_id = trechos.set_index("segmento_id")
    linhas = []
    for i, sid in enumerate(ids):
        r = screen_segment(grafo, sid, por_id.at[sid, "u"], por_id.at[sid, "v"], por_id.at[sid, "comprimento_m"], semente + i)
        if r:
            razao = r["detour_ratio"] if math.isfinite(r["detour_ratio"]) else np.inf
            comp = float(por_id.at[sid, "comprimento_m"])
            linhas.append({"segmento_id": sid, "carro_razao_desvio_local": razao, "carro_desvio_extra_m": (razao - 1) * max(comp, 1.0) if math.isfinite(razao) else np.inf,
                           "carro_nos_isolados": r["cut_off_nodes"], "carro_perda_eficiencia_local": r["efficiency_lost"]})
    return pd.DataFrame(linhas)
