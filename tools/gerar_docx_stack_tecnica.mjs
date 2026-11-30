/* Gera docs/Flooding_Mapping_Stack_Tecnica.docx: a stack técnica do Flooding Mapping (linguagens, bibliotecas, mapa, dados, publicação e qualidade).
   Requer o pacote npm `docx` (não é dependência do projeto):  DOCX_MODULOS=/caminho/node_modules node tools/gerar_docx_stack_tecnica.mjs [saida.docx]
   As versões são as verificadas em 2026-11-29 no ambiente do projeto (.venv, Node, GDAL), em pyproject.toml, requirements-*.txt e no código da interface. */
import { createRequire } from "node:module";
import { writeFileSync } from "node:fs";

const require = createRequire(process.env.DOCX_MODULOS ? process.env.DOCX_MODULOS + "/x.js" : import.meta.url);
const { Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle, AlignmentType, LevelFormat, Footer, PageNumber } = require("docx");
const SAIDA = process.argv[2] || "docs/Flooding_Mapping_Stack_Tecnica.docx";
const T = 9026;
const FONTE = "Arial";

const p = (texto, opts = {}) => new Paragraph({ spacing: { after: 120 }, ...opts, children: [new TextRun({ text: texto, font: FONTE, size: 22, ...(opts.run || {}) })] });
const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const item = (t) => new Paragraph({ numbering: { reference: "pontos", level: 0 }, spacing: { after: 60 }, children: [new TextRun({ text: t, font: FONTE, size: 22 })] });
const codigo = (t) => new Paragraph({ spacing: { after: 40 }, shading: { type: ShadingType.CLEAR, fill: "F2F4F5" }, children: [new TextRun({ text: t, font: "Courier New", size: 18 })] });
const borda = { style: BorderStyle.SINGLE, size: 4, color: "B8C2C8" };
const bordas = { top: borda, bottom: borda, left: borda, right: borda };

function tabela(cab, linhas, larguras) {
  const soma = larguras.reduce((a, b) => a + b, 0);
  const celula = (txt, w, ehCab) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders: bordas, margins: { top: 60, bottom: 60, left: 100, right: 100 },
    shading: ehCab ? { type: ShadingType.CLEAR, fill: "DCE6EC" } : undefined,
    children: [new Paragraph({ children: [new TextRun({ text: String(txt), font: FONTE, size: 18, bold: ehCab })] })],
  });
  return new Table({
    width: { size: soma, type: WidthType.DXA }, columnWidths: larguras,
    rows: [new TableRow({ tableHeader: true, children: cab.map((c, i) => celula(c, larguras[i], true)) }), ...linhas.map((l) => new TableRow({ children: l.map((c, i) => celula(c, larguras[i], false)) }))],
  });
}
const esp = () => new Paragraph({ spacing: { after: 160 }, children: [] });

const corpo = [];
corpo.push(new Paragraph({ heading: HeadingLevel.TITLE, children: [new TextRun("Flooding Mapping: stack técnica")] }));
corpo.push(p("Estudo do escoamento superficial e da exposição da mobilidade por trecho viário em Porto Alegre (RS). Autoria: Helena de Oliveira Valanera. Versões verificadas em 29/11/2026.", { run: { italics: true } }));
corpo.push(p("Este documento lista o que o projeto usa hoje. Arquitetura, decisões, regras de classificação, indicadores e limitações estão na documentação técnica (docs/documentacao_tecnica_final.md) e em docs/analise_mobilidade.md."));

