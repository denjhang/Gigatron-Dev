"""Trace code edges in each overlay and emit executable low-level C and listings."""
from collections import defaultdict
from cpu import OPS, asm, decode, lift
from disk import OUT

NAMES = {
    0x200:'request_scene', 0x300:'reload_disk', 0x700:'draw_string', 0x780:'scroll_credits',
    0x783:'show_credits', 0xa00:'fill_rect', 0xa03:'pattern_rect', 0xc40:'effect_0',
    0xd00:'play_score', 0xd10:'poll_between_events', 0xd22:'next_event', 0xd65:'speaker_loop',
    0xdc0:'play_bits', 0x1900:'clear_page', 0x1903:'stamp', 0x1906:'stamp_right_anchor',
    0x1909:'stamp_reversed', 0x190c:'stamp_mirror', 0x1927:'clip_and_blit', 0x1a61:'read_dims',
    0x1a84:'shift_7bits', 0x6400:'step_motion', 0x645d:'step_upper', 0x648b:'choose_kick',
    0x64f9:'choose_second_strike', 0x651f:'choose_strike', 0x6540:'dispatch_command',
    0x6618:'start_punch', 0x667e:'start_kick', 0x66c3:'toggle_stance', 0x6780:'erase_guard',
    0x6783:'draw_fighter', 0x6811:'compose_fighter', 0x68b3:'compose_left',
    0x6945:'floor_mask', 0x6959:'lower_sprite', 0x6987:'head_sprite', 0x69bd:'head_mask',
    0x6a6c:'guard_head', 0x6b00:'guard_decision', 0x6d00:'joystick', 0x6e69:'keyboard',
    0x70f0:'player_boundary', 0x710d:'guard_boundary', 0x714a:'hit_reaction',
    0x7207:'resolve_hits', 0x7366:'test_strike', 0x745b:'test_followup', 0x7000:'init_player', 0x7003:'init_guard', 0x7006:'save_guard', 0x7009:'load_guard',
    0x700c:'save_player', 0x700f:'load_player', 0x7600:'present_and_sound',
    0x7603:'system_keys', 0x7609:'swap_pages', 0x779a:'wait_vblank',
}
ZP = {3:'image_lo',4:'image_hi',5:'x_byte',6:'top',7:'draw_page',15:'blend',16:'shift',
      0x20:'lower',0x21:'upper',0x22:'x',0x25:'lower_cursor',0x26:'upper_cursor',
      0x27:'lower_step',0x28:'upper_step',0x29:'move',0x2a:'height',0x2b:'strike',
      0x2c:'facing',0x2f:'upright',0x3e:'head_set',0x4f:'audio_gate',0x50:'camera_shift',
      0x60:'player',0x70:'guard',0x86:'sound_on',0xb6:'player_hp',0xb7:'guard_hp',
      0xc4:'keyboard_enabled',0xd0:'stage',0xf6:'event_pos',0xf7:'score_lo',0xf8:'score_hi',
      0xc000:'KBD',0xc010:'KBDSTRB',0xc030:'SPKR',0xc054:'PAGE1',0xc055:'PAGE2',
      0xfca8:'WAIT'}
ENTRY = [0xb77c,0x250,0x2b4,0xb700,0xb700,0x1bf9]


def roots(scene,m):
    entries = {ENTRY[scene],0x200,0x300,0x700,0xd00,0xdc0,0x6400,0x6540,0x6811,0x6b00,0x6e69}
    if scene >= 2:
        entries.update((0x350,0xb700))
    if scene == 0:
        entries.update((0xb400,0xb760))
    if scene == 1:
        return {0x250,0x1012,0x300}
    # Dispatch stubs are runs of JMP abs. Avoid interpreting picture bytes.
    for base in (0x200,0x780,0xa00,0xb00,0xc40,0x1000,0x1900,0x1d00,0x6780,0x6d00,
                 0x7000,0x7600,0x7800,0x79a0,0x7d00,0x7e30,0xa300,0xa800,0xad00,0xad80,
                 0xb000,0xb0c0,0xb100,0xb200,0xb280,0xb300,0xb400,0xb580,0xb600,0xbc00,0xbd00):
        if base==0x79a0 and scene!=0:
            continue
        while m[base]==76:
            entries.add(base)
            base+=3
    return entries


