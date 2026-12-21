"""Serve the editable 128K frontend, local GT1 files and their maps on loopback only."""
import argparse
import hashlib
import json
import os
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[1] / 'build'
ASSETS = BUILD / 'emulator/resources'
GT1 = re.compile(r'[a-zA-Z0-9_][a-zA-Z0-9_.-]*\.[gG][tT]1')
LAB_ROMS = ('compact.rom', 'place.rom', 'pairs.rom', 'unpack.rom', 'runs.rom', 'rows3.rom', 'scroll.rom')


def roms(directory):
    """List only selectable 128K images explicitly served below."""
    for name in ('gigatron.rom', *LAB_ROMS):
        path = directory / ('emulator/resources' if name == 'gigatron.rom' else 'rom-lab') / name
        if path.is_file() and not path.is_symlink() and path.stat().st_size == 131072:
            yield dict(name=name, bytes=131072, tracks=[],
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def programs(directory):
    """Only list top-level GT1s already reachable through this server."""
    items = []
    for path in sorted(directory.iterdir(), key=lambda f: f.name.casefold()):
        if not GT1.fullmatch(path.name) or path.is_symlink() or not path.is_file():
            continue
        item = dict(name=path.name, bytes=path.stat().st_size, tracks=[])
        sidecar = path.with_suffix(path.suffix + '.map.json')
        if sidecar.is_file() and not sidecar.is_symlink():
            try:
                info = json.loads(sidecar.read_text(encoding='utf-8'))
                if isinstance(info, dict) and isinstance(info.get('tracks'), list) and \
                        info.get('sha256') == hashlib.sha256(path.read_bytes()).hexdigest():
                    item['tracks'] = [t for t in info['tracks'] if isinstance(t, str)]
            except (OSError, ValueError):
                pass  # A missing or partially rebuilt map need not hide the GT1.
        items.append(item)
    return items


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.do_GET()

    def log_message(self, fmt, *args):
        # A background server can outlive its launching terminal. A closed
        # stderr must never abort send_response before the headers are sent.
        try:
            if getattr(self, 'command', '') != 'HEAD' and sys.stderr:
                super().log_message(fmt, *args)
        except (OSError, ValueError):
            pass

    def do_GET(self):
        name = urlsplit(self.path).path[1:] or 'index_128k.html'
        if name == 'programs.json':
            data = json.dumps([*programs(BUILD), *roms(BUILD)]).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(data)
            return
        mime = 'application/octet-stream'
        gt1 = name.removesuffix('.map.json')
        if GT1.fullmatch(gt1):
            path = BUILD / name
            if gt1 != name:
                binary = BUILD / gt1
                if not binary.is_file() or binary.is_symlink():
                    return self.send_error(404)
                mime = 'application/json'
        elif name in LAB_ROMS:
            path = BUILD / 'rom-lab' / name
        elif name in ('gigatron.rom', 'sd.vhd', 'favicon.ico', 'neutralino.js'):
            path = ASSETS / name
        elif name == 'index_128k.html' or re.fullmatch(r'[a-z0-9_]+\.(?:js|css)', name):
            path = HERE / 'resources' / name
            mime = 'text/html; charset=utf-8'
        else:
            return self.send_error(404)
        if not path.is_file() or path.is_symlink():
            return self.send_error(404)
        if name.endswith('.js'):
            mime = 'text/javascript'
        elif name.endswith('.css'):
            mime = 'text/css; charset=utf-8'
        with path.open('rb') as stream:
            self.send_response(200)
            self.send_header('Content-Type', mime)
            stat = os.fstat(stream.fileno())
            self.send_header('Content-Length', str(stat.st_size))
            if GT1.fullmatch(name):
                self.send_header('ETag', f'"{stat.st_mtime_ns}-{stat.st_size}"')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            if self.command != 'HEAD':
                shutil.copyfileobj(stream, self.wfile)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', nargs='?', help='GT1 filename in build/')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    if args.name and not (GT1.fullmatch(args.name) and (BUILD / args.name).is_file()):
        parser.error('expected an existing .gt1 filename in build/')
    if not (ASSETS / 'gigatron.rom').is_file():
        parser.error('run python -I emulator/runjs/assemble.py --web-only first')
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        query = '?gt1=' + args.name + '&watch=1' if args.name else ''
        print(f'http://127.0.0.1:{server.server_port}/{query}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