corpo.push(h1("1. Visão geral da arquitetura"));
corpo.push(tabela(["Camada", "O que faz", "Tecnologia principal"], [
  ["Processamento (Python)", "Motor de escoamento da Fase 3 (grade de 30 m), drenagem cadastrada, GeoAI (fração construída), análise de mobilidade por trecho", "Python 3.12, GeoPandas, Shapely, Rasterio, NetworkX, scikit-learn"],
  ["Camadas derivadas", "Tiles vetoriais (MVT .pbf), detalhes por registro em JSON e meta.json com SHA-256 por camada", "GDAL 3.13 (ogr2ogr), Parquet/GeoParquet, COG"],
  ["Interface", "Landing e painel com quatro abas; mapa 3D com relevo; filtros opcionais de mobilidade", "HTML, CSS e JavaScript sem framework; MapLibre GL, PMTiles, Leaflet (2D)"],
  ["Publicação", "Site estático e dados derivados com integridade conferida no navegador", "Cloudflare Pages e Cloudflare R2; GitHub"],
  ["Qualidade", "Testes automatizados, manifestos SHA-256, catálogo de documentos", "pytest, Node, Playwright (testes de navegador)"],
], [2000, 4026, 3000]));
corpo.push(esp());
corpo.push(p("Fluxo de dados:"));
corpo.push(codigo("fontes (data/raw) -> Fase 3 (A geração, B concentração, C topografia) -> fase3_web/ (tiles + detalhe)"));
corpo.push(codigo("drenagem cadastrada (D) -> drenagem_web/        GeoAI (E, experimental) -> geoai/"));
corpo.push(codigo("Fase 3 + drenagem + GeoAI + GTFS + OSM -> analise_mobilidade (offline) -> outputs/tables/analise_mobilidade/"));
corpo.push(codigo("outputs -> camada_mobilidade.py -> mobilidade_web/ -> app/build.py (--mobilidade, opcional) -> site/"));

corpo.push(h1("2. Linguagens, runtimes e ferramentas"));
corpo.push(tabela(["Item", "Versão", "Uso"], [
  ["Python", "3.12 (exigido: >=3.12,<3.13)", "Todo o processamento; o ambiente virtual é .venv (criado com uv)"],
  ["Node.js", "26.8.2 (ambiente de desenvolvimento)", "Testes de JavaScript, testes de navegador, gerador de estilos do mapa-base e gerador deste documento"],
  ["GDAL (ogr2ogr)", "3.13.2", "Gera os tiles vetoriais MVT de cada camada derivada"],
  ["GNU Make", "Makefile do projeto", "Alvos de execução: site, análise e camada de mobilidade, testes"],
  ["Git e GitHub", "repositório helenavalanera/flooding-mapping-capstone", "Controle de versão; fluxos de publicação acionados manualmente"],
  ["uv", "usado no passo a passo de instalação", "Criação do ambiente e instalação das dependências"],
], [2000, 3000, 4026]));

corpo.push(h1("3. Bibliotecas Python"));
corpo.push(p("Versões instaladas no .venv do projeto; as restrições de versão estão em pyproject.toml e as versões exatas testadas em requirements.lock.txt (os arquivos requirements-site, -servidor e -coletor fixam subconjuntos)."));
corpo.push(tabela(["Biblioteca", "Versão", "Papel no projeto"], [
  ["GeoPandas", "1.1.4", "Dados vetoriais, GeoParquet, junções espaciais"],
  ["Shapely", "2.2.0", "Geometria, índice espacial (STRtree), amostragem de linhas"],
  ["pyproj", "3.6.1", "Sistemas de referência (EPSG:31982 métrico, EPSG:4326)"],
  ["Rasterio", "1.5.2", "Rasters e COG (relevo, camada de GeoAI)"],
  ["PyArrow", "26.0.0", "Leitura e escrita de Parquet"],
  ["pandas / NumPy", "3.1.0 / 2.5.4", "Tabelas e cálculo numérico"],
  ["NetworkX", "3.7", "Grafos viário, caminhável e dirigível (robustez, criticidade, desvios)"],
  ["pyosmium (osmium)", "4.3.2", "Leitura do PBF do OpenStreetMap (trechos, calçadas e travessias)"],
  ["pyrosm", "0.24.0", "Leitura de OSM na referência da GeoAI e no mapa"],
  ["scikit-learn", "1.9.1", "Random Forest da GeoAI e demais ajustes estatísticos"],
  ["SciPy", "1.18.1", "Rotinas numéricas e de avaliação"],
  ["Matplotlib", "3.11.2", "Mapas e gráficos estáticos"],
  ["PyYAML / requests", "6.0.3 / 2.34.2", "Configuração; downloads (imagens e catálogo STAC da GeoAI)"],
  ["boto3", "fixado em requirements-site.txt e requirements-coletor.txt (1.43.126)", "Envio dos dados derivados ao Cloudflare R2 (API compatível com S3)"],
  ["pyogrio", "0.13.0", "Leitura e escrita vetorial usada pelo GeoPandas"],
  ["pytest", "9.1.1", "Testes automatizados"],
  ["r5py", "1.1.7 (declarado)", "Declarado no pyproject; usado só em accessibility.py, fora do fluxo atual; exige Java, ausente neste ambiente"],
  ["xlrd", "declarado", "Declarado no pyproject; sem uso no código fora do material arquivado"],
], [2300, 2700, 4026]));

