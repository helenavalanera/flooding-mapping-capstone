"""Prepara a camada opcional de mobilidade (trechos prioritários, linhas, paradas, rede caminhável) para o mapa.

    PYTHONPATH=src .venv/bin/python tools/preparar_camada_mobilidade.py [saida]

Lê outputs/tables/analise_mobilidade/ (gerado por `python -m flooding_mapping.analise_mobilidade.executar`; não é alterado) e escreve em
data/processed/mobilidade_web/ (fora do Git). Camada opcional: o site só a publica com `app.build --mobilidade`.
"""
import json
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from flooding_mapping import camada_mobilidade as c  # noqa: E402


def main() -> None:
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "data/processed/mobilidade_web"
    t0 = time.time()
    entradas = c.carregar_entradas(RAIZ)
    with tempfile.TemporaryDirectory() as tmp:
        meta = c.preparar(entradas, saida, Path(tmp))
    mb = lambda p: round(sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 1e6, 2)  # noqa: E731
    print(json.dumps({"saida": str(saida), "segundos": round(time.time() - t0, 1), "tiles_mb": mb(saida / "tiles"), "detalhe_mb": mb(saida / "detalhe"),
                      "camadas": {k: {"registros": v["registros"], "tiles_vazios": v["tiles_vazios"]} for k, v in meta["camadas"].items()}}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