def walk(m, starts, valid, guarded=()):
    todo=list(starts)
    code={}
    unresolved=set()
    while todo:
        pc=todo.pop()
        if pc in code or not valid(pc):
            continue
        if not m[pc] or m[pc] not in OPS:
            unresolved.add(pc)
            continue
        ins=code[pc]=decode(m,pc)
        op,mode,size,cost,to=ins
        if op in ('JMP','JSR') or mode=='rel':
            if mode=='ind':
                unresolved.add(pc)
            elif pc not in guarded:
                todo.append(to)
        # Both are unconditional branches following a known positive/nonzero load.
        if pc not in (0x653a,0x1efe) and op not in ('RTS','RTI','JMP') and not (op=='JSR' and to in (0x300,0x350)):
            todo.append(pc+size)
    return code,sorted(unresolved)


def listing(name,m,pages,code,labels):
    with (OUT/f'{name}.asm').open('w',encoding='ascii') as f:
        for pc,ins in sorted(code.items()):
            if pc in labels:
                print(f'\n{labels[pc]}:',file=f)
            where = pages[pc>>8]*256+(pc&255)
            raw=m[pc:pc+ins[2]].hex(' ')
            operand=ins[-1]
            note=''
            if ins[1] not in ('imm','imp','acc'):
                note=labels.get(operand,ZP.get(operand,''))
            print(f'{pc:04X}  {raw:8}  {asm(ins):16} ; DSK+${where:05X} {note}',file=f)


