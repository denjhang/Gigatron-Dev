"""Link compressed US score commands and shared envelopes, without playback traces."""

# $400E low nibble -> 15-bit GT phase step, fitted by tests/contra-noise.py.
# A noise period clocks the NES shift register, not a pitched oscillator.
NOISE_STEPS=(3535,3527,3204,3190,3182,3166,2876,2866,
             2670,2642,348,238,152,113,58,26)

SONGS={0x26:'TITLE',0x2a:'JUNGLE',0x46:'CLEAR',0x4e:'OVER'}
EFFECTS={0x0a:'SHOT',0x19:'KILL',0x52:'DEATH',0x54:'PAUSE',0x24:'BLAST',
         0x25:'INTRO',3:'LAND',0x1f:'POWER',0x0c:'MACHINE',0x12:'SPREAD'}


def read_tracks(b,heads,shared=False):
    commands={}
    for i,pc in enumerate(heads):
        if shared:
            # A cartridge $FD call uses one return address. Inline it
            # before phrase packing so runtime phrases never nest.
            heads[i]=len(commands)
            lookup={}
            loops=[]
            resume=None
            while True:
                key=(pc,resume)
                if key in lookup:raise ValueError('unterminated track')
                lookup[key]=len(commands)
                if b[pc]==253:
                    assert resume is None
                    resume=pc+3
                    pc=int.from_bytes(b[pc+1:pc+3],'little')
                    continue
                if b[pc]==255 and resume is not None:
                    pc,resume=resume,None
                    continue
                c=b[pc]
                size=operand_size(b,pc,i)
                if c==254:loops.append((len(commands),(int.from_bytes(b[pc+2:pc+4],'little'),resume)))
                commands[len(commands)]=b[pc:pc+size]
                if c==255 or (c==254 and b[pc+1]==255):break
                pc+=size
            for n,key in loops:
                commands[n]=commands[n][:2]+lookup[key].to_bytes(2,'little')
            continue
        while pc not in commands:
            c=b[pc]
            size=operand_size(b,pc,i)
            commands[pc]=b[pc:pc+size]
            if c==255 or (c==254 and b[pc+1]==255):break
            pc+=size
    return dict(sorted(commands.items()))


def operand_size(b,pc,i):
    c=b[pc]
    if c==254:return 4
    if c==235:return 2 if b[pc+1]==255 else 3
    if c==236:return 2
    if c>>4==13:return (4,4,2,1)[i%4]
    if c>=240 and c!=255:raise ValueError(hex(c))
    return 1


def pack_tracks(commands,heads):
    # Replace frequent command runs with single-byte phrase calls. Keep
    # all entry points and repeat targets at command boundaries.
    code=list(commands.items())
    targets=set(heads)
    for _,cmd in code:
        if cmd[0]==254:targets.add(int.from_bytes(cmd[2:],'little'))
    phrases=[]
    for tag in range(240,254):
        runs={}
        for i in range(len(code)):
            key=()
            for j in range(i,min(i+40,len(code))):
                pc,cmd=code[j]
                if cmd[0]>=240 or (j>i and pc in targets):break
                key+=(cmd,)
                positions=runs.setdefault(key,[])
                if not positions or positions[-1]+len(key)<=i:positions.append(i)
        def savings(key):
            size=sum(map(len,key))
            return (size-1)*len(runs[key])-size-3
        key=max(runs,key=savings)
        if savings(key)<=0:break
        phrases.append(b''.join(key)+bytes([255]))
        for i in reversed(runs[key]):
            code[i:i+len(key)]=[(code[i][0],bytes([tag]))]
    pos={}
    stream=bytearray()
    for pc,cmd in code:
        pos[pc]=len(stream)
        stream.extend(cmd)
    for pc,cmd in code:
        if cmd[0]==254:
            dest=pos[int.from_bytes(cmd[2:],'little')]
            stream[pos[pc]+2:pos[pc]+4]=dest.to_bytes(2,'little')
    entries=[]
    for phrase in phrases:
        entries.append(len(stream))
        stream.extend(phrase)
    return stream,[pos[pc] for pc in heads],entries


