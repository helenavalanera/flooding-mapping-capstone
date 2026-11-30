"""Executa a análise offline completa e grava tudo em `outputs/tables/analise_mobilidade/`.

    .venv/bin/python -m flooding_mapping.analise_mobilidade.executar [--sem-triagem-local]

Não treina modelos, não altera as camadas A–E e não toca no app. Cada saída tem fonte, data e regra no manifesto.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from . import carros, coletivo, espinha, pedestres

SAIDA = "outputs/tables/analise_mobilidade"
DIST_EVENTO_M = 50.0
FONTES = {"segmentos": "data/interim/segments.parquet", "rede": "data/processed/rede_poa.parquet", "A_B": "data/processed/fase3/trechos_contribuicao_base.parquet",
          "C": "data/processed/fase3/trechos_nivel1_propensao_topografica.parquet", "E": "data/processed/geoai/fracao_construida_30m_geoai-fase5-f082089c4c59.tif",
          "bairros": "data/processed/territorio_poa.json", "osm_poa": "data/interim/poa.osm.pbf", "gtfs": "data/raw/gtfs_eptc.zip", "eventos": "data/events/events.csv"}


def _git(raiz: Path) -> str:
    try:
        return subprocess.run(["git", "-C", str(raiz), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "indisponivel"


def _tempo(rotulo: str, t0: float) -> float:
    print(f"[{time.time() - t0:7.1f}s] {rotulo}", flush=True)
    return time.time()


def eventos_por_trecho(raiz: Path, trechos: gpd.GeoDataFrame) -> tuple[pd.DataFrame, dict]:
    """Eventos documentados de `events.csv` com coordenada, contados a até `DIST_EVENTO_M` do trecho. Referência, não validação."""
    e = pd.read_csv(raiz / FONTES["eventos"])
    com = e.dropna(subset=["latitude", "longitude"])
    pts = gpd.GeoDataFrame(com[["event_id"]], geometry=gpd.points_from_xy(com.longitude, com.latitude), crs="EPSG:4326").to_crs(espinha.CRS_METRICO)
    base = gpd.GeoDataFrame({"segmento_id": trechos["segmento_id"].to_numpy()}, geometry=trechos.geometry.buffer(DIST_EVENTO_M).to_numpy(), crs=espinha.CRS_METRICO)
    j = gpd.sjoin(pts, base, how="inner", predicate="within")
    n = j.groupby("segmento_id")["event_id"].nunique().rename("evento_referencia_n").reset_index()
    meta = {"eventos_no_arquivo": len(e), "eventos_com_coordenada": len(com), "eventos_sem_coordenada": len(e) - len(com), "raio_m": DIST_EVENTO_M,
            "periodo": [str(e.event_date.min()), str(e.event_date.max())],
            "aviso": "Bloqueios noticiados (EPTC e imprensa), geocodificados por interseção/aproximação OSM. Referência espacial; não é rótulo nem validação."}
    return n, meta


def agregar_bairros(m: pd.DataFrame, linhas_por_trecho: pd.DataFrame, paradas: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por bairro. Todas as medidas são contagens/quilômetros do que existe e do que foi cruzado; sem índice único."""
    d = m[m["no_municipio"] & m["bairro"].notna()].copy()
    d["km"] = d["comprimento_m"] / 1000
    el, sc = d["triagem_territorial"] == "elevada", d["sinal_combinado_prioritario"]
    d["km_total"], d["km_triagem_elevada"], d["km_sinal_combinado"] = d["km"], d["km"] * el, d["km"] * sc
    d["km_com_linha"] = d["km"] * (d["gtfs_n_linhas"] > 0)
    d["km_sinal_com_linha"] = d["km"] * (sc & (d["gtfs_n_linhas"] > 0))
    d["km_elevada_com_linha"] = d["km"] * (el & (d["gtfs_n_linhas"] > 0))
    d["km_caminhavel_sinal"] = d["km"] * (sc & d["caminhavel"])
    d["km_dirigivel_sinal"] = d["km"] * (sc & d["dirigivel"])
    d["km_calcada_mapeada"] = d["km"] * (d["caminhavel"] & ~d["ped_via_pedonal"] & d["ped_calcada_mapeada"])
    d["km_vias_de_trafego_caminhaveis"] = d["km"] * (d["caminhavel"] & ~d["ped_via_pedonal"])
    d["n_eventos_referencia_em_trechos"] = d["evento_referencia_n"].fillna(0)
    soma = d.groupby("bairro")[["km_total", "km_triagem_elevada", "km_sinal_combinado", "km_com_linha", "km_elevada_com_linha", "km_sinal_com_linha", "km_caminhavel_sinal",
                                "km_dirigivel_sinal", "km_calcada_mapeada", "km_vias_de_trafego_caminhaveis", "n_eventos_referencia_em_trechos"]].sum()
    soma["n_trechos"] = d.groupby("bairro").size()
    soma["n_trechos_sinal_combinado"] = sc.groupby(d["bairro"]).sum()
    soma["parcela_km_sinal_combinado"] = soma["km_sinal_combinado"] / soma["km_total"]
    soma["parcela_km_triagem_elevada"] = soma["km_triagem_elevada"] / soma["km_total"]
    soma["parcela_calcada_mapeada_nas_vias_de_trafego"] = soma["km_calcada_mapeada"] / soma["km_vias_de_trafego_caminhaveis"].replace(0, np.nan)
    lin = linhas_por_trecho.merge(d[["segmento_id", "bairro", "triagem_territorial", "sinal_combinado_prioritario"]], on="segmento_id")
    soma["n_linhas_em_trechos_sinal"] = lin[lin["sinal_combinado_prioritario"]].groupby("bairro")["route_id"].nunique()
    soma["n_linhas_em_trechos_triagem_elevada"] = lin[lin["triagem_territorial"] == "elevada"].groupby("bairro")["route_id"].nunique()
    p = paradas.merge(d[["segmento_id", "bairro"]], on="segmento_id")
    soma["n_paradas"] = p.groupby("bairro").size()
    soma["n_paradas_em_trecho_sinal"] = p[p["acesso_trecho_da_parada_em_sinal"].fillna(False).astype(bool)].groupby("bairro").size()
    soma["n_paradas_com_sinal_a_150m"] = p[p["acesso_km_sinal_combinado"].fillna(0) > 0].groupby("bairro").size()
    soma = soma.fillna({c: 0 for c in soma.columns if c.startswith("n_")})
    return soma.reset_index().sort_values("km_sinal_combinado", ascending=False)


