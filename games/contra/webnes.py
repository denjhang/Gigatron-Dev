"""Serve the local WebNES checkout and the user's verified US image on loopback."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
from pathlib import Path
import re
import runpy
import sys
from urllib.parse import urlsplit

project=Path(sys.argv[1]).resolve()
root=project/'build/WebNES'
rom,_=runpy.run_path(str(Path(__file__).with_name('extract.py')))['cartridge'](project)
assert (root/'project/index_app.html').is_file()
port=int(sys.argv[2]) if len(sys.argv)>2 else 8766
host=f'127.0.0.1:{port}'

# Start on a user gesture for modern Web Audio. Show the current APU
# values with the running frame number without sending data off-machine.
bootstrap=b"""
window.onload=function(){
    const start=document.createElement('button');
    start.textContent='Start Contra (USA)  /  NTSC + audio';
    start.style.cssText='cursor:pointer;padding:14px 22px;background:#f8db67;color:#161720;border:0;font:bold 16px system-ui;border-radius:4px';
    const bar=document.createElement('div');
    bar.style.cssText='position:fixed;top:8px;left:8px;z-index:99999;background:#131722;color:#fff;padding:6px;font:14px monospace';
    bar.append(start);document.body.append(bar);
    start.onclick=function(){
        bar.textContent='Loading Contra (USA)...';
        Gui.App.start({createGuiComponents:true,loadUrl:'/contra.nes',triggerFrameRenderedEvent:true});
        const apu=Gui.App._mainboard.apu;
        const ac=apu._renderer&&apu._renderer.audioContext;
        if(ac)ac.resume();
        let period=0,vol=0;
        const write=apu.writeToRegister;
        apu.writeToRegister=function(offset,value){
            if(offset===0x400e)period=value&15;
            if(offset===0x400c)vol=value&15;
            return write.call(this,offset,value);
        };
        Gui.App.connect('frameRendered',function(surface,frame){
            if(!(frame%4))bar.textContent='WebNES  /  '+COLOUR_ENCODING_NAME+'  /  '+frame+
                '  /  N '+period+'  V '+vol+'  /  Audio '+(ac?ac.state:'off');
        });
    };
};
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host')!=host:
            return self.send_error(403)
        route=urlsplit(self.path).path
        if route=='/':
            self.send_response(302)
            self.send_header('Location','/project/index_app.html')
            self.end_headers()
            return
        mime=mimetypes.guess_type(route)[0] or 'application/octet-stream'
        if route=='/contra.nes':
            data=rom[:7]+bytes(9)+rom[16:]
        elif route=='/project/js/browserStart.js':
            data=bootstrap
        elif route.startswith(('/project/','/bower_components/')):
            target=(root/route[1:]).resolve()
            if not target.is_relative_to(root) or not target.is_file() or '.git' in target.parts:
                return self.send_error(404)
            data=target.read_bytes()
            if route=='/project/index_app.html':
                data=re.sub(rb'(?m)^.*(?:bower_components/|src="jszip.min.js").*$',b'',data)
                data=data.replace(b'</head>',b'<link rel="stylesheet" href="css/thirdparty.min.css"></head>')
                data=data.replace(b'</head>',b'<script src="js/nes.components.min.js"></script></head>')
                data=re.sub(rb'<!-- facebook api -->.*?</script>',b'',data,flags=re.S)
                data=re.sub(rb'<div id="socialMediaPanel".*?(?=<div id="canvasWrapper")',b'',data,flags=re.S)
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'self' data: blob:; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)


if __name__=='__main__':
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
