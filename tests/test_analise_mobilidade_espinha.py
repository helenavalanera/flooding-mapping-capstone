import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, box, mapping

from flooding_mapping.analise_mobilidade import espinha


def _tabela(a, b, c):
    """C vem em percentil 0–100 (como na Fase 3); os testes passam o posto 0–1 e convertem."""
    return pd.DataFrame({"local_aeq_m1_max_m2": a, "contrib_aeq_m1_max_m2": b, "propensao_topografica_percentil": np.asarray(c, dtype=float) * 100})


def test_triagem_usa_so_a_e_b():
    v = [1, 2, 3, 4, 5, 6]
    r = espinha.classificar(_tabela(v, v, [0.0] * 6))      # C zerado em todos: não pode mudar a classe
    assert r.triagem_territorial.iloc[-1] == "elevada" and r.triagem_territorial.iloc[0] == "baixa"
    r2 = espinha.classificar(_tabela(v, v, [1.0] * 6))     # C máximo em todos: idem
    assert list(r.triagem_territorial) == list(r2.triagem_territorial)
    assert r.n_altos_ab.iloc[-1] == 2 and r.n_altos_ab.iloc[0] == 0


def test_so_um_dos_dois_no_terco_superior_e_intermediaria():
    r = espinha.classificar(_tabela([1, 2, 3, 4, 5, 6], [6, 5, 4, 3, 2, 1], [0.5] * 6))
    assert r.triagem_territorial.iloc[0] == "intermediaria" and r.triagem_territorial.iloc[5] == "intermediaria"
    r = espinha.classificar(_tabela([1, 1, 6, 6], [1, 6, 1, 6], [0.5] * 4))
    assert list(r.triagem_territorial) == ["baixa", "intermediaria", "intermediaria", "elevada"]


def test_a_ou_b_ausente_e_sem_dado():
    r = espinha.classificar(_tabela([1, 2, 3], [np.nan] * 3, [0.5] * 3))
    assert (r.triagem_territorial == "sem_dado").all() and not r.sinal_combinado_prioritario.any()


def test_sinal_combinado_exige_a_e_b_no_decil_superior_ao_mesmo_tempo():
    n = 100
    a = list(range(1, n + 1))
    b_igual = a
    b_oposto = a[::-1]
    r = espinha.classificar(_tabela(a, b_igual, [0.5] * n))
    assert r.sinal_combinado_prioritario.sum() == 11        # postos 0,90 … 1,00 (11 trechos) nos dois indicadores
    assert r.sinal_combinado_prioritario.iloc[-1] and not r.sinal_combinado_prioritario.iloc[0]
    r = espinha.classificar(_tabela(a, b_oposto, [0.5] * n))
    assert not r.sinal_combinado_prioritario.any()          # A alto onde B é baixo: nunca coincidem


def test_sinal_combinado_independe_de_c_e_preserva_originais():
    n = 100
    a = list(range(1, n + 1))
    r0 = espinha.classificar(_tabela(a, a, [0.0] * n))
    r1 = espinha.classificar(_tabela(a, a, [1.0] * n))
    assert (r0.sinal_combinado_prioritario == r1.sinal_combinado_prioritario).all()
    assert list(r0.local_aeq_m1_max_m2) == a and list(r0.contrib_aeq_m1_max_m2) == a


def test_bairro_pelo_ponto_medio():
    # bairro de ~0,001 grau em torno de (-51.2, -30.0); trecho dentro e trecho fora
    poligono = box(-51.201, -30.001, -51.199, -29.999)
    territorio = {"bairros": [{"nome": "Teste", "geom": mapping(poligono)}]}
    dentro = gpd.GeoSeries([poligono.centroid], crs="EPSG:4326").to_crs(espinha.CRS_METRICO).iloc[0]
    trechos = gpd.GeoDataFrame({"x": [0, 1]}, geometry=[LineString([(dentro.x - 5, dentro.y), (dentro.x + 5, dentro.y)]),
                                                         LineString([(dentro.x + 5000, dentro.y), (dentro.x + 5010, dentro.y)])], crs=espinha.CRS_METRICO)
    b = espinha.bairro_do_trecho(trechos, territorio)
    assert b.iloc[0] == "Teste" and pd.isna(b.iloc[1])


def test_vias_fora_do_municipio_nao_entram_nos_percentis():
    t = _tabela([1, 2, 3, 4, 5, 6, 1000], [1, 2, 3, 4, 5, 6, 1000], [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 1.0])
    t["no_municipio"] = [True] * 6 + [False]
    r = espinha.classificar(t)
    assert r.triagem_territorial.iloc[-1] == "fora_do_municipio" and pd.isna(r.pct_geracao.iloc[-1])
    assert not r.sinal_combinado_prioritario.iloc[-1]
    assert r.triagem_territorial.iloc[5] == "elevada"      # sem o de fora, o trecho 6 continua sendo o maior de Porto Alegre
    assert r.pct_geracao.iloc[5] == 1.0