def principal(raiz: Path, triagem_local: bool = True) -> dict:
    t0 = time.time()
    saida = raiz / SAIDA
    saida.mkdir(parents=True, exist_ok=True)

    # 1) espinha: A–E, bairro, triagem territorial e sinal combinado
    esp = espinha.construir(raiz)
    rede = pd.read_parquet(raiz / FONTES["rede"], columns=["segmento_id", "u", "v", "comprimento_m", "oneway", "drive", "walk"]).rename(columns={"drive": "dirigivel", "walk": "caminhavel", "oneway": "sentido"})
    esp = esp.merge(rede.drop(columns=["u", "v"]), on="segmento_id", validate="1:1", suffixes=("", "_rede"))
    esp = gpd.GeoDataFrame(esp, geometry="geometry", crs=espinha.CRS_METRICO)
    rede_graf = esp[["segmento_id", "u", "v", "comprimento_m", "sentido", "dirigivel", "caminhavel"]].rename(columns={"sentido": "oneway", "dirigivel": "drive", "caminhavel": "walk"})
    t0 = _tempo("espinha pronta", t0)

    # 2) transporte coletivo (GTFS programado, feed vencido)
    zip_gtfs = raiz / FONTES["gtfs"]
    feed = coletivo.ler_feed(zip_gtfs)
    meta_gtfs = coletivo.metadados_feed(feed, zip_gtfs, coletivo.DATA_REFERENCIA)
    viagens = coletivo.viagens_do_dia(feed, coletivo.DATA_REFERENCIA)
    linhas_geo = coletivo.linhas_dos_itinerarios(feed["shapes"], set(viagens["shape_id"]))
    pares, cobertura = coletivo.casar_itinerarios(linhas_geo, esp[esp["dirigivel"]].reset_index(drop=True))
    expo = coletivo.exposicao_por_trecho(pares, viagens)
    dirig = esp[esp["dirigivel"]].reset_index(drop=True)
    sensibilidade = {}
    for tol in (15.0, 30.0, 50.0):
        p_t, c_t = (pares, cobertura) if tol == coletivo.TOLERANCIA_M else coletivo.casar_itinerarios(linhas_geo, dirig, tolerancia=tol)
        com_linha = set(p_t.merge(viagens[["shape_id"]].drop_duplicates(), on="shape_id")["segmento_id"])
        sinal_ids = set(esp.loc[esp["sinal_combinado_prioritario"], "segmento_id"])
        sensibilidade[f"{int(tol)}m"] = {"cobertura_mediana_dos_pontos": round(float(c_t["cobertura_casamento"].median()), 3), "trechos_com_linha": len(com_linha),
                                         "trechos_sinal_combinado_com_linha": len(com_linha & sinal_ids)}
    paradas = coletivo.paradas_do_dia(feed, viagens)
    atrib = coletivo.atribuir_paradas(paradas, esp[esp["caminhavel"]].reset_index(drop=True))
    paradas = paradas.merge(atrib, on="stop_id")
    meta_gtfs.update({"viagens_no_dia_de_referencia": int(len(viagens)), "itinerarios_usados": int(len(linhas_geo)), "linhas_no_dia": int(viagens["route_id"].nunique()),
                      "paradas_servidas_no_dia": int(len(paradas)), "paradas_sem_trecho_a_50m": int(paradas["segmento_id"].isna().sum()),
                      "cobertura_casamento_mediana": round(float(cobertura["cobertura_casamento"].median()), 4),
                      "itinerarios_com_cobertura_abaixo_de_90pct": int((cobertura["cobertura_casamento"] < 0.9).sum()), "sensibilidade_tolerancia": sensibilidade,
                      "parametros": {"passo_m": coletivo.PASSO_M, "tolerancia_m": coletivo.TOLERANCIA_M, "min_pontos": coletivo.MIN_PONTOS, "dist_parada_m": coletivo.DIST_PARADA_M}})
    # linhas × trechos (para linhas e bairros)
    v = viagens.groupby(["shape_id", "route_id"]).size().rename("viagens").reset_index()
    lt = pares.merge(v, on="shape_id").groupby(["route_id", "segmento_id"], as_index=False)["viagens"].sum()
    t0 = _tempo("coletivo pronto", t0)
    n_par = paradas[paradas["segmento_id"].notna()].groupby("segmento_id").size().rename("gtfs_n_paradas").reset_index()

    # 3) pedestres
    marcas = pedestres.marcar_trechos(esp[["segmento_id", "way_id", "highway"]], pedestres.atributos_osm(raiz / FONTES["osm_poa"]))
    cob_ped = pedestres.cobertura_osm(esp[["segmento_id", "comprimento_m", "no_municipio", "caminhavel"]], marcas)
    grafo_w = pedestres.grafo_caminhavel(rede_graf)
    acesso = pedestres.acesso_das_paradas(grafo_w, paradas[["stop_id", "segmento_id"]], esp[["segmento_id", "u", "v", "comprimento_m", "triagem_territorial", "sinal_combinado_prioritario"]])
    paradas = paradas.merge(acesso, on="stop_id", how="left")
    t0 = _tempo("pedestres pronto", t0)

    # 4) carros
    grafo_d = carros.grafo_dirigivel(rede_graf)
    nos_poa = set(esp.loc[esp["no_municipio"], "u"]) | set(esp.loc[esp["no_municipio"], "v"])
    nos = carros.nos_amostraveis(grafo_d, nos_poa)
    pares_od = carros.sortear_pares(nos, carros.N_PARES)
    base = carros.rotas_base(grafo_d, pares_od)
    uso = carros.uso_por_trecho(base)
    ids_sinal = set(esp.loc[esp["sinal_combinado_prioritario"] & esp["dirigivel"], "segmento_id"])
    ids_elev = set(esp.loc[(esp["triagem_territorial"] == "elevada") & esp["dirigivel"], "segmento_id"])
    cenarios = [carros.cenario_indisponivel(grafo_d, base, ids_sinal, "sinal_combinado_prioritario"), carros.cenario_indisponivel(grafo_d, base, ids_elev, "triagem_territorial_elevada")]
    t0 = _tempo("carros: rotas e cenários prontos", t0)
    if triagem_local:
        desvio = carros.desvio_por_trecho(grafo_d, esp, sorted(ids_sinal))
        t0 = _tempo("carros: triagem local por trecho pronta", t0)
    else:
        desvio = pd.DataFrame(columns=["segmento_id", "carro_razao_desvio_local", "carro_desvio_extra_m", "carro_nos_isolados", "carro_perda_eficiencia_local"])

    # 5) integração por trecho e por bairro
    ev, meta_ev = eventos_por_trecho(raiz, esp)
    m = esp.merge(expo, on="segmento_id", how="left").merge(n_par, on="segmento_id", how="left").merge(marcas, on="segmento_id", validate="1:1")
    m = m.merge(uso, on="segmento_id", how="left").merge(desvio, on="segmento_id", how="left").merge(ev, on="segmento_id", how="left")
    for c in ("gtfs_n_linhas", "gtfs_n_viagens_dia_ref", "gtfs_n_paradas"):
        m[c] = m[c].fillna(0).astype("int32")
    m["carro_uso_rotas_amostra"] = m["carro_uso_rotas_amostra"].fillna(0.0).where(m["dirigivel"])
    m["evento_referencia_n"] = m["evento_referencia_n"].fillna(0).astype("int16")
    m = gpd.GeoDataFrame(m, geometry="geometry", crs=espinha.CRS_METRICO)
    bairros = agregar_bairros(m, lt, paradas)

    nomes = feed["routes"][["route_id", "route_short_name", "route_long_name"]]
    ref = m[["segmento_id", "comprimento_m", "triagem_territorial", "sinal_combinado_prioritario", "no_municipio"]]
    lin = lt.merge(ref, on="segmento_id")
    lin_poa = lin[lin["no_municipio"]]
    linhas = lin_poa.groupby("route_id").apply(lambda g: pd.Series({
        "viagens_programadas_dia_ref": int(viagens[viagens.route_id == g.name].shape[0]), "n_trechos_em_poa": len(g), "km_em_poa": g.comprimento_m.sum() / 1000,
        "km_em_triagem_elevada": g.loc[g.triagem_territorial == "elevada", "comprimento_m"].sum() / 1000,
        "km_em_sinal_combinado": g.loc[g.sinal_combinado_prioritario, "comprimento_m"].sum() / 1000}), include_groups=False).reset_index()
    linhas["parcela_km_em_sinal_combinado"] = linhas["km_em_sinal_combinado"] / linhas["km_em_poa"]
    linhas = linhas.merge(nomes, on="route_id", how="left").sort_values("km_em_sinal_combinado", ascending=False)

    m.to_parquet(saida / "matriz_trechos.parquet")
    bairros.to_parquet(saida / "matriz_bairros.parquet"); bairros.to_csv(saida / "matriz_bairros.csv", index=False)
    linhas.to_parquet(saida / "coletivo_linhas.parquet"); linhas.to_csv(saida / "coletivo_linhas.csv", index=False)
    paradas.drop(columns="geometry").assign(x=paradas.geometry.x, y=paradas.geometry.y).to_parquet(saida / "coletivo_paradas.parquet")
    pd.DataFrame(cenarios).to_csv(saida / "carros_cenarios.csv", index=False)
    cobertura.to_csv(saida / "coletivo_cobertura_casamento.csv", index=False)

    d = m[m["no_municipio"]]
    resumo = {"trechos_total": int(len(m)), "trechos_porto_alegre": int(len(d)), "km_porto_alegre": round(float(d.comprimento_m.sum()) / 1000, 1),
              "triagem_territorial": d["triagem_territorial"].value_counts().to_dict(), "trechos_sinal_combinado": int(d["sinal_combinado_prioritario"].sum()),
              "km_sinal_combinado": round(float(d.loc[d["sinal_combinado_prioritario"], "comprimento_m"].sum()) / 1000, 1),
              "sinal_com_linha_gtfs": int((d["sinal_combinado_prioritario"] & (d["gtfs_n_linhas"] > 0)).sum()),
              "sinal_dirigivel": len(ids_sinal), "sinal_caminhavel": int((d["sinal_combinado_prioritario"] & d["caminhavel"]).sum()),
              "paradas_com_sinal_a_150m": int((paradas["acesso_km_sinal_combinado"].fillna(0) > 0).sum()),
              "paradas_com_acesso_calculado": int(paradas["acesso_km_rede"].notna().sum()), "triagem_local_carros_trechos": int(len(desvio))}
    manifesto = {"gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit_do_codigo": _git(raiz),
                 "fontes": {k: {"arquivo": v, "sha256": coletivo.sha256(raiz / v), "mtime": datetime.fromtimestamp((raiz / v).stat().st_mtime).isoformat(timespec="seconds")} for k, v in FONTES.items()},
                 "regras": {"triagem_territorial": "A e B no terço superior (posto>=2/3) entre trechos de Porto Alegre: elevada=ambos, intermediaria=um, baixa=nenhum; C fora",
                            "sinal_combinado_prioritario": "A e B simultaneamente no décimo superior (posto>=0,9) entre trechos de Porto Alegre; C fora",
                            "A": "local_aeq_m1_max_m2", "B": "contrib_aeq_m1_max_m2", "C": "propensao_topografica_percentil (dimensão independente)",
                            "malha_dirigivel_caminhavel": "flags drive/walk de rede_poa.parquet (regras de rede_poa.construir)"},
                 "gtfs": meta_gtfs, "cobertura_osm_pedestres": cob_ped, "carros": {"n_pares_sorteados": carros.N_PARES, "pares_com_rota": int(len(base)), "semente": carros.SEMENTE,
                 "nos_amostraveis": len(nos), "cenarios": cenarios}, "eventos": meta_ev, "resumo": resumo,
                 "avisos": ["Nenhuma classe é risco, previsão, profundidade ou probabilidade de alagamento.", "GTFS: serviço programado de feed vencido; não é operação atual.",
                            "Calçadas/travessias do OSM são incompletas.", "Pares de carros sorteados sem dados de demanda.", "Sem mapa de áreas atingidas de 2024 nos dados."]}
    (saida / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2, default=str))
    _tempo("saídas gravadas", t0)
    return manifesto


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sem-triagem-local", action="store_true", help="pula a triagem local de desvio por trecho (a etapa mais lenta)")
    ap.add_argument("--raiz", default=".", type=Path)
    a = ap.parse_args()
    r = principal(a.raiz.resolve(), triagem_local=not a.sem_triagem_local)
    print(json.dumps(r["resumo"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
