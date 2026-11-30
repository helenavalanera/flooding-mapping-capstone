import zipfile
from datetime import date

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString, Point

from flooding_mapping.analise_mobilidade import carros, coletivo, pedestres

CRS = "EPSG:31982"


def _trechos(linhas):
    return gpd.GeoDataFrame({"segmento_id": [f"s{i}" for i in range(len(linhas))]}, geometry=linhas, crs=CRS)


# ---------- coletivo ----------

def _cal():
    return pd.DataFrame({"service_id": ["util", "sab"], "monday": ["1", "0"], "tuesday": ["1", "0"], "wednesday": ["1", "0"], "thursday": ["1", "0"],
                         "friday": ["1", "0"], "saturday": ["0", "1"], "sunday": ["0", "0"], "start_date": ["20251001"] * 2, "end_date": ["20251130"] * 2})


def test_servicos_ativos_semana_vigencia_e_excecoes():
    cd = pd.DataFrame({"service_id": ["util", "sab"], "date": ["20251106", "20251106"], "exception_type": ["2", "1"]})
    assert coletivo.servicos_ativos(_cal(), cd, "20251030") == {"util"}          # quinta-feira
    assert coletivo.servicos_ativos(_cal(), cd, "20251101") == {"sab"}           # sábado
    assert coletivo.servicos_ativos(_cal(), cd, "20251106") == {"sab"}           # exceção remove `util` e adiciona `sab`
    assert coletivo.servicos_ativos(_cal(), cd, "20251230") == set()             # fora da vigência


def test_metadados_marcam_feed_vencido(tmp_path):
    arquivo = tmp_path / "gtfs.zip"
    with zipfile.ZipFile(arquivo, "w") as z:
        z.writestr("x.txt", "x")
    feed = {"feed_info": pd.DataFrame([{"feed_publisher_name": "EPTC", "feed_version": "v1", "feed_start_date": "20250918", "feed_end_date": "20251218"}]), "calendar": _cal()}
    vencido = coletivo.metadados_feed(feed, arquivo, "20251030", hoje=date(2026, 11, 29))
    assert vencido["feed_vigente_na_execucao"] is False and vencido["dias_desde_o_fim_do_feed"] == 346 and "operação atual" in vencido["aviso"]
    assert len(vencido["sha256"]) == 64
    assert coletivo.metadados_feed(feed, arquivo, "20251030", hoje=date(2025, 11, 1))["feed_vigente_na_execucao"] is True


def test_casamento_respeita_tolerancia_e_ignora_vias_distantes():
    trechos = _trechos([LineString([(0, 0), (200, 0)]), LineString([(0, 100), (200, 100)])])
    sobre = gpd.GeoDataFrame({"shape_id": ["a"]}, geometry=[LineString([(0, 0), (200, 0)])], crs=CRS)
    desloc = gpd.GeoDataFrame({"shape_id": ["b"]}, geometry=[LineString([(0, 20), (200, 20)])], crs=CRS)    # 20 m acima da via 0
    pares, cob = coletivo.casar_itinerarios(sobre, trechos, tolerancia=15)
    assert list(pares["segmento_id"]) == ["s0"] and cob["cobertura_casamento"].iloc[0] == 1.0
    pares, cob = coletivo.casar_itinerarios(desloc, trechos, tolerancia=15)
    assert pares.empty and cob["cobertura_casamento"].iloc[0] == 0.0       # 15 m não alcança: cobertura baixa fica visível
    pares, _ = coletivo.casar_itinerarios(desloc, trechos, tolerancia=30)
    assert list(pares["segmento_id"]) == ["s0"]                              # 30 m casa com a via de 20 m, não com a de 80 m


def test_exposicao_conta_linhas_distintas_e_viagens():
    pares = pd.DataFrame({"shape_id": ["a", "b", "c"], "segmento_id": ["s0", "s0", "s1"], "n_pontos": [5, 5, 5]})
    viagens = pd.DataFrame({"shape_id": ["a", "a", "b", "c"], "route_id": ["r1", "r1", "r2", "r1"]})
    e = coletivo.exposicao_por_trecho(pares, viagens).set_index("segmento_id")
    assert e.loc["s0", "gtfs_n_linhas"] == 2 and e.loc["s0", "gtfs_n_viagens_dia_ref"] == 3
    assert e.loc["s1", "gtfs_n_linhas"] == 1 and e.loc["s1", "gtfs_n_viagens_dia_ref"] == 1


def test_parada_so_e_atribuida_dentro_do_raio():
    trechos = _trechos([LineString([(0, 0), (100, 0)])])
    paradas = gpd.GeoDataFrame({"stop_id": ["perto", "longe"]}, geometry=[Point(50, 10), Point(50, 200)], crs=CRS)
    a = coletivo.atribuir_paradas(paradas, trechos, maximo=50).set_index("stop_id")
    assert a.loc["perto", "segmento_id"] == "s0" and a.loc["perto", "distancia_m"] == pytest.approx(10)
    assert pd.isna(a.loc["longe", "segmento_id"])


# ---------- pedestres ----------

