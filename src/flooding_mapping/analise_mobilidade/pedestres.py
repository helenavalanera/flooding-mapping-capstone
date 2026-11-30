"""Exposição de pedestres: rede caminhável do OSM, cobertura de calçadas/travessias e acesso a paradas.

LIMITES:
- A rede caminhável é o grafo `walk` de `data/processed/rede_poa.parquet` (regras de `rede_poa.construir`), derivado do OSM.
- **Calçadas e travessias estão pouco mapeadas no OSM de Porto Alegre** (ver `cobertura_osm`). Trecho sem `calcada_mapeada` NÃO quer dizer
  que não há calçada: quer dizer que o OSM não a registra. Nenhum resultado deve ser lido como "falta de calçada".
- O acesso a paradas usa distância ao longo da rede caminhável com raio fixo (`RAIO_ACESSO_M`, parâmetro de análise, não medida empírica).
"""

from __future__ import annotations

from pathlib import Path

import networkx as nx
import numpy as np
import osmium
import pandas as pd

from ..robustness import build_graph

RAIO_ACESSO_M = 150.0
VIAS_PEDONAIS = {"footway", "path", "pedestrian", "steps", "living_street", "track", "cycleway"}
VIAS_SO_PEDONAIS = {"footway", "path", "pedestrian", "steps"}
TAGS_CALCADA = ("sidewalk", "sidewalk:left", "sidewalk:right", "sidewalk:both")
COM_CALCADA = {"both", "left", "right", "yes", "separate", "right;no", "left;no"}
SEM_CALCADA = {"no", "none"}


def atributos_osm(pbf: Path) -> pd.DataFrame:
    """Tags de calçada e travessia por via OSM (`way_id`), lidas do PBF (a tabela de trechos não as traz)."""
    linhas = []
    for o in osmium.FileProcessor(str(pbf), osmium.osm.WAY):
        t = o.tags
        if t.get("highway"):
            linhas.append((o.id, t.get("footway"), t.get("crossing"), *(t.get(k) for k in TAGS_CALCADA)))
    return pd.DataFrame(linhas, columns=["way_id", "footway", "crossing", "sw", "sw_left", "sw_right", "sw_both"])


def marcar_trechos(trechos: pd.DataFrame, atrib: pd.DataFrame) -> pd.DataFrame:
    """Por trecho: `ped_via_pedonal`, `ped_calcada_mapeada` (via com calçada no OSM ou calçada própria), `ped_calcada_sem_registro`
    (via de tráfego sem nenhuma tag de calçada) e `ped_travessia_mapeada`. Exige `way_id` e `highway`."""
    a = atrib.drop_duplicates("way_id").set_index("way_id").reindex(trechos["way_id"])
    lados = a[["sw", "sw_left", "sw_right", "sw_both"]]
    com = lados.isin(COM_CALCADA).any(axis=1).to_numpy()
    sem = lados.isin(SEM_CALCADA).any(axis=1).to_numpy()
    sem_tag = lados.isna().all(axis=1).to_numpy()
    via = trechos["highway"].to_numpy()
    calcada_propria = (a["footway"] == "sidewalk").to_numpy()
    trafego = ~np.isin(via, list(VIAS_SO_PEDONAIS))
    saida = pd.DataFrame({"segmento_id": trechos["segmento_id"].to_numpy()})
    saida["ped_via_pedonal"] = np.isin(via, list(VIAS_SO_PEDONAIS))
    saida["ped_calcada_mapeada"] = com | calcada_propria
    saida["ped_calcada_declarada_ausente"] = sem & ~com & trafego
    saida["ped_calcada_sem_registro"] = sem_tag & trafego & ~calcada_propria
    saida["ped_travessia_mapeada"] = ((a["footway"] == "crossing") | a["crossing"].notna()).to_numpy()
    return saida


