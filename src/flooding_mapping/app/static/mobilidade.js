/* Mobilidade (opcional): filtros do mapa para trechos prioritários, linhas e paradas de ônibus e rede caminhável, com a consulta de atributos ao clicar.
   Só age quando a página declara a camada (window.FM_DADOS.mobilidade, escrito pelo build com --mobilidade) e o mapa usa WebGL. Todos os filtros começam desligados;
   os dados só são baixados quando um filtro é ligado. Não é uma aba nem um índice: cruza camadas e rede, sem risco, previsão, profundidade ou probabilidade.
   Os dados vêm de data/processed/mobilidade_web (camada_mobilidade.py): classes, postos relativos e contagens, sem os valores físicos de A e B. */
(function () {
  "use strict";
  var Mob = { meta: null, erro: null, ligadas: {}, frags: {}, montado: false };
  window.Mobilidade = Mob;
  var D = window.FM_DADOS, M = window.Mapa, Lg = window.Logic;
  if (!D || !D.mobilidade || !M || !Lg) return;

  var CAMADAS = {
    prioritarios: { rotulo: "Trechos prioritários (sinal combinado)", ids: ["mob-prioritarios-halo", "mob-prioritarios"] },
    linhas: { rotulo: "Linhas de ônibus (itinerários programados)", ids: ["mob-linhas"] },
    paradas: { rotulo: "Paradas de ônibus", ids: ["mob-paradas"] },
    caminhavel: { rotulo: "Rede caminhável (só triagem elevada)", ids: ["mob-caminhavel"] }
  };
  var ORDEM = ["prioritarios", "linhas", "paradas", "caminhavel"];
  var ROTULOS = {
    segmento_id: "Trecho (OpenStreetMap)", nome: "Nome", bairro: "Bairro", highway: "Tipo de via", triagem_territorial: "Triagem territorial (relativa à cidade)",
    sinal_combinado_prioritario: "Sinal combinado prioritário", pct_geracao: "Posto de A (geração)", pct_concentracao: "Posto de B (concentração)", pct_retencao: "Posto de C (topografia, independente)",
    gtfs_n_linhas: "Linhas programadas no trecho", gtfs_n_viagens_dia_ref: "Viagens programadas no dia de referência", gtfs_n_paradas: "Paradas no trecho", caminhavel: "Rede caminhável",
    ped_calcada_mapeada: "Calçada registrada no OpenStreetMap", ped_calcada_declarada_ausente: "OpenStreetMap declara sem calçada", ped_calcada_sem_registro: "Sem registro de calçada no OpenStreetMap",
    ped_travessia_mapeada: "Travessia registrada", ped_via_pedonal: "Via exclusivamente de pedestres", dirigivel: "Malha dirigível", carro_uso_rotas_amostra: "Presença em rotas amostradas (carro)",
    carro_razao_desvio_local: "Razão de desvio local", carro_desvio_extra_m: "Desvio extra se o trecho ficar indisponível (m)", carro_nos_isolados: "Cruzamentos isolados se indisponível",
    evento_referencia_n: "Eventos noticiados a até 50 m (referência, não validação)", shape_id: "Itinerário", route_id: "Linha (id)", route_short_name: "Linha", route_long_name: "Nome da linha",
    viagens_do_itinerario: "Viagens deste itinerário no dia de referência", viagens_programadas_dia_ref: "Viagens da linha no dia de referência", km_em_poa: "km da linha em Porto Alegre",
    km_em_triagem_elevada: "km em triagem elevada", km_em_sinal_combinado: "km em sinal combinado", parcela_km_em_sinal_combinado: "Parcela do percurso em sinal combinado",
    stop_id: "Parada (id)", stop_name: "Parada", gtfs_viagens_dia_ref: "Viagens programadas no dia de referência", acesso_trecho_da_parada_em_sinal: "Trecho da parada é sinal combinado",
    acesso_km_rede: "km de rede caminhável a 150 m", acesso_km_sinal_combinado: "km de sinal combinado a 150 m", acesso_parcela_sinal_combinado: "Parcela em sinal combinado a 150 m",
    acesso_parcela_triagem_elevada: "Parcela em triagem elevada a 150 m"
  };
  var TITULO = { prioritarios: "Trecho prioritário", linhas: "Itinerário de ônibus", paradas: "Parada de ônibus", caminhavel: "Trecho caminhável" };
  var GRUPO_GTFS = { prioritarios: true, linhas: true, paradas: true };
  var TRIAGEM = { elevada: "elevada", intermediaria: "intermediária", baixa: "baixa", sem_dado: "sem dado", fora_do_municipio: "fora de Porto Alegre" };

  function el(id) { return document.getElementById(id); }
  function esc(s) { return Lg.esc(String(s)); }
  function base() { return D.base("mobilidade"); }
  function getJson(u) { return fetch(u, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status + " em " + u); return r.json(); }); }

  /* Valor legível; nulo é "não informado", nunca zero. */
  function valor(c, v) {
    if (v === null || v === undefined) return "não informado";
    if (v === true) return "sim";
    if (v === false) return "não";
    if (v === "sem_alternativa_em_3_km") return "sem alternativa em 3 km (raio local)";
    if (c === "triagem_territorial") return TRIAGEM[v] || String(v);
    if (/^pct_/.test(c) || c === "parcela_km_em_sinal_combinado" || /^acesso_parcela_/.test(c)) return typeof v === "number" ? Math.round(v * 100) + " %" : String(v);
    if (c === "carro_uso_rotas_amostra") return typeof v === "number" ? (v * 100).toFixed(1).replace(".", ",") + " % das rotas sorteadas" : String(v);
    if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(2).replace(".", ",");
    return String(v);
  }
  function avisoGtfs() {
    var g = Mob.meta && Mob.meta.gtfs; if (!g) return "";
    return "Feed GTFS " + esc(g.feed_version) + ", vigência até " + esc(g.feed_end_date) + (g.feed_vigente_na_execucao ? "" : " (vencido há " + esc(g.dias_desde_o_fim_do_feed) + " dias na geração dos dados)") +
      ": serviço programado, não a operação atual. Itinerários casados por proximidade: a exposição do coletivo é um limite inferior. Fonte: Empresa Pública de Transporte e Circulação (EPTC), dados abertos de Porto Alegre.";
  }
  function detalheHtml(camada, rec) {
    var linhas = Object.keys(rec).filter(function (c) { return c !== "sinal_combinado_prioritario" || camada === "prioritarios" || camada === "caminhavel"; }).map(function (c) {
      return "<tr><th scope='row'>" + esc(ROTULOS[c] || c) + "</th><td>" + esc(valor(c, rec[c])) + "</td></tr>";
    }).join("");
    var avisos = [];
    if (GRUPO_GTFS[camada]) avisos.push(avisoGtfs());
    if (camada === "prioritarios" || camada === "caminhavel") avisos.push("Calçadas e travessias do OpenStreetMap são incompletas: ausência de registro não significa ausência de calçada.");
    if (camada === "prioritarios") avisos.push("O desvio é calculado na malha dirigível, sem dados de demanda ou de tráfego. Cruzamento de camadas, não previsão de alagamento.");
    return "<h2 id='h-contexto'>Seleção</h2><p class='small'><strong>Mobilidade · " + esc(TITULO[camada]) + "</strong></p><table class='dados'><tbody>" + linhas + "</tbody></table>" +
      avisos.filter(Boolean).map(function (a) { return "<p class='small'>" + a + "</p>"; }).join("");
  }
  /* Atributos do registro n: o fragmento de 1.024 registros é baixado uma vez. */
  function registro(camada, n) {
    var tam = Mob.meta.tamanho_do_fragmento, k = Math.floor(n / tam), chave = camada + "/" + k;
    var p = Mob.frags[chave] || (Mob.frags[chave] = getJson(base() + "detalhe/" + camada + "/" + ("0000" + k).slice(-4) + ".json"));
    return p.then(function (f) { var r = {}; f.colunas.forEach(function (c, i) { r[c] = f.linhas[n - f.primeiro_n][i]; }); return r; });
  }

  function sintese() {
    var s = Mob.meta && Mob.meta.sintese_por_bairro; if (!s) return "";
    var ix = {}; s.colunas.forEach(function (c, i) { ix[c] = i; });
    var linhas = s.linhas.slice().sort(function (a, b) { return b[ix.km_sinal_combinado] - a[ix.km_sinal_combinado]; }).map(function (r) {
      return "<tr><th scope='row'>" + esc(r[ix.bairro]) + "</th><td>" + r[ix.n_trechos_sinal_combinado] + "</td><td>" + valor("x", r[ix.km_sinal_combinado]) + "</td><td>" + r[ix.n_linhas_em_trechos_sinal] + "</td><td>" + r[ix.n_paradas_em_trecho_sinal] + "</td></tr>";
    }).join("");
    return "<details><summary>Síntese por bairro (" + s.linhas.length + ")</summary><div style='max-height:14rem;overflow:auto'><table class='dados'><thead><tr><th>Bairro</th><th>Trechos prioritários</th><th>km</th><th>Linhas</th><th>Paradas</th></tr></thead><tbody>" + linhas +
      "</tbody></table></div><p class='small'>Soma dos trechos por bairro: " + s.trechos_prioritarios_com_bairro + " de " + s.trechos_prioritarios_total + " (" + s.trechos_prioritarios_sem_bairro + " sem bairro). Contagens do que foi cruzado, sem índice único.</p></details>";
  }

  /* ----------------------------------------------------------------------- mapa */
  function fonte(camada) {
    var z = Mob.meta.camadas[camada].zoom, id = "mob-" + camada;
    if (M.map.getSource(id)) return;
    M.map.addSource(id, { type: "vector", tiles: [base() + "tiles/" + camada + "/{z}/{x}/{y}.pbf"], minzoom: z[0], maxzoom: z[1] });
  }
  function desenho(camada) {
    var m = M.map, s = "mob-" + camada, f = Mob.meta.camadas[camada].zoom[0];
    if (m.getLayer("mob-" + camada) || (camada === "prioritarios" && m.getLayer("mob-prioritarios-halo"))) return;
    if (camada === "prioritarios") {
      m.addLayer({ id: "mob-prioritarios-halo", type: "line", source: s, "source-layer": camada, minzoom: f, paint: { "line-color": "#ffffff", "line-width": ["interpolate", ["linear"], ["zoom"], 12, 4, 17, 9] }, layout: { visibility: "none" } });
      m.addLayer({ id: "mob-prioritarios", type: "line", source: s, "source-layer": camada, minzoom: f, paint: { "line-color": "#b03a2e", "line-width": ["interpolate", ["linear"], ["zoom"], 12, 2, 17, 5] }, layout: { visibility: "none" } });
    } else if (camada === "linhas") {
      m.addLayer({ id: "mob-linhas", type: "line", source: s, "source-layer": camada, minzoom: f, paint: { "line-color": "#1f6fb2", "line-opacity": 0.7, "line-width": ["interpolate", ["linear"], ["zoom"], 11, 1, 17, 3] }, layout: { visibility: "none" } });
    } else if (camada === "paradas") {
      m.addLayer({ id: "mob-paradas", type: "circle", source: s, "source-layer": camada, minzoom: f, paint: { "circle-color": "#12263a", "circle-stroke-color": "#ffffff", "circle-stroke-width": 1, "circle-radius": ["interpolate", ["linear"], ["zoom"], 14, 2.5, 18, 6] }, layout: { visibility: "none" } });
    } else {
      m.addLayer({ id: "mob-caminhavel", type: "line", source: s, "source-layer": camada, minzoom: f, paint: { "line-color": ["match", ["get", "cal"], 1, "#2e8b57", 2, "#7d8a93", "#8fbf9f"], "line-width": ["interpolate", ["linear"], ["zoom"], 14, 1, 18, 3] }, layout: { visibility: "none" } });
    }
    CAMADAS[camada].ids.forEach(function (id) {
      m.on("mouseenter", id, function () { m.getCanvas().style.cursor = "pointer"; });
      m.on("mouseleave", id, function () { m.getCanvas().style.cursor = ""; });
      m.on("click", id, function (e) {
        var ft = e.features && e.features[0]; if (!ft || ft.properties.n === undefined) return;
        registro(camada, Number(ft.properties.n)).then(function (rec) { el("contexto").innerHTML = detalheHtml(camada, rec); }).catch(function () { el("contexto").innerHTML = "<h2 id='h-contexto'>Seleção</h2><p class='small'>Não foi possível ler os atributos deste elemento.</p>"; });
      });
    });
  }
  function aplicar(camada) {
    var on = !!Mob.ligadas[camada];
    if (on) { fonte(camada); desenho(camada); }
    CAMADAS[camada].ids.forEach(function (id) { if (M.map.getLayer(id)) M.map.setLayoutProperty(id, "visibility", on ? "visible" : "none"); });
  }
  function painel() {
    var box = el("mob-opcoes"); if (!box) return;
    box.innerHTML = "<h3 id='h-mob' class='small'>Mobilidade (opcional)</h3>" + ORDEM.map(function (c) {
      return "<label class='camada'><input type='checkbox' data-mob='" + c + "'" + (Mob.ligadas[c] ? " checked" : "") + "> " + esc(CAMADAS[c].rotulo) + "</label>";
    }).join("") + "<p class='small'>Cruzamento de camadas e de rede. " + esc((Mob.meta.avisos || [])[1] || "") + "</p>" + sintese() + "<p class='small'>" + (Mob.meta.atribuicao || []).map(esc).join(" ") + "</p>";
    Array.prototype.forEach.call(box.querySelectorAll("input[data-mob]"), function (i) { i.addEventListener("change", function () { Mob.ligadas[i.dataset.mob] = i.checked; aplicar(i.dataset.mob); }); });
  }
  function montar() {
    if (Mob.montado || !M.pronto || !M.map || M.motorNome !== "gl") return;
    var ancora = el("geoai-opcoes"); if (!ancora) return;
    Mob.montado = true;
    var box = document.createElement("div"); box.id = "mob-opcoes"; box.className = "opcoes-camada"; box.setAttribute("role", "group"); box.setAttribute("aria-labelledby", "h-mob");
    ancora.parentNode.insertBefore(box, ancora.nextSibling);
    D.lerMeta("mobilidade").then(function (meta) { Mob.meta = meta; painel(); }).catch(function (e) { Mob.erro = e; box.innerHTML = "<p class='small'>Camada de mobilidade indisponível: " + esc(e.message) + "</p>"; });
  }

  /* Espera o mapa ficar pronto sem alterar o fluxo existente: encadeia depois de M.iniciar. */
  var iniciar = M.iniciar;
  M.iniciar = function () { return iniciar.apply(M, arguments).then(function (r) { montar(); return r; }); };
  if (M.pronto) montar();
})();