def bootstrap(disk):
    # These routines run before the six steady-state memory maps exist.
    for name,addr,blocks,starts in [
        ('boot',0x800,[0],[0x801]), ('rwts',0xb600,range(10),[0xb700,0xb715,0xbd00,0xbe95]),
        ('relocate',0x2100,[0x99],[0x2100]),
    ] + [(f'loader-{i}',0xa100,[block],[0xa100])
         for i,block in enumerate([0xd9,0x129,0x179,0x186,0x193],1)]:
        pages={addr//256+i:b for i,b in enumerate(blocks)}
        if addr in (0x2100,0xa100):
            pages[1]=pages[addr>>8]
        m=bytearray(65536)
        for p,b in pages.items():
            m[p*256:p*256+256]=disk[b*256:b*256+256]
        code,_=walk(m,starts,lambda p:p>>8 in pages)
        listing(name,m,pages,code,{})
        yield name,m,pages,code


def recover(disk,images,traces):
    allcode=defaultdict(dict)
    stats=[]
    sources=list(bootstrap(disk))
    for scene,(m,pages) in enumerate(images):
        entries=roots(scene,m)
        # The second byte of a two-NOP patch is not an independent entry
        # when the on-disk version contains a two-byte instruction instead.
        entries.update(set(traces[scene])-{0x19e7,0x1bf3,0xd7a})
        valid=lambda p:p>>8 in pages and p>=0x200 and not 0x2000<=p<0x6000
        # $6823 selects the special left-facing compositor only while
        # $4D is neither 0 nor 5. The other overlays store data, or part
        # of an unrelated instruction, there. Keep the original JMP in the
        # listing and explicitly record why it has no local target.
        guarded={}
        if scene in (0,3,4):
            assert m[0x681b:0x6826]==bytes.fromhex('a54df007c905f0034c00bc')
            guarded[0x6823]='BC00 special actor, unavailable in this overlay'
        if scene==1:
            # $7729 rejects Ctrl-R while $D2 is negative (castle).
            assert m[0xd2]==255 and m[0x7729:0x772d]==bytes.fromhex('a5d2301d')
            guarded[0x0234]='BFFA restart vector, disabled by D2=$FF'
        code,missing=walk(m,entries,valid,guarded)
        labels={**NAMES,ENTRY[scene]:f'scene_{scene}_entry'}
        if scene==2:
            labels.update({0xb7c1:'cliff_loop',0xb7ca:'cliff_update',0xb91c:'tick_guard',
                           0xb92b:'begin_collision',0xb965:'apply_damage'})
        for ins in code.values():
            if ins[0]=='JSR':
                labels.setdefault(ins[-1],f'sub_{ins[-1]:04X}')
        listing(f'scene-{scene}',m,pages,code,labels)
        sources.append((str(scene),m,pages,code))
        for pc,ins in code.items():
            raw=m[pc:pc+ins[2]]
            allcode[pc][raw]=lift(m[pc],pc,m)
        stats.append(dict(scene=scene,instructions=len(code),traced=len(traces[scene]),
                          guarded_targets={f'{p:04x}':reason for p,reason in guarded.items()},
                          unresolved=[f'{p:04x}' for p in missing]))
    # Include the executable alternatives written by $197C, $1B6D and the
    # two score opcodes. These variants are code, not extra disk records.
    m=bytearray(images[2][0])
    for pc,variants in [(0x354,('9d0005','9d0006','9d0007')),(0x19e6,('1100','3100','ea')), (0x1bf2,('1100','3100','ea')),
                        (0x19e7,('ea',)), (0x1bf3,('ea',)), (0xd79,('ea','a002','a004','a006','a041','a048')),
                        (0xd7a,('ea',)), (0xd5d,tuple('a9%02x'%n for n in (4,5,6,7,8,64)))]:
        for variant in variants:
            raw=bytes.fromhex(variant)
            m[pc:pc+len(raw)]=raw
            allcode[pc][raw]=lift(raw[0],pc,m)
    # Preserve each disk byte once. Keep alternate decodings in per-scene listings.
    diskcode={}
    for name,m,pages,code in sources:
        for pc,ins in code.items():
            start=256*pages[pc>>8]+pc%256
            if disk[start:start+ins[2]]==m[pc:pc+ins[2]]:
                diskcode.setdefault(start,(pc,ins))
    roundtrip(disk,diskcode)
    # One case per original PC, guarded against overlays and self-modifying operands.
    with (OUT/'lifted.inc').open('w',encoding='ascii') as f:
        # A separate switch per memory page avoids very large dispatch functions.
        high=None
        for pc,versions in sorted(allcode.items()):
            if pc>>8 != high:
                if high is not None:
                    print('default: return 0; }}',file=f)
                high=pc>>8
                print('static int page_%02x(void) { u16 addr; switch(pc) {'%high,file=f)
            if pc in NAMES:
                print('// '+NAMES[pc],file=f)
            print(f'case 0x{pc:04x}:',file=f)
            for raw,body in versions.items():
                test=' && '.join(f'm[pc+{i}]==0x{b:02x}' for i,b in enumerate(raw))
                print(f'    if ({test}) {{ {body} return 1; }}',file=f)
            print('    return 0;',file=f)
        print('default: return 0; }}',file=f)
        print('static int lifted(void) { switch(pc>>8) {',file=f)
        for p in sorted({pc>>8 for pc in allcode}):
            print(f'case 0x{p:02x}: return page_{p:02x}();',file=f)
        print('default: return 0; }}',file=f)
    return stats


def roundtrip(disk,code):
    # Re-encode every decoded instruction from mnemonic, mode and argument.
    # The mode column disambiguates forced absolute addressing of zero-page bytes.
    opcodes={(op,mode):b for b,(op,mode,_,_) in OPS.items()}
    file=OUT/'disk.src'
    i=0
    with file.open('w',encoding='ascii') as f:
        while i<len(disk):
            if i in code:
                pc,(op,mode,size,_,to)=code[i]
                print(f'{i:05X} {pc:04X} {op} {mode} {to:04X}',file=f)
                i+=size
            else:
                j=i+1
                while j<len(disk) and j not in code and j<i+32:
                    j+=1
                print(f'{i:05X} bytes {disk[i:j].hex()}',file=f)
                i=j
    out=bytearray()
    for line in file.read_text().splitlines():
        off,addr,*args=line.split()
        assert int(off,16)==len(out)
        if addr=='bytes':
            out.extend(bytes.fromhex(args[0]))
        else:
            op,mode,val=args
            b=opcodes[op,mode]
            out.append(b)
            v=int(val,16)
            if mode=='rel':
                v=(v-int(addr,16)-2)&255
            out.extend(v.to_bytes(OPS[b][2]-1,'little'))
    if out!=disk:
        raise ValueError('DSK round trip failed')