corpo.push(h1("4. Interface e mapa"));
corpo.push(p("A interface é estática: HTML, CSS e JavaScript sem framework e sem etapa de build de front-end (não há package.json). O mapa é carregado sob demanda e as bibliotecas de terceiros têm hash de integridade (SRI) quando vêm do CDN."));
corpo.push(tabela(["Componente", "Versão", "Origem e uso"], [
  ["MapLibre GL JS", "4.7.1", "cdnjs, com SRI. Mapa 3D com relevo sombreado (exige WebGL)"],
  ["PMTiles (leitor)", "4.5.0", "Distribuído no repositório (vendor/mapa), BSD-3-Clause. Lê o mapa-base por faixas de bytes (HTTP Range)"],
  ["Leaflet", "1.9.4", "cdnjs, com SRI. Mapa 2D de reserva quando não há WebGL"],
  ["protomaps-leaflet", "5.1.0", "vendor/mapa, BSD-3-Clause. Camada vetorial do mapa 2D"],
  ["@protomaps/basemaps", "5.7.2", "Estilos claro e escuro do mapa-base, gerados por tools/gerar_estilos_mapa.mjs"],
  ["Mapa-base", "Protomaps, build 20261115", "rs.pmtiles (217 MB, fora do Git), derivado do OpenStreetMap (ODbL)"],
  ["Noto Sans e Inter", "OFL 1.1", "Glifos dos rótulos do mapa e fonte da interface, hospedadas no repositório"],
  ["Relevo", "AWS Terrain Tiles", "Elevação exibida no mapa 3D"],
], [2300, 2300, 4426]));
corpo.push(esp());
corpo.push(p("Módulos da interface (app/static): painel.js, mapa.js, mapa2d.js, fase3.js, drenagem.js, geoai.js, mobilidade.js (filtros opcionais), resultados.js, simulador.js, config-dados.js (endereço e hash esperado de cada camada). A mobilidade só é carregada quando o build é feito com --mobilidade e a página a declara; sem isso o site é o mesmo."));

corpo.push(h1("5. Formatos de dados e referências espaciais"));
corpo.push(item("Parquet e GeoParquet: tabelas derivadas por trecho (176.836 trechos de rua) e camadas de drenagem."));
corpo.push(item("GeoTIFF COG de 7 bandas e 30 m (EPSG:31982): fração construída estimada pela GeoAI."));
corpo.push(item("Tiles vetoriais MVT (.pbf) gerados por ogr2ogr; atributos em fragmentos JSON de 1.024 registros; meta.json com contagens e SHA-256 das entradas."));
corpo.push(item("PMTiles: mapa-base. JSON: resultados do painel (sete arquivos fixos em static/data)."));
corpo.push(item("CRS: EPSG:31982 (SIRGAS 2000 / UTM 22S) para cálculo; EPSG:4326 para a web."));

