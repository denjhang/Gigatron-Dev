"""Launch the development cartridge on loopback, or reuse its running server."""
from http.client import HTTPConnection, HTTPException
from http.server import ThreadingHTTPServer
from pathlib import Path
import runpy
import sys
import webbrowser

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'build'
HOST = '127.0.0.1'
GAME = 'aleste-1.gt1'
FLIGHT = BUILD / 'rom-lab/flight.rom'


def running(port, files):
    # Never send the browser to an unrelated service on the same port.
    try:
        for name, path in files.items():
            # Windows loopback can take just over two seconds to refuse a connection.
            conn = HTTPConnection(HOST, port, timeout=5)
            try:
                conn.request('GET', '/' + name)
                response = conn.getresponse()
                if response.status != 200 or response.read(path.stat().st_size + 1) != path.read_bytes():
                    raise SystemExit(f'Port {port} is serving a different {name}.')
            finally:
                conn.close()
    except ConnectionRefusedError:
        return False
    except (OSError, HTTPException) as exc:
        raise SystemExit(f'Cannot verify local server on port {port}: {exc}') from exc
    return True


def main(port=8786):
    files = {GAME: BUILD / GAME, 'gigatron.rom': BUILD / 'emulator/resources/gigatron.rom'}
    if FLIGHT.is_file():
        files['compact.rom'] = FLIGHT
    for path in files.values():
        if not path.is_file() or (path.suffix == '.rom' and path.stat().st_size != 131072):
            raise SystemExit(f'Missing or invalid file: {path}')

    def show():
        url = f'http://{HOST}:{port}/?gt1={GAME}'
        if 'compact.rom' in files:
            url += '&rom=compact.rom'
        print(url, flush=True)
        if '--no-browser' not in sys.argv:
            webbrowser.open(url)

    if running(port, files):
        show()
        return
    handler = runpy.run_path(str(ROOT / 'emulator/runjs/serve.py'))['Handler']
    handler.compact = files.get('compact.rom')
    with ThreadingHTTPServer((HOST, port), handler) as server:
        print('Keep this window open while playing. Press Ctrl+C to stop.')
        show()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
