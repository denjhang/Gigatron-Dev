"""Pack position-independent vCPU7 leaf routines beside the original art."""
from hashlib import sha256

# The unbanked blitters for the three firing poses and smoke stay in mask.s.
# Reclaim the four roll blitters from program RAM for the new drawing policy.
BANKED = (8,9,24,25,16,17,18,65,66,67)


def smoke_boxes(poses,offsets,raw):
    """Bound the final composited change for consecutive distinct poses."""
    def frame(mask):
        layer=[None]*(32*24)
        for i in range(4):
            cel=(mask>>(2*i))&3
            if not cel:continue
            origin=offsets[4*i+cel]
            data=raw[(0,108,120,107)[cel]]
            p=0
            while data[p+2]:
                x,y,n=data[p:p+3]
                x+=origin&255
                y+=origin>>8
                assert x+n<=32 and y<24
                layer[y*32+x:y*32+x+n]=data[p+3:p+3+n]
                p+=3+n
        return layer

    index=[]
    # LDXW wraps a word beginning at byte 255. Use aligned 16-bit records.
    boxes=[0,0,32+(24<<8)]
    previous=0
    for pose in poses:
        if pose!=previous:
            changes=[i for i,(a,b) in enumerate(zip(frame(previous),frame(pose))) if a!=b]
            xs=[i%32 for i in changes]
            x,y=min(xs),min(changes)//32
            # Check the full XOR before use. A slow frame may skip poses.
            delta=previous^pose
            assert delta!=255
            boxes.extend((delta,x+(y<<8),max(xs)+1-x+((max(changes)//32+1-y)<<8)))
            previous=pose
        index.append(2*(len(boxes)-3))
    assert max(index)<256
    return index,boxes


def compile_pose(data):
    # Byte encodings from Core/dev.asm.py for vCPU7. R8 is the destination
    # origin. Only vAC and vT2/vT3 change. There are no calls or stack writes.
    code=bytearray([0xb1,0x8a,0,0])              # MOVIW(literals,T3)
    pixels=bytearray()
    reference=bytearray(64+(i&63) for i in range(1024))
    i=0
    while data[i+2]:
        x,y,n=data[i:i+3]
        assert x+n<=32 and y<32
        row=data[i+3:i+3+n]
        reference[y*32+x:y*32+x+n]=row
        code.extend([0x11,x,y,0x99,0xa0])        # LDWI(offset), ADDW(R8)
        if n==1:code.extend([0x46,row[0]])       # POKEQ
        elif n==2:code.extend([0x35,0x63,row[1],row[0]])  # DOKEI
        else:
            code.extend([0x2b,0x88,0x35,0xcf,n]) # STW(T2), COPYN(n)
            pixels.extend(row)
        i+=3+n
    code.append(0xff)                           # RET
    return code,pixels,sha256(reference).hexdigest()


def pack(title,raw,*,campaign=False):
    # At boot the 48 rightmost columns of the atlas contain no live
    # underlays. Four 40x8 blocks stage the tails of pages F8 through FF.
    # The bridge cache owns only the first 96 columns of those pages.
    if len(title)>0x3900:raise ValueError('Title overlaps the blank page')
    image=bytearray(0x8000)
    image[:len(title)]=title
    pools=[[0x8000+len(title),0xb900]]+[[p+96,p+256] for p in range(0xf800,0x10000,256)]
    def put(address,data):
        image[address-0x8000:address-0x8000+len(data)]=data
    def place(data,kind):
        # Code is page-local. DEEKV must not fetch a run header at X=255.
        if kind=='code' and len(data)>256:raise ValueError('Sprite routine exceeds a page')
        starts=set()
        if kind=='raw':
            j=0
            while j<len(data):
                starts.add(j&255)
                j+=3+data[j+2]
        options=[]
        for i,(a,b) in enumerate(pools):
            p=a
            if kind=='code' and (p&255)+len(data)>256:p=(p+255)&~255
            while ((255-p)&255) in starts:p+=1
            if p+len(data)<=b:options.append((b-a,p,i))
        if not options:raise ValueError(f'No art space for {kind} ({len(data)} bytes)')
        _,p,i=min(options)
        a,b=pools.pop(i)
        if p>a:pools.append([a,p])
        if p+len(data)<b:pools.append([p+len(data),b])
        put(p,data)
        return p
    compiled={i:compile_pose(raw[i]) for i in BANKED if not campaign or i in (8,9,24,25)}
    # The firing strides are dispatched before the art-bank switch in
    # paint(). Use distinct non-pointer tokens for the resident leaves.
    resident={13,14,15} if campaign else set()
    jobs=[('code',i,c) for i,(c,_,_) in compiled.items()]
    jobs+= [('pixels',i,p) for i,(_,p,_) in compiled.items()]
    jobs+= [('raw',i,d) for i,d in raw.items() if i not in compiled and i not in resident]
    # Keep branchless routines within a page and fill their tails with
    # literals or small masks. The static title occupies the prefix.
    loc={}
    for kind,i,d in sorted(jobs,key=lambda job:(job[0]!='code',-len(job[2]))):
        loc[kind,i]=place(d,kind)
    meta={}
    for i,(c,_,digest) in compiled.items():
        start=loc['code',i]
        put(start+2,loc['pixels',i].to_bytes(2,'big'))
        meta[i]=dict(start=start,end=start+len(c),sha256=digest)
    addresses={i:i if i in resident else loc['code' if i in compiled else 'raw',i] for i in raw}
    print('Free art bytes',sum(b-a for a,b in pools))
    return image[:0x3900],image[0x7800:],addresses,meta