corpo.push(h1("6. Métodos e módulos de processamento"));
corpo.push(tabela(["Módulo", "Função"], [
  ["escoamento.py, fluxo.py, motor_acumulo.py", "Motor da Fase 3: V = P x A x C / 1000 na grade de 30 m, contribuição acumulada a montante; cenários de 10, 20 e 30 mm"],
  ["camada_fase3.py, camada_drenagem.py, camada_mobilidade.py", "Preparação das camadas distribuíveis (tiles, detalhe, meta.json)"],
  ["geoai/", "Fração construída por célula de 30 m a partir do Sentinel-2 (Random Forest) e de embeddings AlphaEarth; experimental, não alimenta o motor"],
  ["analise_mobilidade/espinha.py", "Une A, B, C, D, E e bairro por trecho; classes triagem_territorial e sinal_combinado_prioritario (só A e B)"],
  ["analise_mobilidade/coletivo.py", "GTFS: dia de referência, casamento de itinerários com trechos (tolerância de 30 m), paradas"],
  ["analise_mobilidade/pedestres.py", "Rede caminhável do OSM, cobertura de calçadas e travessias, acesso a paradas (raio de 150 m)"],
  ["analise_mobilidade/carros.py", "Rotas sorteadas, cenário hipotético de indisponibilidade e desvio local por trecho (reaproveita robustness e criticality)"],
  ["app/build.py", "Monta o site estático; opções --fase3, --drenagem e --mobilidade; escreve o _headers com a política de conteúdo"],
], [3600, 5426]));

corpo.push(h1("7. Fontes de dados"));
corpo.push(tabela(["Fonte", "Uso", "Licença ou observação"], [
  ["Prefeitura de Porto Alegre: uso do solo (Profill 2022)", "Coeficientes do motor; referência da GeoAI", "Licença não declarada pelo serviço; regularização documental à parte; derivados agregados com atribuição"],
  ["Prefeitura de Porto Alegre: drenagem cadastrada", "Camada de contexto, fora do cálculo", "Licença não declarada pelo serviço; mesma condição"],
  ["Copernicus DEM GLO-30 (AWS Open Data)", "Relevo", "Atribuição Copernicus/ESA (DLR e Airbus)"],
  ["OpenStreetMap (Geofabrik, Sul do Brasil)", "Rede viária, calçadas, travessias, água e mapa-base", "ODbL, colaboradores do OpenStreetMap"],
  ["Sentinel-2 L2A (catálogo STAC Element 84)", "Imagens da GeoAI", "Dados Copernicus Sentinel, livres e abertos"],
  ["AlphaEarth Satellite Embedding V1 (Google e DeepMind)", "Embeddings da GeoAI", "CC BY 4.0, com atribuição exigida"],
  ["GTFS da EPTC, feed 3.5@20250918", "Itinerários e paradas programados", "Vigência até 18/12/2025 (vencido); CC Atribuição segundo o portal, licença não relida"],
  ["Open-Meteo (reanálise baseada em ERA5)", "Posição dos cenários de 10, 20 e 30 mm", "Termos da API não relidos; só números agregados"],
  ["Eventos noticiados (events.csv)", "Referência espacial", "24 eventos (2019 a 2025), geocodificação aproximada; não é validação"],
], [3000, 2700, 3326]));

corpo.push(h1("8. Publicação e infraestrutura"));
corpo.push(item("Aplicação: Cloudflare Pages, endereço configurado https://flooding-mapping-capstone.pages.dev (verificação de acesso não feita em 29/11/2026)."));
corpo.push(item("Dados derivados: Cloudflare R2, versão d-b7f6f03555d9 (camadas fase3 e drenagem, mais a camada de GeoAI); a página confere o SHA-256 do meta.json de cada camada antes de usá-lo."));
corpo.push(item("Política de conteúdo (CSP) escrita no _headers pelo build: origem própria, cdnjs, s3.amazonaws.com (relevo) e a origem do R2."));
corpo.push(item("GitHub Actions: publicar-site.yml, acionado manualmente (workflow_dispatch); nenhum push dispara publicação."));
corpo.push(item("A camada de mobilidade está no R2 em prefixo próprio (mobilidade-9219c7c26844, 3.538 objetos, 2,5 MB), verificada pela URL pública e declarada em config/publicacao.json; ela aparece no site público depois do próximo deploy do Pages (manual)."));
corpo.push(item("Licença do GTFS da EPTC: não relida; a autora decidiu publicar linhas e paradas assim, com atribuição à EPTC."));