def cobertura_osm(trechos: pd.DataFrame, marcas: pd.DataFrame) -> dict:
    """Quanto da rede de Porto Alegre tem calçada/travessia registrada no OSM (em km e em trechos). `trechos`: segmento_id, comprimento_m, no_municipio, caminhavel."""
    d = trechos.merge(marcas, on="segmento_id")
    d = d[d["no_municipio"] & d["caminhavel"]]
    km = lambda m: round(float(d.loc[m, "comprimento_m"].sum()) / 1000, 1)
    trafego = ~d["ped_via_pedonal"]
    return {"km_rede_caminhavel": km(slice(None)), "km_vias_so_pedonais": km(d["ped_via_pedonal"]), "km_vias_de_trafego": km(trafego),
            "km_trafego_com_calcada_mapeada": km(trafego & d["ped_calcada_mapeada"]),
            "km_trafego_calcada_declarada_ausente": km(d["ped_calcada_declarada_ausente"]),
            "km_trafego_sem_nenhum_registro_de_calcada": km(d["ped_calcada_sem_registro"]),
            "pct_trafego_com_calcada_mapeada": round(100 * float(d.loc[trafego & d["ped_calcada_mapeada"], "comprimento_m"].sum() / d.loc[trafego, "comprimento_m"].sum()), 1),
            "n_trechos_travessia_mapeada": int(d["ped_travessia_mapeada"].sum()),
            "aviso": "Calçadas e travessias do OSM são incompletas em Porto Alegre; ausência de registro não significa ausência de calçada."}


def grafo_caminhavel(trechos: pd.DataFrame) -> nx.Graph:
    """Grafo `walk` (reaproveita `robustness.build_graph`); exige segmento_id, u, v, comprimento_m, oneway e walk."""
    t = trechos.rename(columns={"segmento_id": "segment_id", "comprimento_m": "length_m", "dirigivel": "drive", "caminhavel": "walk", "sentido": "oneway"})
    return build_graph(t, "walk")


def acesso_das_paradas(grafo: nx.Graph, paradas: pd.DataFrame, trechos: pd.DataFrame, raio: float = RAIO_ACESSO_M) -> pd.DataFrame:
    """Para cada parada com trecho caminhável atribuído: km da rede caminhável até `raio` m e quanto dela está nas classes de interesse.

    `paradas`: stop_id e segmento_id (trecho caminhável mais próximo). `trechos`: segmento_id, u, v, comprimento_m, triagem_territorial,
    sinal_combinado_prioritario. A rede alcançada são as arestas com as duas pontas dentro do raio, mais o trecho da própria parada.
    """
    por_id = trechos.set_index("segmento_id")
    comp = por_id["comprimento_m"].to_dict()
    elevada = (por_id["triagem_territorial"] == "elevada").to_dict()
    sinal = por_id["sinal_combinado_prioritario"].to_dict()
    linhas = []
    for stop_id, sid in zip(paradas["stop_id"], paradas["segmento_id"]):
        if pd.isna(sid) or sid not in comp:
            continue
        u, v = por_id.at[sid, "u"], por_id.at[sid, "v"]
        if u not in grafo and v not in grafo:
            continue
        alcance = nx.multi_source_dijkstra_path_length(grafo, [n for n in (u, v) if n in grafo], cutoff=raio, weight="length")
        ids = {sid}
        for a in alcance:
            for b, dados in grafo[a].items():
                if b in alcance:
                    ids.update(dados["ids"])
        km = sum(comp[i] for i in ids if i in comp) / 1000
        km_el = sum(comp[i] for i in ids if elevada.get(i)) / 1000
        km_sc = sum(comp[i] for i in ids if sinal.get(i)) / 1000
        linhas.append({"stop_id": stop_id, "acesso_km_rede": km, "acesso_km_triagem_elevada": km_el, "acesso_km_sinal_combinado": km_sc,
                       "acesso_parcela_triagem_elevada": km_el / km if km else np.nan, "acesso_parcela_sinal_combinado": km_sc / km if km else np.nan,
                       "acesso_trecho_da_parada_em_sinal": bool(sinal.get(sid))})
    return pd.DataFrame(linhas)
