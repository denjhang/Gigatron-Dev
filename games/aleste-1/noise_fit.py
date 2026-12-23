"""P9 nine-band search using the SMS 16-bit white noise shift register."""
import numpy as np

def bands(x):
    v=np.abs(np.fft.rfft((x-x.mean(-1,keepdims=True))*np.hanning(512),axis=-1))[...,2:64]**2
    v/=np.maximum(1e-25,v.sum(-1,keepdims=True))
    return np.add.reduceat(v,[0,2,5,9,14,22,31,43,53],axis=-1),v.max(-1)

def fit():
    table=[22,30,7,45,63,4,6,20,25,16,46,28,10,19,27,26,52,1,15,54,21,24,12,44,51,56,2,50,32,31,47,60,55,18,29,42,13,38,23,33,62,35,40,9,59,37,8,41,57,53,49,11,39,3,58,36,17,48,14,0,34,61,5,43]
    w=np.where(np.array(table)>=32,1.,-1.)
    phase=np.random.default_rng(150).integers(0,32768,(64,1))
    masks=np.arange(64)[:,None]
    bits=[]
    sr=32768
    for _ in range(18000):
        bits.append(sr&1)
        sr=(sr>>1)|(((sr^(sr>>3))&1)<<15)
    target=[]
    for div in [16,32,64,96,128,192,256,384,512,768,1024]:
        indices=np.arange(512*128)*3579545/(32*div*31250)
        target.append(bands(np.array(bits)[indices.astype(int)].reshape(-1,512))[0].mean(0))
    keys=np.arange(5,4000)
    scores=[]
    for k in np.array_split(keys,100):
        index=(k[:,None,None]*np.arange(128)+phase)>>9
        power,peak=bands(np.repeat(w[(index&63)^masks],4,axis=-1))
        diff=np.abs(power.mean(1)[:,None]-target).sum(-1)
        scores.append(diff+np.percentile(peak,95,axis=1)[:,None]*0.38)
    costs=np.concatenate(scores)
    costs[32768//np.gcd(32768,keys)<=132]=np.inf
    # Compare continuous 60 Hz changes too. A good per-frame average can
    # conceal a whistle if adjacent XOR masks keep the same strong line.
    strides=np.arange(1,64,2)
    t=np.arange(64*130)
    mask=((t*4//521)*strides[:,None])&63
    weights=np.hanning(len(t))
    def peak(step):
        seq=w[((t*step>>9)&63)^mask]
        v=np.abs(np.fft.rfft((seq-seq.mean(-1,keepdims=True))*weights))[:,2:]**2
        return v.max(-1)/v.sum(-1)
    chosen=[]
    dividers=np.array([16,32,64,96,128,192,256,384,512,768,1024])
    for i in range(len(target)):
        # Preserve descending rates for slow, tone-following noise.
        valid=keys>0
        if i>=2:
            valid=(keys>=int(5800/dividers[i])) & (keys<int(5800/dividers[i-1]))
        candidates=np.where(valid)[0][costs[valid,i].argsort()[:12]]
        peaks=np.array([peak(keys[k]) for k in candidates])
        chosen.append((candidates,peaks,costs[candidates,i,None]+6*peaks))
    accum=sum(c.min(0)*weight for (_,_,c),weight in zip(chosen,[8,1,5,1,1,1,1,1,1,1,1]))
    win=accum.argmin()
    print('stride',strides[win])
    for old,(idx,peaks,scores) in zip([3700,241,113,77,52,37,27,16,16,16,18],chosen):
        best=scores[:,win].argmin()
        print(old,'->',keys[idx[best]],'peak',round(100*peak(old)[0],3),round(100*peaks[best,win],3))
if __name__=='__main__':fit()
