"""Serve the local user's original MIDlet under FreeJ2ME-Web, with byte ranges."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / 'build/aleste-java/tools'
WEB = TOOLS / 'freej2me-web/web'
JAR = ROOT / 'games/Power-Strike_J2ME_ZH_v102-Nokia-N7260.jar'
PLAYER = TOOLS / 'freej2me-web.jar'
TYPES = {'.js':'text/javascript', '.html':'text/html', '.wasm':'application/wasm',
         '.css':'text/css', '.jar':'application/java-archive', '.zip':'application/zip',
         '.json':'application/json', '.png':'image/png', '.svg':'image/svg+xml'}


def bundle():
    data = BytesIO()
    with ZipFile(data, 'w') as app:
        app.write(JAR, 'app.jar')
        app.writestr('name', 'Aleste')
        app.writestr('config/settings.conf', 'phone:Nokia\nwidth:128\nheight:128\n'
                     'fps:0\nsound:on\nrotate:off\nfontSize:0\ndgFormat:4444\n'
                     'queuedPaint:off\nforceFullscreen:off\ntextureDisableFilter:off\n')
        for name in ['appproperties','systemproperties']:
            app.writestr('config/'+name+'.conf', '')
    return data.getvalue()


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.do_GET(False)

    def do_GET(self, body=True):
        path = urlsplit(self.path).path
        if path == '/':
            self.send_response(302)
            self.send_header('Location', '/run.html?app=aleste102')
            self.end_headers()
            return
        if not re.fullmatch(r'/[\w./-]+', path) or '..' in path:
            return self.send_error(404)
        file = (WEB / path[1:]).resolve()
        if path == '/apps/aleste102.zip':
            data = bundle()
        elif path == '/freej2me-web.jar':
            data = PLAYER.read_bytes()
        elif file.is_relative_to(WEB) and file.is_file():
            data = file.read_bytes()
        else:
            return self.send_error(404)
        size = len(data)
        rng = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range', ''))
        if rng:
            start = int(rng[1])
            end = min(size-1, int(rng[2] or size-1))
            if start > end:
                return self.send_error(416)
            data = data[start:end+1]
            self.send_response(206)
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        else:
            self.send_response(200)
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Content-Type', TYPES.get(file.suffix, 'application/octet-stream'))
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        if body:
            self.wfile.write(data)


if __name__ == '__main__':
    if hashlib.sha256(PLAYER.read_bytes()).hexdigest() != '4b0bf929fd1bef8d3fd0c4d0f286ba9d1a7e7ba2b83914ec601f6c1559510130':
        raise SystemExit('Check FreeJ2ME-Web version')
    print('Nokia v1.02', hashlib.sha256(JAR.read_bytes()).hexdigest(),
          'http://127.0.0.1:8792/', flush=True)
    ThreadingHTTPServer(('127.0.0.1',8792),Handler).serve_forever()