corpo.push(h1("9. Qualidade e testes"));
corpo.push(tabela(["Verificação", "Resultado em 29/11/2026"], [
  ["pytest (suíte completa)", "942 passaram, 22 ignorados, 5 falharam (294,5 s)"],
  ["As 5 falhas", "Mesma causa: data/processed/fase3_web/ foi gerado sem o recorte municipal (176.836 trechos em vez de 143.149). Quatro em test_fase4_camada.py e uma em test_landing.py; anteriores às alterações de fechamento"],
  ["Testes de JavaScript", "Executados em Node, sem navegador (por exemplo test_fase41_js.py e a inércia do mobilidade.js)"],
  ["Testes de navegador (e2e)", "Não executados: exigem PLAYWRIGHT_CORE e CHROME_PATH. As capturas da mobilidade foram feitas por script próprio com Chrome"],
  ["Manifesto da análise de mobilidade", "Nove SHA-256 de fontes conferidos contra os arquivos; contagens conferidas"],
  ["Catálogo de documentos", "tools/consolidar_documentacao.py: índice, pasta única com SHA-256 e links verificados por teste"],
], [3000, 6026]));

corpo.push(h1("10. Reprodução"));
corpo.push(codigo("uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e \".[dev]\"   # versões exatas: requirements.lock.txt"));
corpo.push(codigo("make analise-mobilidade SEM_TRIAGEM_LOCAL=1   # ~8 min; sem a variável ~50 min"));
corpo.push(codigo("make camada-mobilidade                        # precisa de GDAL (ogr2ogr)"));
corpo.push(codigo("make site-mobilidade                          # site local com os filtros opcionais"));
corpo.push(codigo(".venv/bin/python -m pytest -p no:cacheprovider -q"));
corpo.push(p("Os dados em data/ e as saídas em outputs/ não vão ao Git. A análise precisa dos dados da Fase 3, drenagem e GeoAI em data/processed/, de data/raw/gtfs_eptc.zip e de data/interim/poa.osm.pbf."));

corpo.push(h1("11. Limitações que afetam o uso"));
corpo.push(item("Os resultados da Fase 3 são estimativas para chuvas hipotéticas e uniformes; não são previsão de alagamento, profundidade nem probabilidade."));
corpo.push(item("O GTFS está vencido e descreve serviço programado; o casamento dos itinerários com as ruas é por proximidade (a exposição do coletivo é um limite inferior)."));
corpo.push(item("As calçadas do OpenStreetMap são incompletas: ausência de registro não significa ausência de calçada."));
corpo.push(item("Os desvios para carros usam pares sorteados, sem dados de demanda ou de tráfego."));
corpo.push(item("A camada C (topografia) não entra nas classes: 77% dos trechos têm o mesmo valor."));
corpo.push(item("Não há evidência de campo nem mapa de áreas atingidas de 2024 nos dados."));
corpo.push(item("Parte das fontes tem licença não confirmada; nenhum dado derivado novo vai ao Git."));

const doc = new Document({
  creator: "Helena de Oliveira Valanera", lastModifiedBy: "Helena de Oliveira Valanera", title: "Flooding Mapping: stack técnica", description: "Stack técnica do Flooding Mapping",
  styles: {
    default: { document: { run: { font: FONTE, size: 22 } } },
    paragraphStyles: [
      { id: "Title", name: "Title", basedOn: "Normal", run: { font: FONTE, size: 44, bold: true, color: "12263A" }, paragraph: { spacing: { before: 0, after: 160 }, keepNext: true } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONTE, size: 30, bold: true, color: "12263A" }, paragraph: { spacing: { before: 320, after: 140 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONTE, size: 24, bold: true, color: "1F6FB2" }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [{ reference: "pontos", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Flooding Mapping: stack técnica · página ", font: FONTE, size: 16 }), new TextRun({ children: [PageNumber.CURRENT], font: FONTE, size: 16 })] })] }) },
    children: corpo,
  }],
});
writeFileSync(SAIDA, await Packer.toBuffer(doc));
console.log("gerado", SAIDA);
