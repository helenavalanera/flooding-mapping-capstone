import { spawn } from "node:child_process"; import { writeFileSync } from "node:fs";
const OUT = process.argv[2], URL0 = "http://127.0.0.1:8780/painel.html#poa/mapa?lon=-51.21249&lat=-30.05194&zoom=15";
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ["--headless=new", "--remote-debugging-port=9333", "--window-size=1500,950", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--user-data-dir=/tmp/fm-chrome-demo", "--no-first-run", "about:blank"], { stdio: "ignore" });
const esp = (ms) => new Promise((r) => setTimeout(r, ms));
let alvo; for (let i = 0; i < 40 && !alvo; i++) { await esp(500); try { alvo = (await (await fetch("http://127.0.0.1:9333/json/list")).json()).find((t) => t.type === "page"); } catch {} }
const ws = new WebSocket(alvo.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r));
let id = 0; const pend = new Map(); ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); } };
const cmd = (method, params = {}) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => (await cmd("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true })).result?.result?.value;
const foto = async (nome) => { const r = await cmd("Page.captureScreenshot", { format: "png" }); writeFileSync(`${OUT}/${nome}`, Buffer.from(r.result.data, "base64")); console.log("capturada", nome); };
await cmd("Page.enable"); await cmd("Page.navigate", { url: URL0 });
for (let i = 0; i < 60; i++) { await esp(1000); if (await ev("!!(window.Mapa && Mapa.pronto && document.getElementById('mob-opcoes') && document.querySelector('#mob-opcoes input'))")) break; }
const ir = async () => { await ev("Mapa.map.jumpTo({center:[-51.21249,-30.05194], zoom:16, pitch:0, bearing:0})"); await esp(9000); };
await ir();
console.log("estado", JSON.stringify(await ev("({pronto: !!(window.Mapa && Mapa.pronto), motor: window.Mapa && Mapa.motorNome, grupo: !!document.getElementById('mob-opcoes'), marcados: document.querySelectorAll('#mob-opcoes input:checked').length, total: document.querySelectorAll('#mob-opcoes input').length})")));
await foto("mobilidade_01_filtros_desligados.png");
await ev("document.querySelectorAll('#mob-opcoes input[data-mob]').forEach(i => { i.checked = true; i.dispatchEvent(new Event('change')); })"); await esp(12000);
console.log("camadas", JSON.stringify(await ev("['mob-prioritarios','mob-linhas','mob-paradas','mob-caminhavel'].map(l => l + ':' + (Mapa.map.getLayer(l) ? Mapa.map.getLayoutProperty(l,'visibility') : 'ausente') + ':' + Mapa.map.queryRenderedFeatures({layers:[l]}).length)")));
await foto("mobilidade_02_filtros_ligados.png");
const pt = await ev("(() => { const r = Mapa.map.getCanvas().getBoundingClientRect(); const fs = Mapa.map.queryRenderedFeatures({layers:['mob-prioritarios']}); for (const f of fs) { const c = f.geometry.type === 'LineString' ? f.geometry.coordinates : f.geometry.coordinates[0]; for (const m of c) { const p = Mapa.map.project(m); const x = r.left + p.x, y = r.top + p.y; if (x > 350 && x < 950 && y > 220 && y < 720) return {x, y, n: f.properties.n}; } } return null; })()");
console.log("alvo", JSON.stringify(pt));
if (pt) { for (const t of ["mouseMoved", "mousePressed", "mouseReleased"]) await cmd("Input.dispatchMouseEvent", { type: t, x: pt.x, y: pt.y, button: "left", clickCount: 1 }); await esp(2500);
  console.log("selecao", JSON.stringify((await ev("document.getElementById('contexto').innerText.slice(0, 700)")))); await ev("(function(){var c=document.getElementById('sel-card'); if(c) c.hidden=false; var x=document.getElementById('contexto'); x.scrollIntoView({block:'center'}); return !!c;})()"); await esp(800); await foto("mobilidade_03_consulta_do_trecho.png"); }
ws.close(); chrome.kill(); process.exit(0);
