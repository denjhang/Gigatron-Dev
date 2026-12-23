"""NMOS 6502 instruction descriptions for the listing and the C lifter."""
OPS = {}


def add(code, op, mode='imp', cycles=2):
    size = 1 if mode in ('imp','acc') else 3 if mode in ('abs','abx','aby','ind') else 2
    OPS[code] = (op, mode, size, cycles)


for i, op in enumerate('ORA AND EOR ADC STA LDA CMP SBC'.split()):
    for j, mode in enumerate('inx zp imm abs iny zpx aby abx'.split()):
        if op != 'STA' or j != 2:
            add(1+32*i+4*j, op, mode, [6,3,2,4,5,4,4,4][j] + (i == 4 and j in (4,6,7)))
for i, op in enumerate('ASL ROL LSR ROR STX LDX DEC INC'.split()):
    for j,mode in enumerate(('zp','abs','zpy' if i in (4,5) else 'zpx','aby' if i == 5 else 'abx')):
        if i == 4 and j == 3:
            continue
        add(6+32*i+[0,8,16,24][j], op, mode, ([3,4,4,4] if i in (4,5) else [5,6,6,7])[j])
    if i < 4:
        add(10+32*i,op,'acc')
for i, op in enumerate('BPL BMI BVC BVS BCC BCS BNE BEQ'.split()):
    add(16+32*i,op,'rel')
for i, op in enumerate('CLC SEC CLI SEI TYA CLV CLD SED'.split()):
    add(24+32*i,op)
for base,op in [(0x20,'BIT'),(0x80,'STY'),(0xa0,'LDY'),(0xc0,'CPY'),(0xe0,'CPX')]:
    add(base+4,op,'zp',3)
    add(base+12,op,'abs',4)
    if base >= 0xa0:
        add(base,op,'imm')
    if base in (128,160):
        add(base+20,op,'zpx',4)
for i,op in enumerate('PHP PLP PHA PLA DEY TAY INY INX'.split()):
    add(8+32*i,op,cycles=[3,4,3,4,2,2,2,2][i])
for i,op in enumerate('TXA TXS TAX TSX'.split()):
    add(0x8a+i*16,op)
add(0xca,'DEX')
add(0xea,'NOP')
add(0xa2,'LDX','imm')
add(0xbc,'LDY','abx',4)
add(0,'BRK',cycles=7)
add(32,'JSR','abs',6)
add(64,'RTI',cycles=6)
add(96,'RTS',cycles=6)
add(76,'JMP','abs',3)
add(108,'JMP','ind',5)
assert len(OPS) == 151


def decode(m, pc):
    op, mode, size, cycles = OPS[m[pc]]
    value = int.from_bytes(m[pc+1:pc+size],'little')
    if mode == 'rel':
        value = (pc + 2 + (value ^ 128) - 128) & 65535
    return op, mode, size, cycles, value


def asm(ins):
    op, mode, size, _, v = ins
    arg = f'${v:04X}' if size == 3 or mode == 'rel' else f'${v:02X}'
    fmt = dict(imm='#{}',acc='A',imp='',inx='({},X)',iny='({}),Y',ind='({})',
               zpx='{},X',zpy='{},Y',abx='{},X',aby='{},Y')
    return (op+' '+fmt.get(mode,'{}').format(arg)).strip()


def lift(code, pc=None, mem=None):
    """Emit an executable C translation. Operands patched by the game are read live."""
    op, mode, size, cost = OPS[code]
    dynamic = pc is None
    nxt = 'pc' if dynamic else f'0x{pc+size:04x}'
    val = 'b' if dynamic else f'0x{mem[pc+1]:02x}'
    if size == 3:
        val = 'word(pc-2)' if dynamic else f'0x{int.from_bytes(mem[pc+1:pc+3],"little"):04x}'
    src = dict(inx='zpword((u8)(@+x))',iny='indexed(zpword(@),y)',
               zpx='(u8)(@+x)',zpy='(u8)(@+y)',abx='indexed(@,x)',aby='indexed(@,y)',
               ind='indirect(@)').get(mode,'@').replace('@',val)
    if op.startswith('ST') or op in ('INC','DEC','ASL','LSR','ROL','ROR'):
        src = src.replace('indexed','offset')
    body = []
    if dynamic:
        if size == 2:
            body.append('b = m[pc+1];')
        body.append(f'pc += {size};')
    else:
        body.append(f'pc = {nxt};')
    body.append(f't += {cost};')
    if mode == 'rel':
        cond = dict(BPL='!n',BMI='n',BVC='!v',BVS='v',BCC='!c',BCS='c',BNE='!z',BEQ='z')[op]
        to = 'pc+(int8_t)b' if dynamic else f'0x{decode(mem,pc)[4]:04x}'
        body.append(f'if ({cond}) branch({to});')
    elif op in ('JMP','JSR'):
        if op == 'JSR':
            body.append('push16(pc-1);')
        body.append(f'pc = {src};')
    elif mode == 'imp':
        body.append(dict(RTS='pc = pop16()+1;',RTI='flags(pop()); pc = pop16();',
                         PHA='push(a);',PHP='push(status());',PLA='a = nz(pop());',PLP='flags(pop());',
                         INX='x = nz(x+1);',INY='y = nz(y+1);',DEX='x = nz(x-1);',DEY='y = nz(y-1);',
                         TYA='a = nz(y);',TAY='y = nz(a);',TAX='x = nz(a);',TXA='a = nz(x);',
                         TXS='s = x;',TSX='x = nz(s);',SEC='c = 1;',CLC='c = 0;',CLV='v = 0;',
                         NOP='',CLD='decimal = 0;',SED='decimal = 1;',CLI='irq = 0;',SEI='irq = 1;',
                         BRK='fail();')[op])
    elif op.startswith('ST'):
        body.append(f'wr({src}, {op[-1].lower()});')
    elif op in ('ASL','LSR','ROL','ROR','INC','DEC'):
        if mode == 'acc':
            body.append(f'a = sh_{op}(a);')
        else:
            body.append(f'addr = {src}; wr(addr, sh_{op}(rd(addr)));')
    else:
        data = src if mode == 'imm' else f'rd({src})'
        body.append(dict(LDA='a = nz(@);',LDX='x = nz(@);',LDY='y = nz(@);',
                         ADC='adc(@);',SBC='adc((u8)~(@));',ORA='a = nz(a | @);',AND='a = nz(a & @);',
                         EOR='a = nz(a ^ @);',BIT='bit(@);',CMP='cmp(a,@);',CPX='cmp(x,@);',
                         CPY='cmp(y,@);')[op].replace('@',data))
    return ' '.join(body)
