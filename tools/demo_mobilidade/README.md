# Demonstração local da mobilidade (capturas reais)

Scripts usados para gerar `docs/figuras/mobilidade_01..03*.png`. Não fazem parte do produto nem dos testes.

```bash
PYTHONPATH=src .venv/bin/python -m flooding_mapping.app.build --out /tmp/site_demo --sem-publicacao --mobilidade data/processed/mobilidade_web
python3 tools/demo_mobilidade/servidor_demo.py /tmp/site_demo data/raw/basemap/rs.pmtiles &      # http://127.0.0.1:8780 (responde a Range, como o .pmtiles exige)
node tools/demo_mobilidade/capturar.mjs docs/figuras                                              # Chrome headless por CDP (Node 22+ com WebSocket nativo)
```

O script abre o painel no mapa, confere que os 4 filtros começam desmarcados, liga todos, aproxima do ponto escolhido e clica num trecho prioritário. Caminho do Chrome, porta e coordenada estão fixos no código (macOS). Em Chrome headless o mapa-base de ruas não apareceu nas capturas; as camadas de mobilidade e o painel são reais.
