"""Publicação da camada de mobilidade: prefixo e manifesto próprios (sem tocar a versão principal), configuração de produção validada e declaração na página."""
import gzip
import hashlib
import json
import sys
from pathlib import Path

import pytest

from flooding_mapping.app import build

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tools"))
import preparar_para_r2 as p  # noqa: E402

URL = "https://pub-0123456789abcdef0123456789abcdef.r2.dev"
META = {"versao": 1, "natureza": "cruzamento de camadas e de rede", "gtfs": {"feed_version": "3.5@20250918", "feed_end_date": "20251218", "feed_vigente_na_execucao": False},
        "camadas": {"prioritarios": {"registros": 2}, "paradas": {"registros": 3}}}


def camada(pasta: Path, extra: bytes = b"") -> Path:
    (pasta / "tiles/prioritarios/13/1").mkdir(parents=True, exist_ok=True)
    (pasta / "tiles/prioritarios/13/1/2.pbf").write_bytes(b"tile" * 500 + extra)
    (pasta / "detalhe/prioritarios").mkdir(parents=True, exist_ok=True)
    (pasta / "detalhe/prioritarios/0000.json").write_text(json.dumps({"colunas": ["a"], "primeiro_n": 0, "linhas": [[1]]}))
    (pasta / "meta.json").write_text(json.dumps(META))
    return pasta


def preparado(tmp_path, extra=b""):
    origem = camada(tmp_path / f"web{len(extra)}", extra)
    manifestos = tmp_path / "manifestos"
    manifestos.mkdir(exist_ok=True)
    r = p.preparar_mobilidade(origem, tmp_path / "saida", manifestos)
    return r, manifestos / f"manifesto_{r['versao_dos_dados']}.json"


def test_the_layer_gets_its_own_prefix_with_immutable_gzip_objects_and_a_revalidated_meta(tmp_path):
    r, man = preparado(tmp_path)
    assert r["versao_dos_dados"].startswith("mobilidade-") and len(r["versao_dos_dados"]) == len("mobilidade-") + 12
    raiz = tmp_path / "saida" / r["versao_dos_dados"]
    cab = json.loads((raiz / "cabecalhos.json").read_text())["objetos"]
    assert set(cab) == {"mobilidade/meta.json", "mobilidade/tiles/prioritarios/13/1/2.pbf", "mobilidade/detalhe/prioritarios/0000.json"}
    assert "immutable" in cab["mobilidade/tiles/prioritarios/13/1/2.pbf"]["cache_control"] and cab["mobilidade/tiles/prioritarios/13/1/2.pbf"]["content_encoding"] == "gzip"
    assert "must-revalidate" in cab["mobilidade/meta.json"]["cache_control"] and "immutable" not in cab["mobilidade/meta.json"]["cache_control"]
    assert gzip.decompress((raiz / "mobilidade/tiles/prioritarios/13/1/2.pbf").read_bytes()) == b"tile" * 500            # o original confere com o hash declarado
    assert hashlib.sha256(b"tile" * 500).hexdigest() == cab["mobilidade/tiles/prioritarios/13/1/2.pbf"]["sha256_do_original"]
    assert [d.name for d in (tmp_path / "saida").iterdir()] == [r["versao_dos_dados"]]                                   # nada na versão principal


def test_the_prefix_comes_from_the_content_and_changes_with_it(tmp_path):
    a, _ = preparado(tmp_path)
    b, _ = preparado(tmp_path)
    c, _ = preparado(tmp_path, extra=b"x")
    assert a["versao_dos_dados"] == b["versao_dos_dados"] != c["versao_dos_dados"]


def test_the_manifest_records_the_meta_hash_the_expired_feed_and_the_licence_decision(tmp_path):
    r, man = preparado(tmp_path)
    m = json.loads(man.read_text())
    assert m["camada"] == "mobilidade" and m["versao_dos_dados"] == r["versao_dos_dados"] and m["mobilidade"]["camadas"] == {"prioritarios": 2, "paradas": 3}
    assert m["mobilidade"]["meta_sha256"] == hashlib.sha256((tmp_path / "web0" / "meta.json").read_bytes()).hexdigest()
    assert m["mobilidade"]["gtfs"]["feed_vigente_na_execucao"] is False
    assert "licença do GTFS não foi relida" in m["observacao"] and "não faz parte da versão principal" in m["observacao"]


# ---------------------------------------------------------------- configuração de produção


