"""Serve the editable 128K frontend, local GT1 files and their maps on loopback only."""
import argparse
import hashlib
import json
import os
import shutil
from threading import Lock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[1] / 'build'
ASSETS = BUILD / 'emulator/resources'
GT1 = re.compile(r'[a-zA-Z0-9_][a-zA-Z0-9_.-]*\.[gG][tT]1')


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
    # Local counterpart of the MIDlet's retired high-score API. Only this
    # loopback session shares records. No data goes to a third party.
    compact = None
    board = []
    board_lock = Lock()

    def scores(self, entry=None):
        with self.board_lock:
            if entry and entry not in self.board:
                self.board.append(entry)
                self.board.sort(key=lambda row: row['score'], reverse=True)
                del self.board[10:]
            data = json.dumps(self.board).encode('ascii')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def do_POST(self):
        if self.path != '/aleste-scores.json':
            return self.send_error(404)
        if self.headers.get('Origin') not in {
                f'http://{host}:{self.server.server_port}' for host in ('localhost', '127.0.0.1')}:
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 128 or self.headers.get_content_type() != 'application/json':
                return self.send_error(400)
            row = json.loads(self.rfile.read(size))
            if (not isinstance(row, dict) or set(row) != {'name','score'} or
                    not re.fullmatch('[A-Z ]{1,11}', row['name']) or
                    not re.fullmatch('[0-9]{6}', row['score'])):
                return self.send_error(400)
        except (TypeError, ValueError):
            return self.send_error(400)
        self.scores(row)

    def do_HEAD(self):
        self.do_GET()

    def log_request(self, code='-', size='-'):
        if self.command != 'HEAD' or code != 200:
            super().log_request(code, size)

    def do_GET(self):
        name = urlsplit(self.path).path[1:] or 'index_128k.html'
        if name == 'aleste-scores.json':
            return self.scores()
        if name == 'programs.json':
            data = json.dumps(programs(BUILD)).encode('utf-8')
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
        elif name == 'compact.rom' and self.compact:
            path = self.compact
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
    parser.add_argument('--compact-rom', type=Path, help='serve a second local ROM as compact.rom')
    args = parser.parse_args()
    if args.compact_rom:
        if args.compact_rom.suffix != '.rom' or args.compact_rom.stat().st_size != 131072:
            parser.error('expected a 128 KiB ROM')
        Handler.compact = args.compact_rom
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
