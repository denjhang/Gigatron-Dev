"""Use this worktree's 128K frontend with the development ROM from the main tree."""
from http.server import ThreadingHTTPServer
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec

root=Path(__file__).resolve().parents[2]
spec=spec_from_file_location('runjs',root/'emulator/runjs/serve.py')
runjs=module_from_spec(spec)
spec.loader.exec_module(runjs)
runjs.ASSETS=root.parents[2]/'build/emulator/resources'
if not (runjs.ASSETS/'gigatron.rom').is_file() or not (root/'build/kungfu.gt1').is_file():
    raise SystemExit('Build the emulator ROM in the main repository and kungfu.gt1 in this worktree first.')
with ThreadingHTTPServer(('127.0.0.1',8767),runjs.Handler) as server:
    print('http://127.0.0.1:8767/?gt1=kungfu.gt1&watch=1&sd=0',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
