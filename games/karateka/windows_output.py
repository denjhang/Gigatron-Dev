"""Loopback-only live GT PCM output to the Windows default playback endpoint."""
from collections import deque
import ctypes as ct
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import threading
import time
import socket

RATE=31250

class WaveHeader(ct.Structure):
    _fields_=[('data',ct.c_void_p),('length',ct.c_uint),('recorded',ct.c_uint),
              ('user',ct.c_size_t),('flags',ct.c_uint),('loops',ct.c_uint),
              ('next',ct.c_void_p),('reserved',ct.c_size_t)]

class WaveFormat(ct.Structure):
    _pack_=1
    _fields_=[('tag',ct.c_ushort),('channels',ct.c_ushort),('rate',ct.c_uint),
              ('bps',ct.c_uint),('align',ct.c_ushort),('bits',ct.c_ushort),('extra',ct.c_ushort)]

def check(result):
    if result:raise OSError(f'waveOut error {result}')

class Speaker:
    def __init__(self,capture=None):
        self.capture=capture
        self.deadlines=deque()
        self.until=0.0
        self.handle=ct.c_void_p()
        self.pending=deque()
        self.frames=self.voices=self.last_voice=self.peak=self.blocks=0
        self.lock=threading.Lock()
        self.last=0
        self.owner=None
        self.busy=0
        self.voice_samples=0

    def open(self):
        if self.capture or self.handle.value:return
        if os.name!='nt':raise OSError('Windows audio unavailable')
        self.dll=ct.WinDLL('winmm')
        fmt=WaveFormat(1,1,RATE,RATE*2,2,16,0)
        check(self.dll.waveOutOpen(ct.byref(self.handle),-1,ct.byref(fmt),0,0,0))

    def reap(self):
        # WHDR_DONE is set by the device, not by the HTTP receiver.
        if self.capture:
            now=time.monotonic()
            for next_item,deadline in zip(self.pending,self.deadlines):
                if deadline>now:break
                next_item[0].flags|=1
        while self.pending and self.pending[0][0].flags&1:
            hdr,buf,voice,peak=self.pending.popleft()
            if self.capture:self.deadlines.popleft()
            else:check(self.dll.waveOutUnprepareHeader(self.handle,ct.byref(hdr),ct.sizeof(hdr)))
            self.frames+=hdr.length//2
            self.busy-=hdr.length//2
            self.blocks+=1
            if peak:self.peak=peak
            if voice and peak:
                self.voices+=1
                self.last_voice=voice
                self.voice_samples+=hdr.length//2

    def close(self):
        if self.handle.value:
            check(self.dll.waveOutReset(self.handle))
            self.reap()
            check(self.dll.waveOutClose(self.handle))
            self.handle=ct.c_void_p()

    def send(self,owner,data,voice=0):
        with self.lock:
            self.reap()
            if data:
                if self.owner!=owner:
                    if self.pending:raise BlockingIOError('Another game is playing')
                    self.owner=owner
                    self.voice_samples=0
                    self.frames=self.voices=self.last_voice=self.peak=self.blocks=0
                self.open()
                if self.busy>RATE//2:raise BlockingIOError('Output queue full')
                pcm=memoryview(data).cast('h')
                peak=max(abs(min(pcm)),abs(max(pcm)))
                if peak>24576:raise ValueError('Level exceeds GT range')
                buf=ct.create_string_buffer(data)
                hdr=WaveHeader(ct.addressof(buf),len(data))
                if self.capture:
                    # File sink and a finite 31,250 Hz queue. Never open winmm.
                    now=time.monotonic()
                    self.until=max(self.until,now)+len(pcm)/RATE
                    self.deadlines.append(self.until)
                    path=self.capture/owner
                    with path.with_suffix('.pcm').open('ab') as f:f.write(data)
                    with path.with_suffix('.txt').open('a',encoding='ascii') as f:
                        if f.tell()==0:f.write('# 31250 Hz mono signed PCM16. One sample per line.\n')
                        f.write('\n'.join(map(str,pcm))+'\n')
                    with path.with_suffix('.jsonl').open('a',encoding='ascii') as f:
                        print(json.dumps([now,self.frames+self.busy,len(pcm),voice,peak,self.busy]),file=f)
                else:
                    check(self.dll.waveOutPrepareHeader(self.handle,ct.byref(hdr),ct.sizeof(hdr)))
                    try:check(self.dll.waveOutWrite(self.handle,ct.byref(hdr),ct.sizeof(hdr)))
                    except OSError:
                        self.dll.waveOutUnprepareHeader(self.handle,ct.byref(hdr),ct.sizeof(hdr))
                        raise
                self.pending.append((hdr,buf,voice,peak))
                self.busy+=len(pcm)
                self.last=time.monotonic()
            if not self.capture and os.name!='nt':raise OSError("Windows audio unavailable")
            if owner!=self.owner:return dict(frames=0,queued=0,voice=0,voiced=0,peak=0,blocks=0,voiceSamples=0)
            return dict(voiceSamples=self.voice_samples,frames=self.frames,queued=self.busy,voice=self.last_voice,
                        voiced=self.voices,peak=self.peak,blocks=self.blocks)

class LocalServer(ThreadingHTTPServer):
    def __init__(self,*args):
        self.speaker=Speaker()
        self.recorder=Speaker()
        super().__init__(*args)

    def service_actions(self):
        s=self.speaker
        with s.lock:
            s.reap()
            if s.handle.value and not s.pending and time.monotonic()-s.last>5:s.close()

    def server_close(self):
        with self.speaker.lock:self.speaker.close()
        super().server_close()

class GameHandler(SimpleHTTPRequestHandler):
    protocol_version='HTTP/1.1'

    def setup(self):
        super().setup()
        self.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        self.connection.settimeout(15)

    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        super().end_headers()

    def do_POST(self):
        host=self.headers.get('Host','')
        owner=self.headers.get('X-GT-Player','')
        if (self.path not in ('/_gt/pcm','/_gt/record') or host not in ('127.0.0.1:'+str(self.server.server_port),
                'localhost:'+str(self.server.server_port)) or self.headers.get('Origin')!='http://'+host
                or self.headers.get('Content-Type')!='application/octet-stream'
                or not owner.isascii() or not owner.isalnum() or len(owner)!=32 or self.headers.get('Transfer-Encoding')):
            self.send_error(403)
            return
        try:
            size=int(self.headers.get('Content-Length','-1'))
            voice=int(self.headers.get('X-GT-Voice','0'))
            if size<0 or size>RATE*2 or size%2 or (voice and not 23<=voice<=36):
                raise ValueError('invalid packet')
            data=self.rfile.read(size)
            if len(data)!=size:raise ValueError('truncated')
            output=self.server.speaker
            if self.path=='/_gt/record':
                output=self.server.recorder
                if not output.capture:raise ValueError('recording disabled')
            reply=json.dumps(output.send(owner,data,voice)).encode()
        except ValueError:
            self.close_connection=True
            self.send_error(400)
            return
        except BlockingIOError:
            self.send_error(409)
            return
        except OSError as exc:
            self.send_error(503,str(exc))
            return
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    def log_request(self,code='-',size='-'):
        if self.command!='POST':super().log_request(code,size)
