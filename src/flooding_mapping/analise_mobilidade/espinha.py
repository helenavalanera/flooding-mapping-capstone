"""Espinha por trecho viário: junta A, B, C, D, E, bairro e uma classe de suscetibilidade territorial.

Análise offline (não alimenta o app). A unidade é o trecho (`segmento_id`, formato `way:u:v`) de `data/interim/segments.parquet`.

- A (geração) e B (concentração): `fase3/trechos_contribuicao_base.parquet`, em metros quadrados equivalentes (hipótese máxima do método 1).
- C (topografia): `fase3/trechos_nivel1_propensao_topografica.parquet`, percentil de propensão topográfica.
- D (drenagem cadastrada): contexto por junção espacial. Fica fora da classe de suscetibilidade.
- E (GeoAI, fração construída): experimental. Média da banda 1 amostrada ao longo do trecho. Fora da classe de suscetibilidade.

As classes usam só A e B (ver `classificar`); C fica como dimensão independente. Os valores originais ficam ao lado das classes.
Nada aqui é previsão, profundidade, volume retido nem probabilidade.
"""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import shape
from shapely.strtree import STRtree

CRS_METRICO = "EPSG:31982"
DIST_DRENAGEM_M = 20.0        # raio em que um dispositivo cadastrado conta como "no entorno" do trecho
PASSO_AMOSTRA_M = 15.0        # metade da célula de 30 m do raster de GeoAI
LIMITE_ELEVADA = 2 / 3        # posto (0–1) a partir do qual A ou B conta como "terço superior"
LIMITE_DECIL_SUPERIOR = 0.9   # posto (0–1) do décimo superior, exigido de A e B ao mesmo tempo
INDICADORES = {"geracao": "local_aeq_m1_max_m2", "concentracao": "contrib_aeq_m1_max_m2", "retencao": "propensao_topografica_percentil"}
COBERTURA_ISOLADA = "sem_dado"


def classificar(tabela: pd.DataFrame) -> pd.DataFrame:
    """Adiciona `pct_*`, `n_altos_ab`, `triagem_territorial` e `sinal_combinado_prioritario`.

    Percentis de A e B: ordem percentil 0–1 (empates pela média) **só entre trechos de Porto Alegre** (`no_municipio`).
    C (`pct_retencao` = percentil da Fase 3 / 100) fica como dimensão independente e **não entra em nenhuma classe**: 77% dos trechos
    têm preenchimento topográfico zero e dividem o mesmo posto, distribuição que ainda precisa de revisão.

    `triagem_territorial` (triagem ampla, relativa à cidade; não é risco nem previsão):
      `elevada`        A e B no terço superior (posto >= 2/3);
      `intermediaria`  só um dos dois no terço superior;
      `baixa`          nenhum dos dois;
      `sem_dado`       A ou B ausente; `fora_do_municipio` para vias de municípios vizinhos.
    `sinal_combinado_prioritario`: verdadeiro quando A e B estão **simultaneamente** no décimo superior (posto >= 0,9) entre os trechos
    de Porto Alegre. É um sinal de coincidência de dois indicadores para priorizar a análise, não uma medida de risco, profundidade
    ou probabilidade de alagamento.
    """
    saida = tabela.copy()
    dentro = saida["no_municipio"] if "no_municipio" in saida else pd.Series(True, index=saida.index)
    for nome in ("geracao", "concentracao"):
        saida[f"pct_{nome}"] = saida.loc[dentro, INDICADORES[nome]].rank(pct=True, method="average")
    saida["pct_retencao"] = (saida[INDICADORES["retencao"]] / 100).where(dentro)
    ab = saida[["pct_geracao", "pct_concentracao"]]
    completo = ab.notna().all(axis=1)
    altos = (ab >= LIMITE_ELEVADA).sum(axis=1)
    saida["n_altos_ab"] = altos.astype("int8")
    classe = np.where(altos == 2, "elevada", np.where(altos == 1, "intermediaria", "baixa"))
    saida["triagem_territorial"] = np.where(~dentro, "fora_do_municipio", np.where(completo, classe, COBERTURA_ISOLADA))
    saida["sinal_combinado_prioritario"] = (ab >= LIMITE_DECIL_SUPERIOR).all(axis=1) & dentro
    return saida


def no_municipio(trechos: gpd.GeoDataFrame, poligono, bairro: pd.Series) -> pd.Series:
    """Verdadeiro se o ponto médio cai no polígono do município ou dentro de algum dos 94 bairros (as duas fontes divergem na borda)."""
    meio = shapely.line_interpolate_point(trechos.geometry.to_numpy(), 0.5, normalized=True)
    return pd.Series(shapely.contains(poligono, meio) | bairro.notna().to_numpy(), index=trechos.index, name="no_municipio")


def bairro_do_trecho(trechos: gpd.GeoDataFrame, territorio: dict) -> pd.Series:
    """Nome do bairro que contém o ponto médio do trecho (mesma regra de `territorio.vincular`); `NA` fora dos 94 bairros."""
    formas = gpd.GeoSeries([shape(b["geom"]) for b in territorio["bairros"]], crs="EPSG:4326").to_crs(CRS_METRICO).to_numpy()
    nomes = np.array([b["nome"] for b in territorio["bairros"]], dtype=object)
    meio = shapely.line_interpolate_point(trechos.geometry.to_numpy(), 0.5, normalized=True)
    pontos, polis = STRtree(formas).query(meio, predicate="within")
    saida = np.full(len(trechos), None, dtype=object)
    saida[pontos] = nomes[polis]        # em sobreposição, vale o último polígono que casou
    return pd.Series(saida, index=trechos.index, name="bairro", dtype="string")


