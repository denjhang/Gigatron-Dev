"""Serve a browser-only timing test of the production emulator on loopback."""
from hashlib import sha256
from http.server import ThreadingHTTPServer
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from urllib.parse import urlsplit

here = Path(__file__).resolve().parent
spec = spec_from_file_location("runjs", here.parent / "emulator/runjs/serve.py")
runjs = module_from_spec(spec)
spec.loader.exec_module(runjs)
build = runjs.BUILD
gt = build / "volleyball.gt1"
info = json.loads(gt.with_suffix(".gt1.map.json").read_bytes())
if sha256(gt.read_bytes()).hexdigest() != info["sha256"]:
    raise SystemExit("Rebuild volleyball.gt1 and its map together")
if sha256((runjs.ASSETS / "gigatron.rom").read_bytes()).hexdigest() != \
        "3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59":
    raise SystemExit("Expected the standard 128k7s8 ROM")
symbols = {f["name"]: f["start"] for f in info["fragments"]}
ball = json.loads((build / "volleyball/shapes.json").read_bytes())[16]
main = (runjs.HERE / "resources/main.js").read_text(encoding="utf-8")
hook = "highlight(gt1);"
if main.count(hook) != 1:
    raise SystemExit("Check the GT1 load completion hook")
test = (here / "volleyball-browser.js").read_text(encoding="utf-8")
args = json.dumps([symbols, ball, info["sha256"]])
start = 'if (gt1 === "volleyball.gt1") measure(cpu, vga, gamepad, audio, ...' + args + ');'
source = (main.replace(hook, hook + "\n                " + start) + "\n" + test).encode()


class Meter(runjs.Handler):
    def do_GET(self):
        if urlsplit(self.path).path != "/main.js":
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/javascript")
        self.send_header("Content-Length", str(len(source)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(source)

    def do_POST(self):
        if self.path != "/result" or self.headers.get("Origin") != "http://127.0.0.1:18768":
            return self.send_error(403)
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size < 16384:
            return self.send_error(400)
        data = json.loads(self.rfile.read(size))
        if data.get("sha256") != info["sha256"]:
            return self.send_error(400)
        print(json.dumps(data), flush=True)
        if data.get("done"):
            name = "browser-demo.json" if data.get("demo") else "browser.json"
            (build / "volleyball" / name).write_text(json.dumps(data, indent=2), encoding="utf-8")
        self.send_response(204)
        self.end_headers()


with ThreadingHTTPServer(("127.0.0.1", 18768), Meter) as server:
    print("http://127.0.0.1:18768/?gt1=volleyball.gt1&watch=1&sd=0", flush=True)
    print("http://127.0.0.1:18768/?gt1=volleyball.gt1&watch=1&sd=0&demo=1", flush=True)
    server.serve_forever()
