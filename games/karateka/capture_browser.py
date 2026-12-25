"""Opt-in localhost test sink. Only the GT HTML response gets a script tag.

Serve an already built stock game. No changes to game files or its emulator.
Each page writes under build/karateka/browser-captures. Audio is a mono,
float32 WAV of rendered WebAudio frames and stays readable during capture.
"""
import functools
import hashlib
import io
import json
import re
import secrets
import socket
import struct
import sys
import time
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]/'build/karateka'
RESIDENT = '--resident' in sys.argv
WEB = BASE/('web-ram' if RESIDENT else 'web')
FAST = __name__ == '__main__' and (RESIDENT or sys.argv[1:] == ['--fast'])
OFFLINE = FAST or (__name__ == '__main__' and sys.argv[1:] == ['--offline'])
PORT = int(sys.argv[sys.argv.index('--port')+1]) if '--port' in sys.argv else 8796 if RESIDENT else 8793 if FAST else 8792 if OFFLINE else 8789
ORIGIN = f'http://127.0.0.1:{PORT}'
sessions = {}


def record(folder, kind, data, meta):
    stamp = dict(**meta, received=time.time())
    if kind == 'audio':
        idx = int(meta['context'])
        hz = int(meta['rate'])
        if not (0 < idx < 100 and 8000 <= hz <= 192000 and len(data) % 4 == 0):
            raise ValueError()
        path = folder/('audio.wav' if idx == 1 else f'audio-{idx}.wav')
        if not path.exists():
            path.write_bytes(bytes(44))
        with path.open('r+b') as f:
            f.seek(0, 2)
            stamp.update(sample=(f.tell()-44)//4, count=len(data)//4)
            f.write(data)
            size = f.tell()-44
            f.seek(0)
            f.write(struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', size+36, b'WAVE',
                                b'fmt ',16,3,1,hz,hz*4,4,32,b'data',size))
    elif kind == 'frames':
        if OFFLINE:
            from PIL import Image
            size = (meta['width'],meta['height'])
            if size != (640,480) or meta.get('encoding') != 'rgba8' or len(data)!=640*480*4:
                raise ValueError('Expected the unmodified RGBA scanout')
            start = time.perf_counter()
            buf = io.BytesIO()
            Image.frombytes('RGBA',size,data).save(buf,format='PNG',compress_level=1)
            buf.seek(0)
            with Image.open(buf) as png:
                if png.tobytes()!=data:
                    raise ValueError('Lossless frame verification failed')
            stamp.update(rgbaSha256=hashlib.sha256(data).hexdigest(),
                         pngMs=round((time.perf_counter()-start)*1000,3))
            data = buf.getvalue()
        if not data.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError()
        name = 'frame%06d.png'%int(meta['seq'])
        (folder/name).write_bytes(data)
        stamp.update(file=name, sha256=hashlib.sha256(data).hexdigest())
    with (folder/(kind+'.jsonl')).open('a', encoding='utf8') as f:
        print(json.dumps(stamp), file=f)


class Capture(SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def setup(self):
        super().setup()
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.connection.settimeout(30)

    def log_request(self, *args):
        pass

    def send(self, data, mime):
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.headers.get('Host') != ORIGIN.split('//')[1]:
            return self.send_error(403)
        if path == '/__capture.js':
            script = 'capture_offline.js' if OFFLINE else 'capture_sink.js'
            return self.send((HERE/script).read_bytes(), 'text/javascript')
        if RESIDENT and path == '/gt/index.html':
            return self.send((WEB/'gt/index.html').read_bytes(),'text/html; charset=utf-8')
        if path == '/gt/index_128k.html':
            html = (WEB/'gt/index_128k.html').read_bytes()
            token = secrets.token_hex(12)
            label = '-offline-' if OFFLINE else '-gt-'
            folder = BASE/'browser-captures'/(datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')+label+token[:8])
            folder.mkdir(parents=True)
            sessions[token] = folder
            tag = b'<script src="/__capture.js" data-id="'+token.encode()+b'"></script>'
            if OFFLINE:
                # Leave audio disabled even if the external script cannot load.
                guard = b'<script>window.AudioContext=window.webkitAudioContext=class{constructor(){throw Error("Missing offline test sink")}}</script>'
                tag = guard+(tag.replace(b'data-id=',b'data-fast="1" data-id=',1) if FAST else tag)
            if b'<head>' not in html:
                return self.send_error(500)
            return self.send(html.replace(b'<head>', b'<head>'+tag, 1), 'text/html; charset=utf-8')
        if path.endswith('.html') or path.endswith('/'):
            return self.send_error(404)
        super().do_GET()

    def do_POST(self):
        match = re.fullmatch('/__capture/([a-f0-9]{24})/(events|frames|audio)', self.path)
        if not match or match[1] not in sessions or self.headers.get('Origin') != ORIGIN:
            return self.send_error(403)
        try:
            length = int(self.headers.get('Content-Length', '-1'))
            if length < 0 or length > 2**21 or self.headers.get('Transfer-Encoding'):
                raise ValueError()
            data = self.rfile.read(length)
            meta = json.loads(self.headers['X-Capture'])
            if len(data) != length or not isinstance(meta, dict):
                raise ValueError()
            record(sessions[match[1]], match[2], data, meta)
        except (ValueError, KeyError, TypeError, OverflowError):
            return self.send_error(400)
        self.send(b'', 'text/plain')


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Capture,directory=str(WEB))) as server:
        print(ORIGIN+('/gt/index.html' if RESIDENT else '/gt/index_128k.html?gt1=karateka-1984-128.gt1'),flush=True)
        server.serve_forever()
