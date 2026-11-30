import mimetypes, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
SITE = Path(sys.argv[1]); PM = Path(sys.argv[2])
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split("?")[0]
        f = PM if p == "/mapa/rs.pmtiles" else (SITE / p.lstrip("/") if p != "/" else SITE / "index.html")
        if not f.is_file(): self.send_response(404); self.end_headers(); return
        tam = f.stat().st_size; ini, fim, cod = 0, tam - 1, 200
        r = self.headers.get("Range")
        if r and r.startswith("bytes="):
            a, _, b = r[6:].partition("-"); ini = int(a or 0); fim = int(b) if b else tam - 1; fim = min(fim, tam - 1); cod = 206
        tipo = "application/x-protobuf" if f.suffix == ".pbf" else (mimetypes.guess_type(str(f))[0] or "application/octet-stream")
        self.send_response(cod); self.send_header("Content-Type", tipo); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(fim - ini + 1))
        if cod == 206: self.send_header("Content-Range", f"bytes {ini}-{fim}/{tam}")
        self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(ini); restante = fim - ini + 1
            while restante > 0:
                b = fh.read(min(1 << 20, restante))
                if not b: break
                self.wfile.write(b); restante -= len(b)
ThreadingHTTPServer(("127.0.0.1", 8780), H).serve_forever()
