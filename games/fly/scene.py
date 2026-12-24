"""Native Fly chase scene. All projection tables are generated offline."""
import math
import random
from art import hud, spans, PALETTE, label
from v7 import put, word

# 256-byte pages. 160-dot view pans across columns 0..191.
HORIZON=39
BASE=32
FRONT=88
HUD=232
NEAR=200
NEXT=0xf000
LUT=0xf100
JET=0xf200
CAMERA=40
FOCAL=80
PHASES=64


def landscape():
    rng=random.Random(1089)
    p=[bytearray(256) for _ in range(120)]
    # Blue sky, cumulus banks, a low sun and receding volcanic silhouettes.
    for y in range(8,40):
        for x in range(196):
            c=53 if y<18 else 57 if y<29 else 62
            if y==17 and x%4==0 or y==28 and x%5==0:c+=4 if y==17 else 5
            d=math.hypot(x-123,y-26)
            if d<9:c=47 if y>29 else 31 if y>26 else 63
            p[y][x]=c
    def ellipse(cx,cy,w,h,c):
        for y in range(max(8,cy-h),min(120,cy+h+1)):
            for x in range(max(0,cx-w),min(196,cx+w+1)):
                if ((x-cx)/w)**2+((y-cy)/h)**2<=1:p[y][x]=c
    for x,y,s in [(30,17,6),(65,25,3),(162,18,5),(93,14,2),(143,28,2)]:
        ellipse(x,y,s*4,max(1,s//2),62)
        for dx in [-2,-1,0,1]:
            ellipse(x+dx*s,y-1,s+3,max(1,s-abs(dx)*2),63)
    for x in range(196):
        ridge=35+round(2*math.cos(x*.18)+1.5*math.sin(.33*x)+rng.random())
        for y in range(ridge,40):p[y][x]=41 if y>ridge+2 else 42
        for y in range(40,120):
            d=y-HORIZON
            u=x-100
            c=57 if d<4 else 53 if d<10 else 36
            if (abs(u)+3*d)%37==1 and rng.random()<.6:c=53
            if abs(x-123)<(3+d*.13) and rng.random()<.21:c=rng.choice([53,57,62,31])
            if abs(u)>d*1.17+10:c=53 if abs(u)<d*1.6+14 else 57
            if rng.random()<.036:c=rng.choice([53,57,62])
            if abs(abs(u)-d*.92)<max(.75,d*.035):c=57 if d%5 else 62
            p[y][x]=c
    # Steep shores, shoals and headlands on both sides of the flight lane.
    for side in (0,1):
        for u in range(92):
            x=195-u if side else u
            tip=77 if side else 85
            if u>=tip:continue
            b=41+round((tip-u)**1.23*.22+.9*math.sin(u*.34))
            t=round(37-17*math.exp(-((u-32-side*10)/14)**2)-6*math.exp(-((u-62)/8)**2)+
                    1.8*math.sin(u*.52)+rng.uniform(-1,1))
            for y in range(t,b+7):
                if y>b+2:c=57 if rng.random()<.85 else 62
                elif y>b:c=63 if y==b+1 else 62
                elif y>b-3:c=31 if y==b else 47
                elif y<t+3:c=13 if x%5 else 9
                elif y<b-9 and abs(u-35-side*10)<21:
                    c=[21,42,25,21,21,42][((x+y//3)//4)%6]
                else:c=rng.choice([4,8,8,9,9,13]) if y<t+7 else rng.choice([4,8,8,9])
                p[y][x]=c
        for k in range(18):
            u=rng.randrange(10,69)
            x=195-u if side else u
            y=39+int((tip-u)**1.23*.22)-rng.randrange(3,7)
            h=rng.randrange(3,8)
            for j in range(h):p[y-j][x+j//4]=6
            ellipse(x+1,y-h,3,1,4);ellipse(x-1,y-h-1,2,1,9)
    return p


def chase_jet(vox,bank,exhaust):
    # Rotate the solid model about its nose-to-tail axis, then pitch the
    # tracking camera down 12 degrees and project each voxel with its own Z.
    a=math.radians(bank)
    ca,sa=math.cos(a),math.sin(a)
    cam=math.radians(12)
    cc,sc=math.cos(cam),math.sin(cam)
    body={}
    def project(x,z,h):
        u=x*ca+h*sa
        v=h*ca-x*sa
        depth=115+z*cc+v*sc
        scale=112/depth
        return (round(scale*u),round(-scale*(v*cc+z*sc)),depth)
    # A 2x2 coverage sample prevents holes on the rotated wing edges.
    for i,c in enumerate(vox):
        if not c:continue
        x=i%34-16.5; z=22.5-(i//34)%46; h=i//(34*46)-5
        for xx in (-.32,.32):
            for hh in (-.32,.32):
                u,v,d=project(x+xx,z,h+hh)
                if (u,v) not in body or d<body[u,v][0]:
                    col=PALETTE[c]
                    if c in (4,5,6,7,8) and h>0:col=63 if c>5 else 42
                    body[u,v]=(d,col)
    pix={(x+u,y+v):0 for x,y in body for u,v in [(0,1),(0,-1),(-1,0),(1,0)]}
    pix.update({k:c for k,(_,c) in body.items()})
    for sign in (-1,1):
        x,y,_=project(sign*2.15,-21,-1)
        exhaust.extend(word(x+256*(y+2)))
        for j,colour in enumerate([3,7,31,63,11,7]):
            for i in range(-1,2):
                if j<4 or not i:pix[x+i,y+j]=colour if not i else 7
    return pix


def floor_map(p):
    # Perspective stripe phase is world distance, not screen Y.
    # Every pair has a sunlit and a dark version at the same projected width.
    for i in range(16):
        y=88+2*i
        for bright in range(2):
            row=bytearray(p[y][:192])
            d=y-HORIZON
            for x in range(192):
                r=abs(x-100)
                if bright and row[x]==36 and (x*3+i*7)%41<9:row[x]=53
                if abs(r-d*.92)<d*.045:row[x]=63 if bright else 57
                if abs(r-d*.92)<d*.028:row[x]=31 if bright else 36
                if abs(r-d*1.32)<2 and bright:row[x]=62
                if r<=d*.024:row[x]=62 if bright else 36
            put((NEAR+2*i+bright)*256,row)
    for phase in range(PHASES):
        data=bytearray()
        for i in range(16):
            z=FOCAL*27/(88+2*i-HORIZON)
            page=NEAR+2*i+int((z+phase)%8<3)
            data.extend([page,0,page,0])
        # Spare rightmost 64 bytes of pages 88..151. Camera never
        # exposes them in these two buffers (max X offset 32).
        put((FRONT+phase)*256+192,data)


def generate(vox, pack):
    p=landscape()
    for y in range(8,88):
        put(y*256,p[y][:192])
    floor_map(p)
    panel=hud()
    for line in panel:line[20:45]=bytes([16])*25
    label(panel,22,1,'HITS',61)
    for y,row in enumerate(panel):
        put((HUD+y)*256,row)
    put(0x100,bytes(b for y in range(120) for b in (HUD+y if y<8 else y if y<88 else NEAR,0)))
    # Scale q=round(16*f/z). One lookup per camera-space axis. q=32
    # uses the final signed table at page 183.
    put(0xfc00,bytes(min(32,round(16*FOCAL/max(z,1))) for z in range(256)))
    for q in range(1,33):
        put((151+q)*256+192,bytes(round(q*u/16)&255 for u in range(-32,32)))
    # Convert steering input into lateral camera movement. The plane is
    # at z=40. It travels faster across the lane than its tracking camera.
    for i in range(33):
        cam=round((i-16)/2)
        put(0xf120+i*2,[20+cam,100+cam+(i-16)*2])
    # q-dependent target sprite and sight tolerance.
    for q in range(1,33):
        tier=max(0,min(4,(q-5)//6))
        put(0xf180+2*q,[2*tier,3+tier])
    for i in range(2):
        # Prepacked source for sky and banked middle rows with 5 spare rows.
        for j in range(3):
            data=bytearray()
            for y in range(4+j*28,4+(j+1)*28):
                data.extend([max(y,8) if y<32 else y+56*(i+1),0])
            put((26+3*i+j)*256+192,data)
    # Four pairs of runway lights on the water. Opposite lines converge.
    for phase in range(64):
        dots=bytearray()
        for i in range(4):
            z=48+((63-phase+16*i)%64)
            for sign in (-1,1):
                dx=round(sign*FOCAL*25/z)
                y=HORIZON-BASE+round(FOCAL*27/z)
                dots.extend(word(256*y+98+dx))
        put((32+phase//4)*256+192+16*(phase%4),dots)
    # Pairs of pylons recede to world z=112. Signed x and projected top
    # fit in one word, then a run height and the base colour.
    for phase in range(64):
        z=112-phase
        dx=round(FOCAL*39/z)
        sy=HORIZON-BASE+round(FOCAL*18/z)
        h=round(FOCAL*27/z)-(sy-HORIZON+BASE)
        for side,sign in enumerate([-1,1]):
            data=[99+dx*sign,sy,h,7 if side==0 else 31]
            put((54+phase//8)*256+192+8*(phase%8)+side*4,data)
    # Enemy flight paths are a function of distance, rather than time.
    for i in range(4):
        # Flight paths are defined in world space. Sample every 4 units.
        path=bytearray()
        for j in range(64):
            z=4*j
            path.append(32+round(16*math.sin((z-48)/61+i*math.pi/2)))
        put((48+i)*256+192,path)
    put(0xf114,bytes([10,13,9,12]))
    for i in range(2):
        put((52+i)*256+192,bytes([37,37,37,16])*5+bytes([61 if not i else 31]*3+[16])*5)
    for x in range(33):
        # The sky moves at half the camera's lateral speed; the near field
        # gains another half, distributed across four perspective bands.
        cam=round((x-16)/2)
        put((62+x//16)*256+192+4*(x%16),[20+round(cam/2),
            (cam-round(cam/2))&255,round(cam/8)&255,0])
    put(NEXT+240,bytes(16))
    # Flare fragments expand from the point of impact.
    for frame in range(1,8):
        for k in range(10):
            a=k*.628
            r=8-frame
            off=round(1.55*r*math.cos(a))+256*round(.92*r*math.sin(a))
            put((184+frame)*256+192+2*k,word(off))
    put(NEXT+232,bytes([230,0,230,0,231,0,231,0]))
    put(0xf170,[1,2,4,8])


    ptr=JET
    for k,b in enumerate([-30,-15,0,15,30]):
        exhaust=bytearray()
        pix=chase_jet(vox,b,exhaust)
        put(0xf1d0+4*k,exhaust)
        assert all(-19<=x<=19 and -9<=y<=15 for x,y in pix)
        data=spans(pix)
        ptr=pack(ptr,data);put(LUT+2*k,word(ptr));ptr+=len(data)
    assert ptr<=0xfc00
    ptr=0xfd00
    for k in range(5):
        p=interceptor(k)
        raw=spans(p)
        ptr=pack(ptr,raw);put(LUT+10+2*k,word(ptr));ptr+=len(raw)
    assert ptr<=0x10000


def interceptor(k):
    # Enemy flying towards the camera. Narrow orange swept wings, a lit
    # canopy, twin fins and a dark underside give a readable frontal aspect.
    w=[3,5,8,11,14][k]
    p={}
    for x in range(-w,w+1):
        u=abs(x)/w
        y=round((u-.55)*k*.65)
        p[x,y]=11 if u<.85 else 63
        p[x,y+1]=2
        if u<.55:
            p[x,y-1]=7
        if u<.25:
            for v in range(-1-k//2,2+k//2):p[x,v]=3 if v<=0 else 1
        if abs(abs(x)-round(.48*w))==0:
            for v in range(-k,0):p[x,v]=7
    p[0,-1]=63;p[0,0]=31
    q={(x+i,y+j):0 for x,y in p for i,j in [(0,1),(0,-1),(1,0),(-1,0)]}
    q.update(p)
    return q