def test_marcacao_de_calcadas_distingue_ausente_declarado_e_sem_registro():
    trechos = pd.DataFrame({"segmento_id": ["a", "b", "c", "d", "e"], "way_id": [1, 2, 3, 4, 5],
                            "highway": ["residential", "residential", "residential", "footway", "footway"]})
    atrib = pd.DataFrame({"way_id": [1, 2, 3, 4, 5], "footway": [None, None, None, "sidewalk", "crossing"], "crossing": [None] * 4 + ["marked"],
                          "sw": ["both", "no", None, None, None], "sw_left": [None] * 5, "sw_right": [None] * 5, "sw_both": [None] * 5})
    m = pedestres.marcar_trechos(trechos, atrib).set_index("segmento_id")
    assert m.loc["a", "ped_calcada_mapeada"] and not m.loc["a", "ped_calcada_sem_registro"]
    assert m.loc["b", "ped_calcada_declarada_ausente"] and not m.loc["b", "ped_calcada_mapeada"]
    assert m.loc["c", "ped_calcada_sem_registro"] and not m.loc["c", "ped_calcada_declarada_ausente"]
    assert m.loc["d", "ped_via_pedonal"] and m.loc["d", "ped_calcada_mapeada"] and not m.loc["d", "ped_calcada_sem_registro"]
    assert m.loc["e", "ped_travessia_mapeada"]


def test_cobertura_osm_calcula_so_na_rede_caminhavel_de_porto_alegre():
    t = pd.DataFrame({"segmento_id": ["a", "b", "c"], "comprimento_m": [1000.0, 1000.0, 1000.0], "no_municipio": [True, True, False], "caminhavel": [True, True, True]})
    marcas = pd.DataFrame({"segmento_id": ["a", "b", "c"], "ped_via_pedonal": [False, False, False], "ped_calcada_mapeada": [True, False, True],
                           "ped_calcada_declarada_ausente": [False, False, False], "ped_calcada_sem_registro": [False, True, False], "ped_travessia_mapeada": [False, False, True]})
    c = pedestres.cobertura_osm(t, marcas)
    assert c["km_rede_caminhavel"] == 2.0 and c["pct_trafego_com_calcada_mapeada"] == 50.0 and c["n_trechos_travessia_mapeada"] == 0
    assert "ausência de registro" in c["aviso"]


def test_acesso_das_paradas_mede_a_rede_dentro_do_raio():
    # linha reta de trechos de 100 m: t0-t1-t2-t3; o sinal combinado está no t3 (a 300 m da parada em t0)
    trechos = pd.DataFrame({"segmento_id": ["t0", "t1", "t2", "t3"], "u": [0, 1, 2, 3], "v": [1, 2, 3, 4], "comprimento_m": [100.0] * 4, "oneway": ["no"] * 4, "walk": [True] * 4,
                            "triagem_territorial": ["baixa", "baixa", "elevada", "elevada"], "sinal_combinado_prioritario": [False, False, False, True]})
    g = pedestres.grafo_caminhavel(trechos)
    paradas = pd.DataFrame({"stop_id": ["p"], "segmento_id": ["t0"]})
    perto = pedestres.acesso_das_paradas(g, paradas, trechos, raio=150).iloc[0]
    assert perto["acesso_km_sinal_combinado"] == 0 and not perto["acesso_trecho_da_parada_em_sinal"]
    longe = pedestres.acesso_das_paradas(g, paradas, trechos, raio=350).iloc[0]
    assert longe["acesso_km_sinal_combinado"] == pytest.approx(0.1) and longe["acesso_parcela_sinal_combinado"] == pytest.approx(0.1 / 0.4)


# ---------- carros ----------

def _grade():
    """Quadrado 0-1-2-3 de 100 m com atalho 0-2 de 150 m; sentido duplo."""
    return pd.DataFrame({"segmento_id": ["a", "b", "c", "d", "e"], "u": [0, 1, 2, 3, 0], "v": [1, 2, 3, 0, 2], "comprimento_m": [100.0, 100.0, 100.0, 100.0, 150.0],
                         "sentido": ["no"] * 5, "dirigivel": [True] * 5})


def test_rota_mais_curta_e_cenario_com_alternativa():
    g = carros.grafo_dirigivel(_grade())
    comp, ids = carros.rota(g, 0, 2)
    assert comp == 150.0 and ids == ["e"]
    base = carros.rotas_base(g, [(0, 2), (1, 3)])
    assert carros.uso_por_trecho(base).set_index("segmento_id").loc["e", "carro_uso_rotas_amostra"] == 0.5
    r = carros.cenario_indisponivel(g, base, {"e"}, "teste")
    assert r["rotas_que_usavam_algum_trecho"] == 1 and r["afetadas_sem_rota_alternativa"] == 0 and r["razao_desvio_mediana"] == pytest.approx(200 / 150, abs=1e-3)
    assert "hipotético" in r["aviso"]


def test_cenario_sem_alternativa_conta_rota_perdida():
    tabela = pd.DataFrame({"segmento_id": ["a", "b"], "u": [0, 1], "v": [1, 2], "comprimento_m": [100.0, 100.0], "sentido": ["no", "no"], "dirigivel": [True, True]})
    g = carros.grafo_dirigivel(tabela)
    base = carros.rotas_base(g, [(0, 2)])
    r = carros.cenario_indisponivel(g, base, {"b"}, "corte")
    assert r["afetadas_sem_rota_alternativa"] == 1 and r["afetadas_com_desvio"] == 0 and r["razao_desvio_mediana"] is None


def test_sorteio_e_reprodutivel_e_respeita_sentido_unico():
    nos = list(range(50))
    assert carros.sortear_pares(nos, 20, semente=1) == carros.sortear_pares(nos, 20, semente=1)
    assert all(o != d for o, d in carros.sortear_pares(nos, 100, semente=2))
    unico = pd.DataFrame({"segmento_id": ["a"], "u": [0], "v": [1], "comprimento_m": [100.0], "sentido": ["yes"], "dirigivel": [True]})
    g = carros.grafo_dirigivel(unico)
    assert carros.rota(g, 0, 1) is not None and carros.rota(g, 1, 0) is None
