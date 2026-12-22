"""PSG decompilation of bank 7, translated by function for comparison with sms.Driver."""
from struct import unpack_from

def word(m,p):
    return unpack_from('<H',m,p)[0]

def signed(v):
    return (v^128)-128

def tracks(rom,n):
    m=bytes(0x8000)+rom[0x1c000:]
    p=word(m,0x8cf8+n*2)
    for i in range(m[p]&127):
        p+=3 if not i and m[p]&128 else 1
        slot=m[p]
        if m[p+1]:
            yield slot,Voice(m,m[p+1:p+10])
            p+=9
        else:p+=1

def envelope(m,base,index,held):
    # $85bc: sustain, backward repeat, full repeat and release gates
    value=m[base+index]
    if value==128 or value==131 and held:index-=1
    if value==129 or value==132 and held:index-=m[base+index+1]
    if value==130:index=0
    if value in (131,132) and not held:index+=value-130
    return m[base+index],(index+1)&255

class Voice:
    def __init__(self,m,header):
        self.m=m
        self.s=bytearray(header)+bytearray(29)
        self.s[14]=self.s[15]=1
        self.s[30]=4
        self.ops=set()

    def note(self):
        # IX offsets follow the driver's 38-byte track structure.
        m,s=self.m,self.s
        p=word(s,7)
        for _ in range(256):
            op=m[p]
            if op<128 or op>=176:break
            self.ops.add(op)
            a=m[p+1]
            p+=2
            if op==128:p=word(m,p-1)
            elif op in (129,157):
                s[a]=(s[a]+(1 if op==157 else -1))&255
                target=m[p] if op==157 else 0
                p+=int(op==157)
                p=word(m,p) if s[a]!=target else p+2
            elif op in (130,134):
                s[0]=0
                return
            elif op==131:s[3]=a
            elif op in (132,137):s[4]=(s[4]+a)&255 if a else 0
            elif op==135:s[1]=a
            elif op==136:s[2]=a
            elif op==138:s[1]=max(0,min(15,s[1]+signed(a)))
            elif op==139:self.request=a # dispatch secondary FX from the score
            elif op==141:s[a]=m[p];p+=1
            elif op in (142,143):s[30]=a
            elif op==144:s[0]=a
            elif op==145:pass  # host notification
            elif op in (146,158):
                i=(s[16]-int(op==146))&255
                s[4]=(s[4]+m[word(m,p-1)+i])&255
                p+=1
            elif op==147:
                s[26]=a&15
                s[24]=m[p];p+=1
                s[25]=0
                s[11]=(s[11]&0xdd)|(32 if s[24] else 0)
            elif op==148:
                s[11]=(s[11]&63)|((a&128)>>1)
                if a&127:s[31]=a&127;s[11]|=128
            elif op==149:p=p+1 if s[11]&2 else word(m,p-1)
            elif op==150:
                s[11]=(s[11]&254)|int(bool(a))
                if a:s[20]=a;s[21]=128
            elif op==151:
                s[34:36]=m[p-1:p+1];p+=1
                s[0]=(s[0]&251)|(4 if s[35] else 0)
            elif op in (152,154,155):s[6]=a
            elif op==153:s[0]^=16;p-=1
            elif op==156:s[a]=0
            elif op==159:s[29]=a
            elif op==160:p=word(m,p-1)
            elif op in (161,162):pass
            elif op==163:p-=1
            elif op==164:p+=1
            else:raise ValueError(hex(op),hex(p-2))
        else:raise ValueError('nonterminating score')
        prev=s[19]
        if m[p]<128:s[19]=m[p];p+=1
        tone=s[19]
        if tone:
            if s[0]&11==10:s[30]=tone
            else:tone=word(m,0x89e8+((tone+s[4]-1)*2&255))
        s[22:24]=tone.to_bytes(2,'little')
        if m[p]>=224:
            s[18]=m[p+1] if m[p]==224 else m[0x8b29+m[p]-225]
            p+=2 if m[p]==224 else 1
        s[14]=s[18]
        s[15]=s[5]
        s[13]=s[33]=0
        if not (prev and s[0]&16):s[32]=0;s[11]|=4
        s[12]&=253
        if s[0]&4:
            q=word(s,34)
            if not m[q]:q=word(m,q+1)
            a=m[q];q+=1
            if a&128:s[2]=m[q];q+=1
            s[34:36]=q.to_bytes(2,'little')
            s[30]=a
            s[0]=(s[0]&252)|(a>>5&3)
        s[7:9]=p.to_bytes(2,'little')

    def tick(self):
        s,m=self.s,self.m
        if not s[0]:return None
        new=False
        if s[11]&1:
            acc=s[21]+s[20]
            s[21]=acc&255
            advance=acc>=256
        else:advance=True
        if advance:
            s[15]=(s[15]-1)&255
            if not s[15]:
                s[15]=s[5]
                gate=s[29]
                if gate and (s[13]>=gate-128 if gate&128 else s[13]+gate>=s[14]):
                    s[11]&=251
                s[13]=(s[13]+1)&255
                if s[13]==s[14]:
                    self.note()
                    if not s[0]:return None
                    new=True
        gain=s[1]
        if s[2]:
            level,s[32]=envelope(m,word(m,0x8b84+s[2]*2),s[32],s[11]&4)
            gain=max(0,gain+level-15)
        pitch=word(s,22)
        if s[3]&63:
            delta,s[33]=envelope(m,word(m,0x8b46+(s[3]&63)*2),s[33],s[11]&4)
            delta=signed(delta)
            if s[3]&128:delta=-delta
            if pitch:pitch=(pitch-delta)&65535
        if s[11]&128:
            amount=s[31]
            up=s[11]&64
            if amount>=64:
                if new:s[27]=(s[19]+s[4])&255 if s[19] else 0
                elif s[27]:
                    key=s[27]+(amount-64)*(1 if up else -1)
                    s[27]=key if 25<=key<=120 else 0
                    pitch=word(m,0x89e6+2*key) if s[27] else 0
            else:
                pitch+=(pitch>>amount)*(-1 if up else 1)
                if not 0<=pitch<1024:pitch=0
        s[22:24]=pitch.to_bytes(2,'little')
        if s[11]&32:
            n=s[24]+s[25];s[25]=n&255
            if n>=256:
                if s[1]==s[26]:s[11]|=2
                else:s[1]=(s[1]-1)&255;s[11]&=253
        return new,s[6],pitch&1023,gain if pitch else 0,s[30]&7,s[0]
