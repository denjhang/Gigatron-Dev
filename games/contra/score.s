# Six compressed streams, four ROM oscillators, one interrupt per display frame.
# R8 pointer, R9 counter/speed, R10 octave/transpose, R11 repeat/gain,
# R12 envelope id/cursor, R13 pitch/volume, R14 decay/gate, R15 fade ratio/phrase active.
def scope():
    def workspace():
        label('irqzp');space(2)
        label('gameFrame');space(1);label('pad');space(1);label('fireSerial');space(1);label('jumpSerial');space(1);label('okSerial');space(1)

    def install():
        nohop();label('audio_start')
        LDWI('vIRQ_v5');DOKEI('music_irq')
        LDI(255);ST('frameCount')
        label('silence')
        # Loading a stage suspends the tracker, but the video IRQ keeps
        # all four oscillators running. Retire FX and force a fresh mix.
        LDWI('fxReq');POKEQ(0)
        for i in range(4):
            LDWI(0x1fa+256*i);POKEQ(127)
        LDWI(65535);STW('waveCache')
        for i in range(4):STW(v('toneCache')+2*i)
        RET()

    def irq():
        nohop();label('music_irq')
        # Do not borrow vCPU registers until both the active bank and block
        # transfer pointers are safe. Interrupts can land inside paint().
        z=v('irqzp')
        LDI(255);ST('frameCount');ST('soundTimer')
        INC('gameFrame')
        # Permute only the six table-index bits, even on sustained
        # notes or when the main loop catches up multiple music ticks.
        LDWI(0x4fb);PEEK();ADDI(4);ST(z);LDWI(0x4fb);POKEA(z)
        LD('buttonState');XORI(255);STW(z)
        LD('pad')
        if CAMPAIGN:XORW(z);BEQ('.sampled')
        else:XORI(255)
        ANDW(z);ST(z+1);ANDI(64);BEQ('.jump')
        INC('fireSerial')
        label('.jump');LD(z+1);ANDI(128);BEQ('.confirm')
        INC('jumpSerial')
        label('.confirm');LD(z+1);ANDI(144);BEQ('.pad')
        INC('okSerial')
        label('.pad');LD(z);ST('pad')
        label('.sampled')
        LDWI(0x400);LUP(0)

    def audio():
        # Most calls come from within a render or a pad wait. Do not
        # build a C frame when the IRQ clock has not advanced.
        nohop();label('audio')
        LD('lastMusic');XORW('gameFrame');ANDI(255);BEQ('.caught')
        PUSH()
        label('.tick');INC('lastMusic');CALLI('play_tick')
        LD('lastMusic');XORW('gameFrame');ANDI(255);BNE('.tick')
        POP();label('.caught');RET()

    def play():
        nohop();label('play_tick');PUSH()
        LDWI('songReq');PEEK();BEQ('.nosong')
        SUBI(1);LSLW(3);ADDWI('song_heads');STW(R18)
        LDWI('songReq');POKEQ(0)
        LDWI(0x4fb);POKEQ(17*4)
        MOVIW('tracks',T2);MOVQW(0,T3);LDWI(0x0140);FILL()
        MOVIW('fxTracks',T2);MOVQW(0,T3);LDWI(0x0120);FILL()
        MOVIW('tracks',R16);MOVQB(4,R19)
        label('.start')
        DEEKV(R18);DOKE(R16);ADDSV(2,R18);LDW(R16);ADDI(2);POKEQ(1);ADDSV(16,R16);DBNE(R19,'.start')
        label('.nosong')
        LDWI('fxReq');PEEK();BEQ('.nosfx')
        SUBI(1);LSLW(2);ADDWI('fx_heads');STW(R18)
        LDWI('fxReq');POKEQ(0)
        MOVIW(v('fxTracks'),T2);MOVQW(0,T3);LDWI(0x0120);FILL()
        DEEKV(R18);STW(R20);LDWI(v('fxTracks'));DOKEA(R20)
        LDXW(R18,2);STW(R20);LDWI(v('fxTracks')+16);DOKEA(R20)
        label('.nosfx')
        CALLI('tick_lanes');POP();RET()

    def lanes():
        tryhop(88);label('tick_lanes');PUSH()
        LD('muted');_BNE('.fxonly')
        if SUSTAIN:
            LDWI('romPath');PEEK();ANDI(32);BEQ('.legacy')
            MOVQW(v('tracks'),R8);MOVIW('envdata',R9);MOVIW('kitdata',R10)
            MOVIW(0xf800,'sysFn');SYS(36);_BEQ('.fxonly')
            ST(R21)
            for i in range(4):
                LD(R21);ANDI(1<<i);BEQ('.nextrow'+str(i))
                MOVQW(v('tracks')+i*16,R16);MOVQB(i,R17);CALLI('new_row')
                label('.nextrow'+str(i))
            _BRA('.fxonly')
            label('.legacy')
        # Four aligned music records fit in zero page. Only fetch a
        # full record for a new row. Sustains run in place.
        for i in range(6):
            tryhop(115)
            if i==4:label('.fxonly')
            n=str(i)
            skip='.idle'+n
            hold='.hold'+n
            src=v('tracks')+16*i if i<4 else v('fxTracks')+16*(i-4)
            if i<4:
                LDW(src);BEQ(skip);DBNE(src+2,hold)
            else:
                LDWI(src);DEEK();BEQ(skip)
                LDWI(src+2);PEEK();SUBI(1);BGT(hold)
            MOVIW(src,R16);MOVQB(i,R17);CALLI('new_row');BRA(skip)
            label(hold)
            if i>=4:
                ST(R9);LDWI(src+2);POKEA(R9)
                if i==4:
                    # Advance the pitch scale and optional $82 envelope.
                    LDWI(src+10);PEEK();ADDI(1);ST(R10);LDWI(src+10);POKEA(R10)
                    LDWI(src+11);PEEK();ST(R10);ANDI(32);BEQ(skip)
                    LD(R10);ANDI(16);BEQ('.env')
                    LD(R9);ADDI(4);ST(R9)
                    label('.env');LD(R10);ANDI(240);STW(R10)
                    LD(R9);SUBI(1);ADDWI('fxenv');PEEK();ORW(R10);ST(R10)
                    LDWI(src+11);POKEA(R10)
            elif i==2:
                LDSB(src+12);BLT(skip);SUBI(4);BLE('.muteBass')
                ST(src+12);BRA(skip)
                label('.muteBass');MOVQB(0,src+11)
            elif i==3:
                LD(src+9);ADDWI('kitdata');PEEK();BEQ('.quiet')
                INC(src+9);STW(R20);ANDI(15);ST(src+11)
                LD(R20);LSLW(4);STW(R20);LD(R20+1);ADDI(96);ST(src+10);BRA(skip)
                label('.quiet');MOVQW(0,src+10)
            else:
                LD(src+10);BEQ(skip)
                LDSB(src+8);BLT('.fade'+n)
                LD(src+9);ADDWI('envdata');PEEK();XORI(255);BEQ('.sustain'+n)
                XORI(255);ST(src+11);INC(src+9);BRA(skip)
                label('.fade'+n);LD(src+12);BEQ('.sustain'+n)
                DEC(src+12);BRA('.dec'+n)
                label('.sustain'+n)
                LD(src+13);BEQ(skip);STW(R20)
                LD(src+2);ADDI(1);SUBW(R20);BGE(skip)
                label('.dec'+n);LD(src+11);SUBI(1);BLE(skip);ST(src+11)
            label(skip)
        CALLI('mix_osc');POP();RET()

    def row():
        nohop();label('new_row');PUSH()
        MOVW(R16,T3);MOVQW(R8,T2);COPYN(16)
        LD(R17);SUBI(4);BLT('.song')
        CALLI('effect_note');BRA('.mix')
        label('.song');CALLI('music_note')
        label('.mix')
        MOVQW(R8,T3);MOVW(R16,T2);COPYN(16)
        POP();RET()

    def triangle():
        # Rebuild all 64 cells after the effect releases oscillator 3.
        # Two cells per DAC step, mirrored about the centre of the table.
        nohop();label('restore_bass')
        MOVIW(0x701,R11);MOVIW(0x7fd,R10)
        MOVQB(63,R12);MOVQB(16,R17)
        label('.pair')
        LDW(R11);POKEA(R12);ADDI(4);POKEA(R12);ADDI(4);STW(R11)
        LDW(R10);POKEA(R12);SUBI(4);POKEA(R12);SUBI(4);STW(R10)
        LD(R17);ANDI(3);SUBI(1);BNE('.bassStep')
        DEC(R12)
        label('.bassStep');LD(R12);SUBI(4);ST(R12);DBNE(R17,'.pair');RET()

    def output():
        carrier=2 if CAMPAIGN else 0
        tryhop(110);label('mix_osc')
        if TONES:
            LDWI('romPath');PEEK();ANDI(8);BEQ('.regular')
            LD('muted');BNE('.regular')
            if CAMPAIGN:
                # ABI 1 hardwires FX to pulse 1. Use the portable mixer
                # during a takeover and on the first tick back to bass.
                LDWI(v('fxTracks')+10);PEEK();BNE('.regular')
                LD(v('toneCache')+5);ANDI(16);BNE('.regular')
            MOVIW(v('tracks')+256*v('toneCache'),R8)
            MOVIW(v('fxTracks')+10,R9)
            MOVIW('tonekeys',R10);MOVIW('fxkeys',R11)
            MOVIW('pulseGain',R12);MOVIW('volume',R13)
            MOVIW(0xf400,'sysFn');SYS(64);BEQ('.regular');RET()
            label('.regular')
        PUSH()
        for i in range(4):
            tryhop(194)
            src=v('tracks')+16*i
            suffix=str(i)
            if i in (carrier,3):
                fx=v('fxTracks')+(0 if i==carrier else 16)
                LDWI(fx+10);DEEK();STW(R18)
                if i!=2:LD(R18);BEQ('.music'+suffix)
                if i==carrier:
                    if CAMPAIGN:
                        # Sweep overflow has a nonzero effect token but
                        # no physical pitch. Give that tick back to bass.
                        LD(R18);LSLW();LDXW(vAC,'fxkeys');BEQ('.music'+suffix);STW(R19)
                        LD(R18+1);ANDI(15);BEQ('.music'+suffix)
                        LD(R18+1);ANDI(207);ORI(16);ST(R18+1)
                    else:LD(R18+1);ST(R20);ORI(16);ST(R18+1)
                BRA('.apply'+suffix)
                label('.music'+suffix)
            LD('muted');BEQ('.unmuted'+suffix)
            MOVQW(0,R18)
            if i<2:MOVQW(0,R20)
            BRA('.apply'+suffix)
            label('.unmuted'+suffix)
            # Compare the live music record in place before loading
            # temporary mixer registers. A duty change alone still has
            # to rewrite the pulse table even if pitch and gain match.
            if i<2:
                # The score reserves bit 5 for invalidation. Include it
                # so an empty $ff cache never matches 75% duty ($c0).
                LD(src+7);XORW(v('waveCache')+i);ANDI(0xe0);BNE('.duty'+suffix)
            if i<2:
                LDW(src+10);XORW(v('toneCache')+2*i);BEQ('.next'+suffix)
                LDW(src+10);STW(R18);BRA('.changed'+suffix)
            else:LDW(src+10);STW(R18)
            if i<2:
                label('.duty'+suffix);LD(src+7);ST(R20)
                LDW(src+10);STW(R18)
            label('.apply'+suffix)
            if i<2:
                # Independent duty and gain for each pulse.
                LD(R20);ANDI(192);STW(R20)
                LD(v('waveCache')+i);XORW(R20);BEQ('.same'+suffix)
                LD(R20);ST(v('waveCache')+i)
                MOVIW(0x702+i,R11);CALLI('pulse_wave')
                label('.same'+suffix)
            # Cache the selected voice after FX arbitration. Sustain
            # still advances, but unchanged key/gain pairs need no I/O.
            LDW(v('toneCache')+2*i);XORW(R18);BEQ('.next'+suffix)
            if i==2 and CAMPAIGN:
                # Preserve both music pulses. Bit 4 tags an FX key and
                # the high two bits encode its original NES duty.
                LD(v('toneCache')+5);XORW(R18+1);ANDI(240);BEQ('.bassReady')
                LD(R18+1);ANDI(16);BEQ('.triangle')
                LD(R18+1);ANDI(192);STW(R20)
                MOVIW(0x701,R11);CALLI('pulse_wave');BRA('.bassReady')
                label('.triangle');CALLI('restore_bass')
                label('.bassReady')
            label('.changed'+suffix);LDW(R18);STW(v('toneCache')+2*i)
            if i==2 and CAMPAIGN:
                LD(R18+1);ANDI(16);BNE('.haveKey')
            if i==0 and not CAMPAIGN:
                LD(R18+1);ANDI(16);BEQ('.normalkey')
                LD(R18);LSLW();LDXW(vAC,'fxkeys');BRA('.key')
                label('.normalkey')
            LD(R18);LSLW();LDXW(vAC,'tonekeys')
            if i==0 and not CAMPAIGN:label('.key')
            STW(R19)
            if i==2 and CAMPAIGN:label('.haveKey')
            LDWI(0x1fc+i*256);DOKEA(R19)
            if i==0 and not CAMPAIGN:
                LDW(R19);BNE('.audible');MOVQB(0,R18+1)
                label('.audible')
            if i==0 and not CAMPAIGN:
                # Pulse 1 is shared with effects. Bit 4 tags a takeover.
                LD(R18+1);ANDI(16);BNE('.fxgain')
                LD(R18+1);ANDI(15);ADDWI('pulseGain');BRA('.gain')
                label('.fxgain');LD(R18+1);ANDI(15);ADDWI('volume')
                label('.gain')
            else:
                LD(R18+1);ANDI(15);ADDWI('pulseGain' if i<2 else 'volume')
            PEEK();ST(R19)
            LDWI(0x1fa+i*256);POKEA(R19)
            label('.next'+suffix)
        POP();RET()

    def pulse():
        nohop();label('pulse_wave')
        # (duty >> 6) * 8, expand each step to eight table cells.
        LDW(R20);LSLW(5);STW(R10);LD(R10+1);ADDWI('duties');STW(R10)
        MOVQB(8,R17)
        label('.step')
        PEEKV(R10);ST(R12);INCV(R10)
        if not CAMPAIGN:
            PEEKV(R11);STW(R13);LD(R12);SUBW(R13);BNE('.write')
            ADDSV(32,R11);BRA('.advance')
        label('.write');LDW(R11)
        for _ in range(8):
            POKEA(R12);ADDI(4)
        STW(R11);label('.advance');DBNE(R17,'.step');RET()

    def sample():
        nohop();label('sample_tick')
        LD(R12+1);ADDWI('kitdata');PEEK();BEQ('.done')
        INC(R12+1);STW(R20)
        LD(R20);ANDI(15);ST(R13+1)
        LD(R20);LSLW(4);STW(R20);LD(R20+1);ADDI(96);ST(R13);RET()
        label('.done');MOVQW(0,R13);RET()

    def volume():
        nohop();label('volume_tick')
        LD(R13);BEQ('.off')
        LD(R12);ANDI(128);BNE('.fade')
        LD(R12+1);ADDWI('envdata');PEEK();XORI(255);BEQ('.sustain')
        XORI(255);ST(R13+1);INC(R12+1);RET()
        label('.fade')
        LD(R14);BEQ('.sustain');DEC(R14);BRA('.dec')
        label('.sustain')
        LD(R14+1);BEQ('.hold');STW(R20);LD(R9);ADDI(1);SUBW(R20);BGE('.hold')
        label('.dec');LD(R13+1);SUBI(1);BLE('.hold');DEC(R13+1)
        label('.hold');RET()
        label('.off');MOVQB(0,R13+1);RET()

    def note():
        tryhop(239);label('music_note');PUSH()
        label('.parse')
        PEEKV(R8);INCV(R8);STW(R18);SUBI(0xf0);_BGE('.control')
        LD(R18);ANDI(240);XORI(208);_BEQ('.config')
        LD(R18);ANDI(240);XORI(224);_BEQ('.pitch')
        LD(R18);ANDI(15);ADDI(1);STW(R19)
        LD(R9+1);MULW(R19);ST(R9)
        LD(R18);LSLW(4);STW(R19)
        LD(R19+1);XORI(12);BEQ('.rest')
        LD(R17);SUBI(3);BEQ('.kit')
        LD(R10+1);ANDI(127);STW(R20);LD(R19+1);ADDW(R20);STW(R20)
        LD(R10);ADDW(R20);ST(R13)
        LD(R17);SUBI(2);BEQ('.bass')
        LD(R10+1);ANDI(128);BEQ('.normal')
        LD(R13);ADDI(76);ST(R13)
        label('.normal')
        LD(R15);STW(R20);LD(R9);MULW(R20);LSLW(4);STW(R20);LD(R20+1);ST(R14+1)
        LD(R12);ANDI(128);BEQ('.envelope')
        LD(R12);ANDI(15)
        ST(R14)
        if CAMPAIGN:
            # Bank 1 latches the end of the decay, then enables resume.
            # Neither tick lowers PULSE_VOLUME. Clip the resume threshold
            # once so SYS_Sustain and the portable path use the same data.
            STW(R20);LD(R9);SUBW(R20);SUBI(1);BGE('.pause');LDI(0)
            label('.pause');STW(R20);LD(R14+1);SUBW(R20);BLE('.capped')
            LD(R20);ST(R14+1)
            label('.capped')
        LD(R11+1);ANDI(15);ST(R13+1);POP();RET()
        label('.envelope')
        LD(R12);ADDWI('envindex');PEEK();ST(R12+1)
        CALLI('volume_tick');POP();RET()
        label('.bass');LD(R13);ADDI(125);ST(R13);MOVQB(15,R13+1);LD(R11+1);ST(R14);POP();RET()
        label('.kit')
        # Bank 1 $82cd index 5 dispatches the full $25 effect on
        # slot 5. It can outlast the percussion note that starts it.
        LD(R19+1);XORI(5);BNE('.drum')
        MOVIW(v('fxTracks')+16,T2);MOVQW(0,T3);LDWI(0x0110);FILL()
        LDWI('intro_noise');DEEK();STW(R20);LDWI(v('fxTracks')+16);DOKEA(R20)
        label('.drum');LD(R19+1);ADDWI('drumkit');PEEK();ST(R12+1);CALLI('sample_tick');POP();RET()
        label('.rest');MOVQB(0,R12+1);MOVQW(0,R13);POP();RET()
        tryhop(138);label('.config')
        LD(R18);ANDI(15);ST(R9+1);LD(R17);SUBI(3);_BEQ('.parse')
        PEEKV(R8);INCV(R8);ST(R11+1)
        LD(R17);SUBI(2);_BEQ('.parse')
        # DEEK wraps at $xxff. Stream parameters and loop pointers may straddle a page.
        PEEKV(R8);ST(R12);INCV(R8);PEEKV(R8);ST(R15);INCV(R8);_BRA('.parse')
        label('.pitch')
        LD(R18);ANDI(15);SUBI(5);BLT('.octave')
        SUBI(3);BEQ('.flatten');SUBI(4);BEQ('.transpose');ADDI(1);_BNE('.parse')
        PEEKV(R8);INCV(R8);XORI(255);_BEQ('.parse');INCV(R8);_BRA('.parse')
        label('.flatten');LD(R10+1);XORI(128);ST(R10+1);_BRA('.parse')
        label('.transpose');LD(R10+1);ANDI(128);STW(R20)
        PEEKV(R8);ORW(R20);ST(R10+1);INCV(R8);_BRA('.parse')
        label('.octave')
        LD(R18);ANDI(15);STW(R20);LDI(12);MULW(R20);STW(R20)
        LD(R17);SUBI(2);BEQ('.tri');LDI(73);BRA('.base')
        label('.tri');LDI(61)
        label('.base');SUBW(R20);ST(R10);_BRA('.parse')
        tryhop(120);label('.control')
        SUBI(14);BGE('.loop')
        # Phrases never nest. The saved stream PC belongs to this
        # voice, so a blast or another voice cannot disturb it.
        LD(R17);LSLW();STW(R20);LDW(R8);STXW(R20,'resume')
        MOVQB(1,R15+1)
        LD(R18);SUBI(240);LSLW();LDXW(vAC,'phrases');STW(R8);_BRA('.parse')
        label('.loop')
        LD(R18);XORI(254);BNE('.stop')
        PEEKV(R8);INCV(R8);XORI(255);BEQ('.repeat')
        XORI(255);STW(R20);INC(R11);LD(R11);SUBW(R20);BNE('.repeat')
        MOVQB(0,R11);ADDSV(2,R8);_BRA('.parse')
        label('.repeat')
        PEEKV(R8);ST(R20);INCV(R8);PEEKV(R8);ST(R20+1)
        LDW(R20);ADDWI('score');STW(R8);_BRA('.parse')
        label('.stop');LD(R15+1);BEQ('.end')
        MOVQB(0,R15+1);LD(R17);LSLW();LDXW(vAC,'resume');STW(R8);_BRA('.parse')
        label('.end');MOVQW(0,R8);MOVQW(0,R13);POP();RET()

    def effect():
        nohop();label('effect_note')
        label('.nextfx')
        PEEKV(R8);INCV(R8);BEQ('.endfx');XORI(255);BEQ('.duration')
        XORI(1);BEQ('.again')
        XORI(254);LSLW();LDXW(vAC,'fxnotes');STW(R13)
        LD(R9+1);ST(R9);RET()
        label('.duration');PEEKV(R8);ST(R9+1);INCV(R8);BRA('.nextfx')
        label('.again');INC(R11);LD(R11);STW(R20)
        PEEKV(R8);INCV(R8);SUBW(R20);BEQ('.exitloop')
        PEEKV(R8);ADDI(2);STW(R20);LDW(R8);SUBW(R20);STW(R8);BRA('.nextfx')
        label('.exitloop');MOVQB(0,R11);INCV(R8);BRA('.nextfx')
        label('.endfx');MOVQW(0,R8);MOVQW(0,R13);RET()

    def cached():
        label('toneCache');space(8)
        label('waveCache');space(2)
        label('muted');space(1)

    def voices():
        label('tracks');space(64)

    code=[('BSS','tracks',voices,64,2),('PLACE','tracks',0,127),('EXPORT','audio_start'),('EXPORT','play_tick'),('BSS','irqzp',workspace,7,1),('PLACE','irqzp',0,255)]
    code.extend([('BSS','toneCache',cached,11,2),('PLACE','toneCache',0,255),
                 ('EXPORT','muted'),('EXPORT','waveCache'),('EXPORT','silence')])
    if CAMPAIGN:code.append(('CODE','restore_bass',triangle))
    if TONES:code.append(('IMPORT','romPath'))
    if CAMPAIGN:code.extend([('IMPORT','lastMusic'),('EXPORT','audio'),('EXPORT','tracks'),('CODE','audio',audio)])
    for name in ('gameFrame','fireSerial','jumpSerial','okSerial','pad'):code.append(('EXPORT',name))
    for name in ('songReq','fxReq','fxTracks',
                 'song_heads','intro_noise','fx_heads','effects','envdata','envindex','tonekeys','volume','pulseGain',
                 'fxnotes','fxkeys','fxenv','drumkit','kitdata','score','resume','phrases','duties'):
        code.append(('IMPORT',name))
    for name,fn in [('audio_start',install),('music_irq',irq),('play_tick',play),
                    ('tick_lanes',lanes),('new_row',row),('mix_osc',output),('pulse_wave',pulse),('music_note',note),('effect_note',effect),('volume_tick',volume),('sample_tick',sample)]:
        code.append(('CODE',name,fn))
    code.append(('PLACE','music_irq',0x200,0x6ff))
    module(name='score.s',code=code)
scope()
