"""Extract exact intervals from the recovered speaker trace."""
from bisect import bisect
from collections import Counter
import json
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from disk import OUT

def tracks():
    t=json.loads((OUT/'gt-audio.json').read_text())
    s=json.loads((OUT/'music.json').read_text())
    for i,v in enumerate(t['tracks']):
        if 16<=i<37:continue
        d=OUT/v['name']
        e=[time for time, in struct.iter_unpack('<I',(d/'edges.bin').read_bytes())]
        events=[int(l.split()[1]) for l in (d/'trace.txt').read_text().splitlines() if l.startswith('event')]
        a=s[v['name']]['events']
        result=[]
        for k,ev in enumerate(a):
            start=bisect(e,events[k])
            end=bisect(e,events[k+1]) if k+1<len(events) else len(e)
            if start==end:continue
            result.append((e[start],tuple(y-x for x,y in zip(e[start:end],e[start+1:end])),ev['bytes']))
        yield i,v,e,result

def sequences():
    seen=[]
    for i,v,e,notes in tracks():
        for t,d,meta in notes:
            if not any(d==s[:len(d)] for s in seen):
                seen=[s for s in seen if s!=d[:len(s)]]
                seen.append(d)
    return seen

BASE=0xd000
STEP=16368

def words(*values):
    return b''.join(struct.pack('<H',v&65535) for v in values)


def encode():
    seq=sequences()
    changes=[[(s[j]-s[j-2],s[j+1]-s[j-1] if j+1<len(s) else 0)
              for j in range(2,len(s),2)] for s in seq]
    leaves=sorted(set(delta for row in changes for delta in row))
    assert len(leaves)<=128
    stream=[bytes(leaves.index(d) for d in row) for row in changes]
    # A token expands to two earlier tokens. Each leaf changes a pair
    # of successive speaker intervals in units of 1/125 Apple cycle.
    data=bytearray(1024)
    for j,(a,b) in enumerate(leaves):
        data[j*4:j*4+4]=words(125*a,125*b)
    for tok in range(128,256):
        ab,count=Counter(row[j:j+2] for row in stream for j in range(len(row)-1)).most_common(1)[0]
        data[512+2*tok:514+2*tok]=ab
        stream=[row.replace(ab,bytes([tok])) for row in stream]
    addrs=[]
    for row,d in zip(stream,seq):
        if len(data)&1:data.append(0)
        addrs.append(BASE+len(data))
        data+=words(*divmod(d[0]*125,STEP),*divmod(d[1]*125,STEP))+row
    if len(data)&1:data.append(0)
    ptrs={}
    preload={}
    original=bytearray(data)
    def destination(index):
        if index<120:return (8+index)*256+160
        assert index<180,index
        return (68+index-120)*256

    for i,v,edges,notes in tracks():
        ptrs[i]=BASE+len(data)
        prev=0
        selected={}
        for t,d,meta in notes:
            if sum(d)>len(d)*1130:continue
            j=next(k for k,s in enumerate(seq) if d==s[:len(d)])
            selected[j]=max(selected.get(j,0),len(d))
        used=0
        preload[i]=[]
        dest={}
        for j,length in selected.items():
            dest[j]=destination(used)
            preload[i].extend((addrs[j],length,dest[j]))
            used+=(length+31)//32
        assert used<=180
        if used>120:print('cache',i,used)

        for t,d,meta in notes:
            j=next(k for k,s in enumerate(seq) if d==s[:len(d)])
            data+=words(dest.get(j,addrs[j]),len(d),*divmod((t-prev)*125,STEP))
            original+=words(addrs[j],len(d),*divmod((t-prev)*125,STEP))
            prev=t+sum(d)
        # Finish the last partially filled DAC slot at its measured level.
        pcm=(OUT/v['name']/'gt.pcm').read_bytes()
        data+=words(0,len(pcm)%65536,(len(pcm)-1)*4%256,pcm[-1])
        data+=words(*divmod((v['cycles']-prev)*125,STEP))
        original+=data[-12:]
        check(original,ptrs[i],edges)
    print('music bytes',len(data),'sequences',len(seq),'delta types',len(leaves))
    return data,ptrs,preload

def check(data,p,edges):
    out=[]
    time=0
    p-=BASE
    while True:
        r,n,q,u=struct.unpack_from('<4H',data,p)
        if not r:break
        p+=8
        r-=BASE
        time+=q*STEP+u
        out.append(time)
        a,b,c,d=struct.unpack_from('<4H',data,r)
        r+=8
        intervals=[a*STEP+b,c*STEP+d]
        todo=[]
        for j in range(n):
            if j and not j%2:
                if not todo:
                    todo.append(data[r]);r+=1
                t=todo.pop()
                while t>=128:
                    t,s=data[512+2*t:514+2*t]
                    todo.append(s)
                da,db=struct.unpack_from('<hh',data,t*4)
                intervals[0]+=da
                intervals[1]+=db
            time+=intervals[j&1]
            out.append(time)
    assert out==[e*125 for e in edges]

if __name__=='__main__':
    encode()
