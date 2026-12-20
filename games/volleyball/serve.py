"""Serve the Mode 1 port on loopback using the existing 128K emulator."""
from hashlib import sha256
from http.server import ThreadingHTTPServer
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

root = Path(__file__).resolve().parents[2]
spec = spec_from_file_location("runjs", root / "emulator/runjs/serve.py")
runjs = module_from_spec(spec)
spec.loader.exec_module(runjs)
if not (runjs.ASSETS / "gigatron.rom").exists() and root.parent.name == "worktrees":
    runjs.ASSETS = root.parents[2] / "build/emulator/resources"
rom = runjs.ASSETS / "gigatron.rom"
if not rom.is_file() or not (root / "build/volleyball.gt1").exists():
    raise SystemExit("Build the emulator ROM and volleyball.gt1 first.")
if sha256(rom.read_bytes()).hexdigest() != "3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59":
    raise SystemExit("Expected the standard 128k7s8 ROM.")
with ThreadingHTTPServer(("127.0.0.1", 8768), runjs.Handler) as server:
    print("http://127.0.0.1:8768/?gt1=volleyball.gt1&watch=1&sd=0", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
