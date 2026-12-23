"""One local recording from Apple2js. A second pass cannot overwrite a take."""
from http.server import SimpleHTTPRequestHandler,HTTPServer
import gzip,json,struct
from pathlib import Path
from functools import partial
G=Path(__file__).resolve().parent
D=G.parents[1]/'build/karateka'
OUT=D/'apple-browser'
PAGE=b'''<!doctype html><html><meta charset=utf-8><title>Apple II | Karateka</title>
<style>body{background:#111;color:#eee;font:17px system-ui;margin:2em auto;max-width:800px}
canvas{display:block;width:100%;aspect-ratio:4/3;image-rendering:pixelated;margin-bottom:1em}
button{padding:8px 12px}</style><canvas width=560 height=192></canvas>
<button>Record Disk II</button> <output>Loading</output><script type=module src=/record.mjs></script></html>'''
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/':mime,data='text/html',PAGE
        elif self.path=='/record.mjs':mime,data='text/javascript',(G/'apple_take.mjs').read_bytes()
        elif self.path=='/keys':
            mime='application/json'
            data=json.dumps([json.loads((D/f'play-{i}/run.json').read_bytes())['keys'] for i in range(6)]).encode()
        else:return super().do_GET()
        self.send_response(200);self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_POST(self):
        if self.headers.get('Origin')!='http://127.0.0.1:8791':return self.send_error(403)
        if self.path=='/begin':
            if OUT.exists():return self.send_error(409)
            OUT.mkdir()
        elif self.path.startswith('/chunk/'):
            idx=int(self.path.split('/')[-1])
            data=self.rfile.read(int(self.headers['Content-Length']))
            raw=gzip.decompress(data)
            size,n=struct.unpack_from('<II',raw)
            h=json.loads(raw[8:8+size])
            assert idx==h['seq']
            with (OUT/f'{idx:05}.gz').open('xb') as f:f.write(data)
            h.pop('frames')
            with (OUT/'timeline.jsonl').open('a') as f:f.write(json.dumps(h)+'\n')
        else:return self.send_error(404)
        self.send_response(204);self.end_headers()
if __name__=='__main__':
    HTTPServer(('127.0.0.1',8791),partial(Handler,directory=str(D/'web'))).serve_forever()
