"""Camada opcional de mobilidade: gerador (formato, colunas, avisos, sem m² nem caminho de máquina), contrato do build (opt-in) e inércia do script no navegador."""
import json
import shutil
import subprocess
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import LineString, Point

from flooding_mapping import camada_mobilidade as cm
from flooding_mapping.app import build

STATIC = Path(__file__).parent.parent / "src/flooding_mapping/app/static"
X0, Y0 = 485000.0, 6675000.0
PROIBIDAS = {"local_aeq_m1_max_m2", "contrib_aeq_m1_max_m2", "area_montante_m2", "fracao_construida", "altura_de_preenchimento_max_m"}
ogr = shutil.which("ogr2ogr")


def _trechos(n=6):
    linhas = [LineString([(X0 + 40 * i, Y0), (X0 + 40 * i + 30, Y0 + 5)]) for i in range(n)]
    d = pd.DataFrame({"segmento_id": [f"{i}:1:2" for i in range(n)], "nome": [f"Rua {i}" for i in range(n)], "bairro": ["Centro"] * n, "highway": ["residential"] * n,
                      "triagem_territorial": ["elevada", "elevada", "baixa", "elevada", "intermediaria", "elevada"][:n],
                      "sinal_combinado_prioritario": [True, True, False, False, False, False][:n], "no_municipio": [True] * n, "caminhavel": [True] * n, "dirigivel": [True] * n,
                      "pct_geracao": [0.95] * n, "pct_concentracao": [0.97] * n, "pct_retencao": [0.4] * n, "gtfs_n_linhas": [2, 0, 0, 0, 0, 0][:n], "gtfs_n_viagens_dia_ref": [30, 0, 0, 0, 0, 0][:n],
                      "gtfs_n_paradas": [1] + [0] * (n - 1), "ped_via_pedonal": [False] * n, "ped_calcada_mapeada": [True, False] * (n // 2), "ped_calcada_declarada_ausente": [False] * n,
                      "ped_calcada_sem_registro": [False, True] * (n // 2), "ped_travessia_mapeada": [False] * n, "carro_uso_rotas_amostra": [0.1] * n,
                      "carro_razao_desvio_local": [3.5, np.inf] + [np.nan] * (n - 2), "carro_desvio_extra_m": [120.0, np.inf] + [np.nan] * (n - 2), "carro_nos_isolados": [0, 14] + [np.nan] * (n - 2),
                      "evento_referencia_n": [0] * n,
                      # colunas que NÃO podem chegar ao navegador:
                      "local_aeq_m1_max_m2": [900.0] * n, "contrib_aeq_m1_max_m2": [5000.0] * n, "area_montante_m2": [1e6] * n, "fracao_construida": [0.7] * n})
    return gpd.GeoDataFrame(d, geometry=linhas, crs="EPSG:31982")


def _entradas(n_sinal_bairro=2):
    t = _trechos()
    itin = gpd.GeoDataFrame({"shape_id": ["s1", "s2"], "route_id": ["r1", "r1"], "viagens_do_itinerario": [10, 20], "route_short_name": ["T1", "T1"], "route_long_name": ["Linha um", "Linha um"],
                             "viagens_programadas_dia_ref": [30, 30], "km_em_poa": [5.0, 5.0], "km_em_triagem_elevada": [2.0, 2.0], "km_em_sinal_combinado": [1.0, 0.0],
                             "parcela_km_em_sinal_combinado": [0.2, 0.0]}, geometry=[LineString([(X0, Y0 + 10), (X0 + 200, Y0 + 10)]), LineString([(X0, Y0 + 20), (X0 + 200, Y0 + 20)])], crs="EPSG:31982")
    par = gpd.GeoDataFrame({"stop_id": ["p1", "p2"], "stop_name": ["Parada 1", "Parada 2"], "gtfs_viagens_dia_ref": [30, 5], "gtfs_n_linhas": [2, 1], "acesso_trecho_da_parada_em_sinal": [True, False],
                            "acesso_km_rede": [0.4, 0.5], "acesso_km_sinal_combinado": [0.1, 0.0], "acesso_parcela_sinal_combinado": [0.25, 0.0], "acesso_parcela_triagem_elevada": [0.5, 0.2]},
                           geometry=[Point(X0 + 10, Y0 + 3), Point(X0 + 100, Y0 + 3)], crs="EPSG:31982")
    bairros = pd.DataFrame({c: [1.0] for c in cm.COLUNAS_BAIRRO}).assign(bairro=["Centro"], n_trechos_sinal_combinado=[n_sinal_bairro])
    return {"trechos": t, "itinerarios": itin, "paradas": par, "bairros": bairros, "gtfs": {"feed_version": "3.5@20250918", "feed_end_date": "20251218", "feed_vigente_na_execucao": False,
            "dias_desde_o_fim_do_feed": 346, "aviso": "serviço programado"}, "regras": {"sinal_combinado_prioritario": "A e B no décimo superior"}, "sha256": {"gtfs": "ab" * 32},
            "n_sinal_total": 2, "n_sinal_com_bairro": 2}


@pytest.fixture(scope="module")
def pasta(tmp_path_factory):
    if ogr is None:
        pytest.skip("ogr2ogr (GDAL) não instalado")
    d = tmp_path_factory.mktemp("mob")
    cm.preparar(_entradas(), d / "mobilidade_web", d / "trabalho")
    return d / "mobilidade_web"


def test_the_layer_has_tiles_details_and_a_meta_with_counts_notices_and_feed_validity(pasta):
    meta = json.loads((pasta / "meta.json").read_text())
    assert {k: v["registros"] for k, v in meta["camadas"].items()} == {"prioritarios": 2, "linhas": 2, "paradas": 2, "caminhavel": 4}     # rede caminhável só em triagem elevada
    assert meta["gtfs"]["feed_vigente_na_execucao"] is False and meta["gtfs"]["dias_desde_o_fim_do_feed"] == 346
    texto = " ".join(meta["avisos"])
    assert "não é risco" in texto and "não é a operação atual" in texto and "incompletas" in texto and "limite inferior" in texto
    assert meta["sintese_por_bairro"]["trechos_prioritarios_sem_bairro"] == 0 and "caminhos" not in meta
    for camada in cm.CAMADAS:
        assert list((pasta / "tiles" / camada).rglob("*.pbf")) and (pasta / "detalhe" / camada / "0000.json").exists()


def test_no_physical_values_absolute_paths_or_nan_reach_the_browser(pasta):
    todo = "".join(p.read_text() for p in pasta.rglob("*.json"))
    assert not any(c in todo for c in PROIBIDAS) and "/Users/" not in todo and "NaN" not in todo and "Infinity" not in todo
    frag = json.loads((pasta / "detalhe/prioritarios/0000.json").read_text())
    assert set(frag["colunas"]) == set(cm.DETALHE_PRIORITARIOS)
    linha = dict(zip(frag["colunas"], frag["linhas"][1]))
    assert linha["carro_razao_desvio_local"] == "sem_alternativa_em_3_km" and linha["carro_desvio_extra_m"] == "sem_alternativa_em_3_km"   # ausência explícita, não zero nem infinito


def test_priority_layer_keeps_only_marked_segments_in_a_stable_order(pasta):
    frag = json.loads((pasta / "detalhe/prioritarios/0000.json").read_text())
    ids = [r[frag["colunas"].index("segmento_id")] for r in frag["linhas"]]
    assert ids == sorted(ids) == ["0:1:2", "1:1:2"] and frag["primeiro_n"] == 0


def test_a_neighbourhood_summary_that_does_not_add_up_is_refused(tmp_path):
    with pytest.raises(cm.CamadaInvalida, match="inconsistente"):
        cm.preparar({**_entradas(n_sinal_bairro=5)}, tmp_path / "w", tmp_path / "t")


def test_a_missing_column_is_refused(tmp_path):
    e = _entradas()
    e["trechos"] = e["trechos"].drop(columns=["gtfs_n_linhas"])
    with pytest.raises(cm.CamadaInvalida, match="colunas ausentes"):
        cm.preparar(e, tmp_path / "w", tmp_path / "t")


# ---------------------------------------------------------------- build opt-in


def test_the_default_build_publishes_nothing_of_mobility_and_keeps_its_return(tmp_path):
    out = tmp_path / "site"
    assert build.build_site(out) == {"territorio": "poa", "cabecalhos": True}
    assert not (out / "mobilidade").exists() and not (out / "mobilidade.js").exists()
    assert "mobilidade" not in (out / "painel.html").read_text() and "FM_DADOS.mobilidade" not in (out / "config-dados.js").read_text()


def test_the_opt_in_build_adds_the_folder_the_script_and_the_declaration_only(tmp_path, pasta):
    padrao, com = tmp_path / "padrao", tmp_path / "com"
    build.build_site(padrao)
    r = build.build_site(com, mobilidade=pasta)
    assert r == {"territorio": "poa", "mobilidade": True, "cabecalhos": True}
    assert (com / "mobilidade/meta.json").exists() and (com / "mobilidade.js").exists()
    assert '<script src="mobilidade.js"></script>' in (com / "painel.html").read_text() and 'FM_DADOS.mobilidade = "mobilidade/"' in (com / "config-dados.js").read_text()
    assert [t for t in com.rglob("*") if t.suffix in (".parquet", ".geojson")] == []
    novos = {str(p.relative_to(com)) for p in com.rglob("*") if p.is_file()} - {str(p.relative_to(padrao)) for p in padrao.rglob("*") if p.is_file()}
    assert {n for n in novos if not n.startswith("mobilidade/")} == {"mobilidade.js"}                       # fora da pasta própria, só o script
    assert sorted(p.name for p in (com / "data").iterdir()) == sorted(p.name for p in (padrao / "data").iterdir())    # os 7 arquivos de data/ não mudam
    assert (com / "_headers").read_text() == (padrao / "_headers").read_text()


def test_the_four_tabs_are_untouched_by_the_mobility_script_tag(tmp_path, pasta):
    padrao, com = tmp_path / "p", tmp_path / "c"
    build.build_site(padrao)
    build.build_site(com, mobilidade=pasta)
    a, b = (padrao / "painel.html").read_text(), (com / "painel.html").read_text()
    assert b.replace('<script src="mobilidade.js"></script>\n  ', "") == a


# ---------------------------------------------------------------- navegador (Node)

node = shutil.which("node")


def _roda(js):
    r = subprocess.run([node, "-e", js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


@pytest.mark.skipif(node is None, reason="node not installed")
def test_the_script_is_inert_without_the_declaration_and_starts_with_every_filter_off():
    pre = f"""global.window = {{ Logic: require({json.dumps(str(STATIC / "logic.js"))}) }}; global.document = {{ getElementById: () => null, createElement: () => ({{ setAttribute() {{}} }}) }};
    global.location = {{ href: 'http://x/' }}; const original = () => Promise.resolve('ok'); window.Mapa = {{ iniciar: original, pronto: false }};"""
    sem = _roda(pre + f"require({json.dumps(str(STATIC / 'mobilidade.js'))}); console.log(JSON.stringify({{ intacto: window.Mapa.iniciar === original, ligadas: window.Mobilidade.ligadas }}))")
    assert sem == {"intacto": True, "ligadas": {}}                                                          # sem FM_DADOS.mobilidade o fluxo do mapa não é tocado
    com = _roda(pre + f"window.FM_DADOS = {{ mobilidade: 'mobilidade/' }}; require({json.dumps(str(STATIC / 'mobilidade.js'))}); console.log(JSON.stringify({{ intacto: window.Mapa.iniciar === original, ligadas: window.Mobilidade.ligadas }}))")
    assert com == {"intacto": False, "ligadas": {}}                                                         # declarada: encadeia no início do mapa, com todos os filtros desligados
