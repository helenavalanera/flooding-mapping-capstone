"""Exposição do transporte coletivo: itinerários e paradas do GTFS da EPTC casados com os trechos viários.

LIMITES (valem para toda saída deste módulo):
- O GTFS descreve serviço **programado** de um feed com vigência encerrada (ver `metadados_feed`). Nada aqui é operação atual,
  atraso, interrupção nem passageiros afetados.
- Os itinerários (`shapes`) são casados aos trechos por proximidade geométrica (`TOLERANCIA_M`), sem distinguir o sentido de circulação.
  Em vias paralelas a menos da tolerância o casamento pode escolher o trecho vizinho; `cobertura_casamento` mede quanto da linha casou.
  Os vértices dos itinerários são esparsos (mediana ~60 m) e deslocados do eixo das ruas: com 30 m casa cerca de 70% dos pontos amostrados.
  Os trechos que não casam não são "sem linha": a exposição do coletivo deve ser lida como **limite inferior**.
- "Viagens no dia de referência" conta viagens programadas numa data dentro da vigência do feed, não o movimento real.
"""

from __future__ import annotations

import hashlib
import zipfile
from datetime import date, datetime
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import LineString

CRS_METRICO = "EPSG:31982"
DATA_REFERENCIA = "20251030"     # quinta-feira dentro da vigência do feed; a mesma de reports/qa/gtfs_validation.md
PASSO_M = 10.0                   # espaçamento dos pontos amostrados ao longo do itinerário
TOLERANCIA_M = 30.0              # distância máxima ponto→trecho; os vértices do GTFS ficam a ~60 m e fora do eixo das ruas (15 m casa só 45% dos pontos)
MIN_PONTOS = 2                   # pontos casados num trecho para o itinerário contar como "passando" por ele (~20 m)
DIST_PARADA_M = 50.0             # distância máxima parada→trecho para atribuir a parada ao trecho
DIAS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def sha256(arquivo: Path) -> str:
    h = hashlib.sha256()
    with open(arquivo, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def ler_feed(zip_gtfs: Path) -> dict[str, pd.DataFrame]:
    """Tabelas do GTFS que a análise usa. `stop_times` só com as colunas necessárias."""
    with zipfile.ZipFile(zip_gtfs) as z:
        ler = lambda n, **k: pd.read_csv(z.open(n), dtype=str, **k)
        return {"feed_info": ler("feed_info.txt"), "calendar": ler("calendar.txt"), "calendar_dates": ler("calendar_dates.txt"),
                "trips": ler("trips.txt"), "routes": ler("routes.txt"), "stops": ler("stops.txt"), "shapes": ler("shapes.txt"),
                "stop_times": ler("stop_times.txt", usecols=["trip_id", "stop_id"])}


def servicos_ativos(calendar: pd.DataFrame, calendar_dates: pd.DataFrame, data: str) -> set[str]:
    """`service_id` ativos na data (AAAAMMDD): calendário semanal dentro da vigência, mais as exceções de `calendar_dates`."""
    dia = DIAS[datetime.strptime(data, "%Y%m%d").weekday()]
    dentro = (calendar["start_date"] <= data) & (calendar["end_date"] >= data) & (calendar[dia] == "1")
    ativos = set(calendar.loc[dentro, "service_id"])
    ex = calendar_dates[calendar_dates["date"] == data]
    ativos |= set(ex.loc[ex["exception_type"] == "1", "service_id"])
    ativos -= set(ex.loc[ex["exception_type"] == "2", "service_id"])
    return ativos


def metadados_feed(feed: dict, zip_gtfs: Path, data_referencia: str, hoje: date | None = None) -> dict:
    """Rastreabilidade do feed e a condição de vigência na data da execução."""
    hoje = hoje or date.today()
    info = feed["feed_info"].iloc[0]
    cal = feed["calendar"]
    fim = datetime.strptime(info["feed_end_date"], "%Y%m%d").date()
    return {"arquivo": str(zip_gtfs), "sha256": sha256(zip_gtfs), "feed_publisher_name": info["feed_publisher_name"],
            "feed_version": info["feed_version"], "feed_start_date": info["feed_start_date"], "feed_end_date": info["feed_end_date"],
            "calendario_inicio": cal["start_date"].min(), "calendario_fim": cal["end_date"].max(),
            "data_referencia": data_referencia, "data_da_execucao": hoje.isoformat(), "feed_vigente_na_execucao": bool(fim >= hoje),
            "dias_desde_o_fim_do_feed": max((hoje - fim).days, 0),
            "aviso": "Serviço programado de um feed com vigência encerrada; não representa a operação atual."}


def viagens_do_dia(feed: dict, data: str) -> pd.DataFrame:
    ativos = servicos_ativos(feed["calendar"], feed["calendar_dates"], data)
    return feed["trips"][feed["trips"]["service_id"].isin(ativos)].copy()


def linhas_dos_itinerarios(shapes: pd.DataFrame, ids: set[str]) -> gpd.GeoDataFrame:
    """Um LineString por `shape_id` (EPSG:31982), na ordem de `shape_pt_sequence`."""
    s = shapes[shapes["shape_id"].isin(ids)].copy()
    s["seq"] = s["shape_pt_sequence"].astype(int)
    s = s.sort_values(["shape_id", "seq"])
    s["lon"], s["lat"] = s["shape_pt_lon"].astype(float), s["shape_pt_lat"].astype(float)
    linhas = {sid: LineString(np.column_stack([g.lon.to_numpy(), g.lat.to_numpy()])) for sid, g in s.groupby("shape_id") if len(g) >= 2}
    return gpd.GeoDataFrame({"shape_id": list(linhas)}, geometry=list(linhas.values()), crs="EPSG:4326").to_crs(CRS_METRICO)


def amostrar(linhas: gpd.GeoDataFrame, passo: float = PASSO_M) -> tuple[np.ndarray, np.ndarray]:
    """Pontos a cada `passo` metros (e o último vértice) ao longo de cada linha: (pontos, índice da linha)."""
    geoms = linhas.geometry.to_numpy()
    n = np.maximum(np.ceil(shapely.length(geoms) / passo).astype(int) + 1, 2)
    dono = np.repeat(np.arange(len(geoms)), n)
    pos = np.concatenate([np.linspace(0, 1, k) for k in n])
    return shapely.line_interpolate_point(geoms[dono], pos, normalized=True), dono


def casar_itinerarios(linhas: gpd.GeoDataFrame, trechos: gpd.GeoDataFrame, tolerancia: float = TOLERANCIA_M,
                      min_pontos: int = MIN_PONTOS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Casa cada ponto amostrado ao trecho mais próximo (até `tolerancia`).

    Devolve (pares, cobertura). `pares`: shape_id × segmento_id com `n_pontos` >= `min_pontos`.
    `cobertura`: por shape_id, fração dos pontos que casaram com algum trecho.
    """
    pontos, dono = amostrar(linhas)
    arvore = shapely.STRtree(trechos.geometry.to_numpy())
    ip, it = arvore.query_nearest(pontos, max_distance=tolerancia, all_matches=False)
    casou = np.zeros(len(pontos), dtype=bool)
    casou[ip] = True
    tab = pd.DataFrame({"i_linha": dono[ip], "i_trecho": it})
    pares = tab.groupby(["i_linha", "i_trecho"]).size().rename("n_pontos").reset_index()
    pares = pares[pares["n_pontos"] >= min_pontos]
    pares["shape_id"] = linhas["shape_id"].to_numpy()[pares["i_linha"]]
    pares["segmento_id"] = trechos["segmento_id"].to_numpy()[pares["i_trecho"]]
    cobertura = pd.DataFrame({"shape_id": linhas["shape_id"].to_numpy(), "cobertura_casamento": pd.Series(casou).groupby(dono).mean().to_numpy()})
    return pares[["shape_id", "segmento_id", "n_pontos"]].reset_index(drop=True), cobertura


def exposicao_por_trecho(pares: pd.DataFrame, viagens: pd.DataFrame) -> pd.DataFrame:
    """Por trecho: linhas (route_id) distintas e viagens programadas no dia de referência que passam por ele."""
    v = viagens.groupby(["shape_id", "route_id"]).size().rename("viagens").reset_index()
    j = pares.merge(v, on="shape_id")
    por = j.groupby("segmento_id").agg(gtfs_n_linhas=("route_id", "nunique"), gtfs_n_viagens_dia_ref=("viagens", "sum"))
    return por.reset_index()


def paradas_do_dia(feed: dict, viagens: pd.DataFrame) -> gpd.GeoDataFrame:
    """Paradas servidas por pelo menos uma viagem do dia, com viagens e linhas programadas (EPSG:31982)."""
    st = feed["stop_times"].merge(viagens[["trip_id", "route_id"]], on="trip_id")
    por = st.groupby("stop_id").agg(gtfs_viagens_dia_ref=("trip_id", "nunique"), gtfs_n_linhas=("route_id", "nunique")).reset_index()
    p = feed["stops"].merge(por, on="stop_id")
    g = gpd.GeoDataFrame(p[["stop_id", "stop_name", "gtfs_viagens_dia_ref", "gtfs_n_linhas"]], crs="EPSG:4326",
                         geometry=gpd.points_from_xy(p["stop_lon"].astype(float), p["stop_lat"].astype(float)))
    return g.to_crs(CRS_METRICO)


def atribuir_paradas(paradas: gpd.GeoDataFrame, trechos: gpd.GeoDataFrame, maximo: float = DIST_PARADA_M) -> pd.DataFrame:
    """Trecho mais próximo (até `maximo` m) de cada parada: stop_id, segmento_id, distancia_m. Sem trecho no raio, segmento_id fica NA."""
    arvore = shapely.STRtree(trechos.geometry.to_numpy())
    (ip, it), d = arvore.query_nearest(paradas.geometry.to_numpy(), max_distance=maximo, all_matches=False, return_distance=True)
    saida = pd.DataFrame({"stop_id": paradas["stop_id"].to_numpy(), "segmento_id": pd.NA, "distancia_m": np.nan})
    saida.loc[ip, "segmento_id"] = trechos["segmento_id"].to_numpy()[it]
    saida.loc[ip, "distancia_m"] = d
    return saida
