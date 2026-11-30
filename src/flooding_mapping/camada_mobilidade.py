"""Camada opcional de mobilidade para o mapa: trechos prioritários, linhas e paradas de ônibus e rede caminhável, com a consulta por trecho.

Lê ``outputs/tables/analise_mobilidade/`` (que não é alterado; ver ``docs/analise_mobilidade.md``) e escreve em ``data/processed/mobilidade_web/``
o mesmo formato da drenagem (``camada_drenagem``), reaproveitando seus escritores:

* ``tiles/<camada>/{z}/{x}/{y}.pbf``: geometria (MVT) e, por feição, ``n`` e poucas classes inteiras.
* ``detalhe/<camada>/NNNN.json``: os atributos consultáveis ao clicar (lista fixa, abaixo), na ordem de ``n``.
* ``meta.json``: contagens, regras, avisos, vigência do feed GTFS e SHA-256 das entradas (sem caminho de máquina).

O que a camada **não** diz: risco, previsão de alagamento, profundidade, probabilidade, operação atual do transporte nem demanda de tráfego.
Não leva os valores físicos de A e B (m²) nem texto de notícias: só classes, postos relativos e contagens. A rede caminhável vai **recortada** aos
trechos de triagem elevada (o volume de toda a rede não cabe no orçamento da camada); o recorte é declarado no ``meta.json``.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from . import camada_drenagem as dren
from . import camada_fase3 as base

VERSAO = 1
CRS = "EPSG:31982"
# camada -> (zoom mínimo, zoom máximo)
CAMADAS = {"prioritarios": (13, 15), "linhas": (11, 15), "paradas": (14, 15), "caminhavel": (14, 15)}
SAIDAS = ("matriz_trechos.parquet", "coletivo_linhas.parquet", "coletivo_paradas.parquet", "matriz_bairros.parquet", "manifesto.json")
AVISOS = ["Cruzamento de camadas e de rede: não é risco, previsão de alagamento, profundidade nem probabilidade.",
          "Transporte coletivo: serviço programado de um feed GTFS com vigência encerrada; não é a operação atual nem comprova atraso ou interrupção.",
          "Itinerários casados aos trechos por proximidade: a exposição do coletivo é um limite inferior.",
          "Calçadas e travessias do OpenStreetMap são incompletas: ausência de registro não significa ausência de calçada.",
          "Alternativas viárias: desvio local calculado na malha dirigível, sem dados de demanda ou de tráfego."]
ATRIBUICAO = ["Itinerários e paradas: Empresa Pública de Transporte e Circulação (EPTC), GTFS aberto do portal de dados abertos de Porto Alegre (Creative Commons Atribuição, segundo o portal).",
              "Ruas, calçadas e travessias: © colaboradores do OpenStreetMap (ODbL).",
              "Classes por trecho derivadas das camadas de escoamento e de drenagem (Prefeitura de Porto Alegre), com a atribuição de docs/base_legal_dados.md."]
# Colunas consultáveis por camada (lista fixa: nada além disto chega ao navegador).
DETALHE_PRIORITARIOS = ["segmento_id", "nome", "bairro", "highway", "triagem_territorial", "sinal_combinado_prioritario", "pct_geracao", "pct_concentracao", "pct_retencao",
                        "gtfs_n_linhas", "gtfs_n_viagens_dia_ref", "gtfs_n_paradas", "caminhavel", "ped_calcada_mapeada", "ped_calcada_declarada_ausente",
                        "ped_calcada_sem_registro", "ped_travessia_mapeada", "dirigivel", "carro_uso_rotas_amostra", "carro_razao_desvio_local", "carro_desvio_extra_m",
                        "carro_nos_isolados", "evento_referencia_n"]
DETALHE_CAMINHAVEL = ["segmento_id", "nome", "bairro", "highway", "triagem_territorial", "sinal_combinado_prioritario", "ped_via_pedonal", "ped_calcada_mapeada",
                      "ped_calcada_declarada_ausente", "ped_calcada_sem_registro", "ped_travessia_mapeada"]
DETALHE_LINHAS = ["shape_id", "route_id", "route_short_name", "route_long_name", "viagens_do_itinerario", "viagens_programadas_dia_ref", "km_em_poa", "km_em_triagem_elevada",
                  "km_em_sinal_combinado", "parcela_km_em_sinal_combinado"]
DETALHE_PARADAS = ["stop_id", "stop_name", "gtfs_viagens_dia_ref", "gtfs_n_linhas", "acesso_trecho_da_parada_em_sinal", "acesso_km_rede", "acesso_km_sinal_combinado",
                   "acesso_parcela_sinal_combinado", "acesso_parcela_triagem_elevada"]
COLUNAS_BAIRRO = ["bairro", "n_trechos", "km_total", "n_trechos_sinal_combinado", "km_sinal_combinado", "km_triagem_elevada", "km_sinal_com_linha", "n_linhas_em_trechos_sinal",
                  "n_paradas", "n_paradas_em_trecho_sinal", "n_paradas_com_sinal_a_150m", "km_caminhavel_sinal", "km_dirigivel_sinal", "parcela_calcada_mapeada_nas_vias_de_trafego"]


class CamadaInvalida(ValueError):
    pass


def _numero(v):
    return None if v is None or (isinstance(v, float) and not np.isfinite(v)) else v


def _com_infinito(d: pd.DataFrame) -> pd.DataFrame:
    """Desvio infinito (sem alternativa local) vira texto explícito no detalhe: JSON não tem infinito e ausência não pode virar zero."""
    d = d.copy()
    for c in ("carro_razao_desvio_local", "carro_desvio_extra_m"):
        if c in d:
            d[c] = d[c].astype(object).where(~np.isinf(d[c].astype(float)), "sem_alternativa_em_3_km")
    return d


def _selecionar(d: gpd.GeoDataFrame, colunas: list[str]) -> gpd.GeoDataFrame:
    falta = [c for c in colunas if c not in d.columns]
    if falta:
        raise CamadaInvalida(f"colunas ausentes: {falta}")
    return gpd.GeoDataFrame(_com_infinito(d[colunas + ["geometry"]]), geometry="geometry", crs=d.crs)


def preparar_camadas(entradas: dict) -> dict[str, tuple[gpd.GeoDataFrame, pd.DataFrame]]:
    """Camada -> (tabela consultável com geometria em EPSG:31982, classes inteiras dos tiles). Ordem estável: ``n`` é a posição."""
    t, itin, par = entradas["trechos"], entradas["itinerarios"], entradas["paradas"]
    exigidas = {"trechos": (t, set(DETALHE_PRIORITARIOS + DETALHE_CAMINHAVEL + ["no_municipio"])), "itinerarios": (itin, set(DETALHE_LINHAS)), "paradas": (par, set(DETALHE_PARADAS))}
    for nome, (tabela, colunas) in exigidas.items():
        if colunas - set(tabela.columns):
            raise CamadaInvalida(f"colunas ausentes em {nome}: {sorted(colunas - set(tabela.columns))}")
    pri = t[t["sinal_combinado_prioritario"] & t["no_municipio"]].sort_values("segmento_id").reset_index(drop=True)
    cam = t[(t["triagem_territorial"] == "elevada") & t["caminhavel"] & t["no_municipio"]].sort_values("segmento_id").reset_index(drop=True)
    itin = itin.sort_values("shape_id").reset_index(drop=True)
    par = par.sort_values("stop_id").reset_index(drop=True)
    pri_c = pd.DataFrame({"lin": (pri["gtfs_n_linhas"] > 0).astype(int), "sa": np.isinf(pri["carro_razao_desvio_local"].astype(float)).astype(int)})
    cam_c = pd.DataFrame({"cal": np.select([cam["ped_calcada_mapeada"], cam["ped_calcada_declarada_ausente"]], [1, 2], 0), "ped": cam["ped_via_pedonal"].astype(int)})
    itin_c = pd.DataFrame({"sc": (itin["km_em_sinal_combinado"].fillna(0) > 0).astype(int)})
    par_c = pd.DataFrame({"s150": (par["acesso_km_sinal_combinado"].fillna(0) > 0).astype(int), "sp": par["acesso_trecho_da_parada_em_sinal"].fillna(False).astype(bool).astype(int)})
    return {"prioritarios": (_selecionar(pri, DETALHE_PRIORITARIOS), pri_c), "linhas": (_selecionar(itin, DETALHE_LINHAS), itin_c),
            "paradas": (_selecionar(par, DETALHE_PARADAS), par_c), "caminhavel": (_selecionar(cam, DETALHE_CAMINHAVEL), cam_c)}


def sintese_por_bairro(bairros: pd.DataFrame, n_sinal_total: int, n_sinal_com_bairro: int) -> dict:
    """Tabela por bairro do `matriz_bairros`, com a soma conferida contra o total de trechos prioritários (a diferença é declarada)."""
    linhas = bairros[COLUNAS_BAIRRO].copy()
    soma = int(linhas["n_trechos_sinal_combinado"].sum())
    if soma != n_sinal_com_bairro:
        raise CamadaInvalida(f"síntese por bairro inconsistente: soma {soma} ≠ {n_sinal_com_bairro} trechos prioritários com bairro")
    return {"colunas": COLUNAS_BAIRRO, "linhas": [[_numero(v) if not isinstance(v, (np.generic,)) else _numero(v.item()) for v in r] for r in linhas.itertuples(index=False, name=None)],
            "trechos_prioritarios_total": n_sinal_total, "trechos_prioritarios_com_bairro": n_sinal_com_bairro, "trechos_prioritarios_sem_bairro": n_sinal_total - n_sinal_com_bairro}


def preparar(entradas: dict, saida: Path, trabalho: Path) -> dict:
    """Escreve ``saida`` (tiles, detalhe e meta.json) a partir das tabelas carregadas por ``carregar_entradas``."""
    camadas = preparar_camadas(entradas)
    shutil.rmtree(saida, ignore_errors=True)
    trabalho.mkdir(parents=True, exist_ok=True)
    meta = {"versao": VERSAO, "natureza": "cruzamento de camadas e de rede: nada aqui é risco, previsão, profundidade ou probabilidade", "avisos": AVISOS, "atribuicao": ATRIBUICAO,
            "tamanho_do_fragmento": dren.TAMANHO_DO_FRAGMENTO, "gtfs": entradas["gtfs"], "regras": entradas["regras"], "entradas_sha256": entradas["sha256"], "camadas": {},
            "recorte_rede_caminhavel": "só trechos caminháveis de Porto Alegre em triagem elevada (a rede inteira não cabe no orçamento da camada)",
            "sintese_por_bairro": sintese_por_bairro(entradas["bairros"], entradas["n_sinal_total"], entradas["n_sinal_com_bairro"])}
    for nome, (tabela, cl) in camadas.items():
        zmin, zmax = CAMADAS[nome]
        geo = trabalho / f"{nome}.geojson"
        dren.escrever_geojson(tabela, cl, geo)
        base.gerar_tiles(geo, saida / "tiles" / nome, nome, zmin, zmax)
        vazios = base.preencher_tiles_vazios(saida / "tiles" / nome, tuple(float(v) for v in tabela.geometry.to_crs("EPSG:4326").total_bounds), zmin, zmax)
        (saida / "detalhe" / nome).mkdir(parents=True)
        for k, frag in enumerate(dren.fragmentos(tabela)):
            (saida / "detalhe" / nome / f"{k:04d}.json").write_text(json.dumps(frag, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
        meta["camadas"][nome] = {"registros": int(len(tabela)), "zoom": [zmin, zmax], "colunas": [c for c in tabela.columns if c != "geometry"], "classes": list(cl.columns), "tiles_vazios": vazios,
                                 "geometria": "ponto" if nome == "paradas" else "linha"}
    (saida / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1, allow_nan=False))
    return meta


def carregar_entradas(raiz: Path) -> dict:
    """Lê `outputs/tables/analise_mobilidade/` (e os itinerários do GTFS indicado no manifesto). Falha se as contagens do manifesto não baterem."""
    from .analise_mobilidade import coletivo

    pasta = raiz / "outputs/tables/analise_mobilidade"
    manifesto = json.loads((pasta / "manifesto.json").read_text())
    trechos = gpd.read_parquet(pasta / "matriz_trechos.parquet")
    resumo = manifesto["resumo"]
    if int(trechos["sinal_combinado_prioritario"].sum()) != resumo["trechos_sinal_combinado"] or len(trechos) != resumo["trechos_total"]:
        raise CamadaInvalida("matriz_trechos.parquet não corresponde ao manifesto (trechos ou sinal combinado)")
    linhas = pd.read_parquet(pasta / "coletivo_linhas.parquet")
    p = pd.read_parquet(pasta / "coletivo_paradas.parquet")
    paradas = gpd.GeoDataFrame(p.drop(columns=["x", "y"]), geometry=gpd.points_from_xy(p["x"], p["y"]), crs=CRS)
    feed = coletivo.ler_feed(raiz / manifesto["fontes"]["gtfs"]["arquivo"])
    viagens = coletivo.viagens_do_dia(feed, manifesto["gtfs"]["data_referencia"])
    por_shape = viagens.groupby("shape_id").agg(route_id=("route_id", "first"), viagens_do_itinerario=("trip_id", "size")).reset_index()
    geo = coletivo.linhas_dos_itinerarios(feed["shapes"], set(por_shape["shape_id"])).merge(por_shape, on="shape_id")
    itin = geo.merge(linhas, on="route_id", how="left")
    g = manifesto["gtfs"]
    gtfs = {k: g[k] for k in ("feed_publisher_name", "feed_version", "feed_start_date", "feed_end_date", "calendario_inicio", "calendario_fim", "data_referencia", "data_da_execucao",
                              "feed_vigente_na_execucao", "dias_desde_o_fim_do_feed", "aviso", "cobertura_casamento_mediana", "sensibilidade_tolerancia", "parametros")}
    dentro = trechos[trechos["no_municipio"]]
    sha = {k: v["sha256"] for k, v in manifesto["fontes"].items()}
    sha.update({a: coletivo.sha256(pasta / a) for a in SAIDAS})
    return {"trechos": trechos, "itinerarios": itin, "paradas": paradas, "bairros": pd.read_parquet(pasta / "matriz_bairros.parquet"), "gtfs": gtfs, "regras": manifesto["regras"], "sha256": sha,
            "n_sinal_total": int(dentro["sinal_combinado_prioritario"].sum()), "n_sinal_com_bairro": int((dentro["sinal_combinado_prioritario"] & dentro["bairro"].notna()).sum())}