def drenagem_no_entorno(trechos: gpd.GeoDataFrame, pasta: Path) -> pd.DataFrame:
    """Contexto D: contagens de dispositivos e distância à rede pluvial cadastrada (NaN se nenhum a até `DIST_DRENAGEM_M`)."""
    ids = trechos["segmento_id"].to_numpy()
    base = gpd.GeoDataFrame({"segmento_id": ids}, geometry=trechos.geometry.buffer(DIST_DRENAGEM_M).to_numpy(), crs=CRS_METRICO)
    saida = pd.DataFrame({"segmento_id": ids}).set_index("segmento_id")
    for coluna, arquivo in (("n_bocas_de_lobo", "bocas_de_lobo"), ("n_pocos_de_visita", "pocos_de_visita"), ("n_casas_de_bomba", "casas_de_bomba")):
        pontos = gpd.read_parquet(pasta / f"{arquivo}.parquet", columns=["geometry"])
        junta = gpd.sjoin(pontos, base, how="inner", predicate="within")
        saida[coluna] = junta.groupby("segmento_id").size().reindex(saida.index).fillna(0).astype("int32")
    rede = gpd.read_parquet(pasta / "rede_pluvial.parquet", columns=["geometry"])
    junta = gpd.sjoin(base, rede, how="inner", predicate="intersects")
    saida["n_trechos_rede_pluvial"] = junta.groupby("segmento_id").size().reindex(saida.index).fillna(0).astype("int32")
    saida["drenagem_cadastrada_no_entorno"] = (saida[["n_bocas_de_lobo", "n_pocos_de_visita", "n_casas_de_bomba", "n_trechos_rede_pluvial"]].sum(axis=1) > 0)
    return saida.reset_index()


def fracao_construida(trechos: gpd.GeoDataFrame, raster: Path) -> pd.Series:
    """Camada E (experimental): média da banda 1 em pontos a cada `PASSO_AMOSTRA_M` ao longo do trecho; NaN sem pixel válido."""
    import rasterio

    geoms = trechos.geometry.to_numpy()
    comp = shapely.length(geoms)
    n = np.maximum(np.ceil(comp / PASSO_AMOSTRA_M).astype(int) + 1, 2)
    dono = np.repeat(np.arange(len(geoms)), n)
    pos = np.concatenate([np.linspace(0, 1, k) for k in n])
    pontos = shapely.line_interpolate_point(geoms[dono], pos, normalized=True)
    xy = np.column_stack([shapely.get_x(pontos), shapely.get_y(pontos)])
    with rasterio.open(raster) as r:
        banda = r.read(1, masked=True).astype("float64").filled(np.nan)
        linha, coluna = rasterio.transform.rowcol(r.transform, xy[:, 0], xy[:, 1])
        linha, coluna = np.asarray(linha), np.asarray(coluna)
        dentro = (linha >= 0) & (linha < r.height) & (coluna >= 0) & (coluna < r.width)
    valores = np.full(len(xy), np.nan)
    valores[dentro] = banda[linha[dentro], coluna[dentro]]
    media = pd.Series(valores).groupby(dono).mean()          # NaN ignorados; grupo só de NaN fica NaN
    return pd.Series(media.reindex(range(len(geoms))).to_numpy(), index=trechos.index, name="fracao_construida")


def construir(raiz: Path) -> gpd.GeoDataFrame:
    """Monta a espinha completa. Falha se os IDs de A, B e C não casarem exatamente com os trechos."""
    seg = gpd.read_parquet(raiz / "data/interim/segments.parquet").rename(columns={"segment_id": "segmento_id"})
    nomes = pd.read_parquet(raiz / "data/processed/rede_poa.parquet", columns=["segmento_id", "nome"])
    ab = pd.read_parquet(raiz / "data/processed/fase3/trechos_contribuicao_base.parquet", columns=["segmento_id", "n_celulas_com_dados", "local_aeq_m1_max_m2", "contrib_aeq_m1_max_m2", "area_montante_m2", "fracao_montante_coberta_m1"])
    c = pd.read_parquet(raiz / "data/processed/fase3/trechos_nivel1_propensao_topografica.parquet", columns=["segmento_id", "propensao_topografica_percentil", "altura_de_preenchimento_max_m"])
    for nome, tabela in (("nomes", nomes), ("A/B", ab), ("C", c)):
        if tabela["segmento_id"].duplicated().any() or set(tabela["segmento_id"]) != set(seg["segmento_id"]):
            raise ValueError(f"IDs de {nome} não casam 1:1 com segments.parquet")
    t = seg.merge(nomes, on="segmento_id", validate="1:1").merge(ab, on="segmento_id", validate="1:1").merge(c, on="segmento_id", validate="1:1")
    t = gpd.GeoDataFrame(t, geometry="geometry", crs=seg.crs)
    t["bairro"] = bairro_do_trecho(t, json.loads((raiz / "data/processed/territorio_poa.json").read_text()))
    municipio = gpd.read_parquet(raiz / "data/processed/municipality.parquet").to_crs(CRS_METRICO).geometry.union_all()
    t["no_municipio"] = no_municipio(t, municipio, t["bairro"])
    t = t.merge(drenagem_no_entorno(t, raiz / "data/processed/drenagem"), on="segmento_id", validate="1:1")
    t["fracao_construida"] = fracao_construida(t, raiz / "data/processed/geoai/fracao_construida_30m_geoai-fase5-f082089c4c59.tif")
    return gpd.GeoDataFrame(classificar(t), geometry="geometry", crs=seg.crs)