def compile_music(rom,array,songs=None,overlay_song=None,gains=None,*,fortress=False):
    # Index bank 1 by the original CPU addresses.
    b=bytes(0x8000)+rom[0x4010:0x8010]
    def word(i):return b[i]+256*b[i+1]
    def entry(code):return word(0x88e9+3*code)
    def emit(name,data,ctype='byte'):
        if gains is not None and name in ('pulseGain','volume'):
            gains[name]=list(data)
            return
        out.append(f'const {ctype} {name}[]='+array(data)+';')

    out=[]
    heads=[]
    for code,name in (songs or SONGS).items():
        out.append(f'#define SONG_{name} {len(heads)//4+1}')
        heads.extend(entry(code+i) for i in range(4))
    commands=read_tracks(b,heads,shared=songs is not None)
    # D0..DF has three operands only on pulse lanes. Replace sparse
    # instrument IDs with compact indexes into the common envelope pool.
    env=bytearray([255])
    indexes=[]
    # A bonus song can borrow the envelope slots of inactive songs.
    # The stage card installs its suffix before any notes are decoded.
    split=None
    if overlay_song is not None:
        assert list(songs)[-1]==overlay_song
        split=heads[-4]
        extra=bytearray()
    for pc,cmd in commands.items():
        if cmd[0]>>4!=13 or len(cmd)!=4:continue
        # Only pulse instruments have three operands. The vCPU owns
        # length timing, so reserve the NES length-halt bit for the
        # mixer's invalid duty cache. Preserve duty and envelope flags.
        cmd=commands[pc]=bytes((cmd[0],cmd[1]&~0x20))+cmd[2:]
        if cmd[2]>=128:continue
        addr=word(0x8001+2*cmd[2])
        run=b[addr:b.index(255,addr)+1]
        assert max(run[:-1])<16
        if split is not None and pc>=split:
            if run not in extra:extra.extend(run)
            start=1+extra.index(run)
        else:
            if run not in env:env.extend(run)
            start=env.index(run)
        if start not in indexes:indexes.append(start)
        commands[pc]=cmd[:2]+bytes([indexes.index(start),cmd[3]])
    assert len(env)<=256
    score,heads,phrases=pack_tracks(commands,heads)
    emit('score',score)
    for name,offsets in [('song_heads',heads),('phrases',phrases)]:
        pointers=['score+'+str(i) for i in offsets]
        if name=='song_heads':
            out.append(f'#define SONG_STOP {len(pointers)//4+1}')
            pointers+=['0']*4
        out.append(f'const byte *{name}[]='+array(pointers)+';')
    if split is not None:
        assert 0<len(extra)<len(env)
        out.append('byte envdata[]='+array(env)+';')
        emit('snowEnv',extra)
        emit('normalEnv',env[1:1+len(extra)])
    else:emit('envdata',env)
    emit('envindex',indexes)
    # Like the PT3 renderer, reserve a physical table per carrier. Map
    # the eight steps of each NES duty sequence to eight GT samples each.
    emit('duties',[63*int(x) for seq in ('01000000','01100000','01111000','10011111') for x in seq])
    # Keep the ROM noise table in slot zero. Each drum step encodes
    # noise period (high nibble) and gain (low nibble), zero ends a hit.
    kit=bytearray([0])
    data={2:bytes([0x36,0x11]),
          0x5a:bytes([0x1e,0x25]),
          0x5b:bytes([0x5f,0x6e,0x7b,0x89,0x87,0x95,0xa4,0xa3,0xb2])}
    instruments=[]
    for code in b[0x82cd:0x82d5]:
        if code not in data:
            instruments.append(0)
            continue
        run=data[code]+bytes([0])
        if run not in kit:kit.extend(run)
        instruments.append(kit.index(run))
    emit('drumkit',instruments)
    emit('kitdata',kit)
    # GT pitches are derived once per semitone, never once per frame.
    def timer_key(note,triangle=False,flat=False):
        shift,n=divmod(note-(13 if triangle else 25),12)
        if shift<0:
            hz=440*2**((note+11-69)/12)
        else:
            timer=(word(0x86d5+n*2)>>shift)+flat
            hz=1789773/((32 if triangle else 16)*(timer+1))
        k=round(hz*32768/7812.5)
        return (k&127)+((k>>7)<<8)
    keys=[0]+[timer_key(n) for n in range(1,96)]
    for k in NOISE_STEPS:
        keys.append((k&127)+((k>>7)<<8))
    keys.append(0)  # reserved index before detuned pitches
    # Use compact ranges for the notes present in these four songs.
    # $E8 adds one to the NES pulse timer. Triangle rounds its timer
    # separately, before dividing the oscillator frequency by two.
    keys.extend(timer_key(n,flat=True) for n in range(37,76))
    keys.extend(timer_key(n,triangle=True) for n in range(27,64))
    # Build reusable pitch scales from NES pulse timers. One GT pitch
    # per frame, sampled before the final half-frame sweep clock.
    scales=[0]
    def sweep_scale(timer,length,sweep,attack):
        assert sweep in (0,0x81,0x82,0x83,0x8b,0x8e)
        shift=sweep&7
        def target(t):
            if not shift:return t
            return t-1-(t>>shift) if sweep&8 else t+(t>>shift)
        scale=[]
        for i in range(length):
            for _ in range((0 if attack else 1) if not i else 2):
                if timer>=8 and target(timer)<2048:timer=target(timer)
            k=round(1789773*32768/(16*(timer+1)*7812.5))
            if timer<8 or target(timer)>=2048 or k>=16384:k=0
            scale.append((k&127)+((k>>7)<<8))
        # Index zero releases the carrier to music. A muted FX step
        # still owns the carrier, including on sweep overflow.
        for i in range(1,len(scales)):
            if scales[i:i+length]==scale:return i
        start=len(scales)
        scales.extend(scale)
        return start

    # APU envelope $82 on PAUSE. Four quarter-frame clocks per tick.
    # The first video frame has one fewer clock before the sample.
    emit('fxenv',[15-(4*t+phase)//3 for phase in (1,0) for t in (4,3,2,1)])
    # PT3's 127 - gain convention. With all other voices muted the
    # 4-bit output sees 4*63 = 252 at rest. The first audible step is
    # 239, so map nonzero NES pulse levels to 13..63 on the DAC curve.
    def pulse(v):return v/(8128+100*v)
    gain=[13+round(50*(pulse(v)-pulse(1))/(pulse(15)-pulse(1))) for v in range(1,16)]
    # Reserve headroom for bass in the two music pulses only. Keep
    # non-zero envelopes above the first audible isolated DAC step.
    emit('volume',[127]+[127-g for g in gain])
    emit('pulseGain',[127]+[127-max(13,round(g*0.82)) for g in gain])

    # Translate low commands into duration/instrument + note tokens. Identical
    # notes share their pitch/volume pair. Preserve repeats as backreferences.
    fx=bytearray([0])
    runs={}
    # Command 0 ends an effect. A rest needs its own nonzero token
    # so the next note and repeat command remain reachable.
    tones=[None]
    def effect(addr,noise):
        if addr in runs:return runs[addr]
        start=runs[addr]=len(fx)
        pcs={}
        config=sweep=0
        attack=True
        repeated=False
        for _ in range(256):
            pcs[addr]=len(fx)
            c=b[addr];addr+=1
            if c==255:
                fx.append(0)
                return start
            if c==254:
                target=word(addr+1)
                # MACHINE's second opening burst starts with an active
                # sweep divider. Re-encode that short repeat once.
                if not noise and target==entry(0x0c):
                    assert b[addr]==2
                    if not repeated:
                        repeated=True
                        addr=target
                        continue
                else:fx.extend((254,b[addr],len(fx)-pcs[target]))
                addr+=3
            elif c==253:raise ValueError(('Unexpected effect call',hex(addr)))
            elif c>>4==2:
                length=c&15
                if not length:length=b[addr];addr+=1
                config=b[addr];addr+=1
                fx.extend((255,length))
            elif c==16:
                sweep=b[addr];addr+=1
            else:
                if c==248:c=b[addr];addr+=1
                timer=(c&15)*256+b[addr];addr+=1
                vol=c>>4 if config&16 else 15
                if noise:
                    assert config&16 or config==0x0f and length==1
                    pitch=96+(timer&15)
                else:
                    if not config&16:
                        assert config==0x82 and length==5
                        vol|=0x30 if attack else 0x20
                    pitch=sweep_scale(timer,length,sweep,attack)
                    attack=False
                item=(pitch,vol if noise else vol|(config&192))
                if item not in tones:tones.append(item)
                fx.append(tones.index(item))
        raise ValueError('Unterminated effect')
    starts=[]
    sounds=EFFECTS if songs is None else {**EFFECTS,0x14:'PLATE',0x16:'METAL'}
    if fortress:sounds={**EFFECTS,0x16:'METAL'}
    for code,name in sounds.items():
        out.append(f'#define FX_{name} {len(starts)//2+1}')
        slots=[0,0]
        for k in range(code,code+1+(b[0x88e8+3*code]>>3)):
            slot=b[0x88e8+3*k]&7
            if slot in (4,5):slots[slot-4]=effect(entry(k),slot==5)
        starts.extend('effects+'+str(i) for i in slots)
    assert len(scales)<=256,len(scales)
    emit('fxkeys',scales,'unsigned')
    assert len(keys)<=256
    emit('tonekeys',keys,'unsigned')
    assert len(tones)<254
    emit('effects',fx)
    out.append('const byte *intro_noise=effects+'+str(runs[entry(0x25)])+';')
    out.append('const byte *fx_heads[]='+array(starts)+';')
    tones[0]=(0,0)
    emit('fxnotes',[p+256*v for p,v in tones],'unsigned')
    print('Packed score incl. phrase pointers',len(score)+2*len(phrases),'envelopes',len(env),'kit',len(kit),'effects',len(fx),'shared notes',len(tones))
    return '\n'.join(out)+'\n'