def configurar(tmp_path, **mob):
    r, man = preparado(tmp_path)
    c = json.loads((RAIZ / "config/publicacao.json").read_text(encoding="utf-8"))
    c.update({"r2_url": URL, "mobilidade_publicada": True, "mobilidade": {"prefixo": r["versao_dos_dados"], "manifesto": str(man), **mob}})
    arq = tmp_path / "publicacao.json"
    arq.write_text(json.dumps(c), encoding="utf-8")
    return arq, r


def test_the_committed_configuration_publishes_mobility_with_its_own_prefix_and_manifest():
    c = json.loads((RAIZ / "config/publicacao.json").read_text(encoding="utf-8"))
    assert c["mobilidade_publicada"] is True and c["mobilidade"] == {"prefixo": "mobilidade-9219c7c26844", "manifesto": "docs/manifestos/manifesto_mobilidade-9219c7c26844.json"}
    assert c["versao"] == "d-b7f6f03555d9" and c["camadas_publicadas"] == ["fase3", "drenagem"]                          # a versão principal não mudou
    pub = build.carregar_publicacao(RAIZ / "config/publicacao.json")
    assert pub["mobilidade_cfg"]["url"] == f"{c['r2_url']}/mobilidade-9219c7c26844/mobilidade/" and len(pub["mobilidade_cfg"]["meta_sha256"]) == 64


def test_a_valid_mobility_configuration_gives_the_prefixed_url_and_the_meta_hash(tmp_path):
    arq, r = configurar(tmp_path)
    pub = build.carregar_publicacao(arq)
    meta_sha = hashlib.sha256((tmp_path / "web0" / "meta.json").read_bytes()).hexdigest()
    assert pub["mobilidade_cfg"] == {"url": f"{URL}/{r['versao_dos_dados']}/mobilidade/", "meta_sha256": meta_sha}
    assert pub["versao"] == "d-b7f6f03555d9" and pub["hashes"]["fase3"]                                                  # a versão principal e seus hashes não mudam


def test_a_malformed_prefix_or_a_manifest_that_does_not_match_stops_the_build(tmp_path):
    arq, r = configurar(tmp_path)
    c = json.loads(arq.read_text())
    for ruim in ({"prefixo": "d-b7f6f03555d9"}, {"prefixo": "mobilidade-000000000000"}):
        (tmp_path / "r.json").write_text(json.dumps({**c, "mobilidade": {**c["mobilidade"], **ruim}}))
        with pytest.raises(SystemExit):
            build.carregar_publicacao(tmp_path / "r.json")


def test_a_production_build_points_the_page_to_the_r2_without_copying_the_folder(tmp_path):
    arq, r = configurar(tmp_path)
    pub = build.carregar_publicacao(arq)
    out = tmp_path / "site"
    res = build.build_site(out, publicacao=pub)
    cfg = (out / "config-dados.js").read_text()
    assert res["mobilidade"] is True and not (out / "mobilidade").exists() and (out / "mobilidade.js").exists()
    assert f'window.FM_DADOS.mobilidade = "{URL}/{r["versao_dos_dados"]}/mobilidade/";' in cfg and f'meta_sha256.mobilidade = "{pub["mobilidade_cfg"]["meta_sha256"]}";' in cfg
    assert '<script src="mobilidade.js"></script>' in (out / "painel.html").read_text()
    assert f'fase3: "{URL}/d-b7f6f03555d9/fase3/"' in cfg                                                               # as outras camadas seguem na versão principal
    assert URL in (out / "_headers").read_text()                                                                         # a política de conteúdo já libera a origem do R2


def test_without_the_mobility_configuration_the_production_build_is_unchanged(tmp_path):
    c = json.loads((RAIZ / "config/publicacao.json").read_text(encoding="utf-8"))
    c["r2_url"] = URL
    c.pop("mobilidade_publicada", None)                                                                                   # a configuração versionada já a liga: aqui se testa a ausência
    c.pop("mobilidade", None)
    (tmp_path / "p.json").write_text(json.dumps(c))
    out = tmp_path / "site"
    res = build.build_site(out, publicacao=build.carregar_publicacao(tmp_path / "p.json"))
    assert "mobilidade" not in res and not (out / "mobilidade.js").exists() and "mobilidade" not in (out / "config-dados.js").read_text() and "mobilidade.js" not in (out / "painel.html").read_text()
