"""Build an offline source index and listing for the SMS PSG decompilation."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sms import cartridge
from score import tracks,word
from music import ALL_SONGS,ALL_FX,ALIASES
from z80dis import z80

out=Path(__file__).resolve().parents[2]/'build/aleste-sms'
out.mkdir(exist_ok=True)
rom=cartridge()
bank=rom[0x14000:]
symbols={
    0x802b:'tick',0x8069:'next_voice',0x80da:'fade',0x811a:'fm_output',
    0x81e2:'psg_output',0x822b:'sweep',0x82bf:'note',0x82c6:'command',
    0x832f:'jump',0x8336:'repeat',0x834d:'end_notify',0x8353:'end',
    0x8364:'transpose',0x838c:'adjust_volume',0x83c2:'set_fade',
    0x83e0:'set_sweep',0x8410:'set_tempo',0x8472:'begin_note',
    0x84aa:'duration',0x8560:'period',0x8590:'volume',
    0x85bc:'envelope',0x8601:'vibrato',0x8652:'clear_mix',
    0x869c:'mix',0x879c:'mix_psg',0x8815:'init',0x8847:'stop',
    0x8875:'request',0x8892:'header',0x8b03:'fade_all'
}
with (out/'bank7.asm').open('w',encoding='ascii') as f:
    for start,end in [(0x8010,0x82e5),(0x832f,0x8809),(0x8815,0x8918),(0x8af0,0x8b29)]:
        pc=start
        while pc<end:
            if pc in symbols:f.write('\n'+symbols[pc]+':\n')
            d=z80.decode(bank[pc:pc+8],pc)
            assert d.len and pc+d.len<=end,(pc,d)
            f.write(f'{pc+0x14000:05X}  {pc:04X}  {bank[pc:pc+d.len].hex(" "):12} {z80.disasm(d)}\n')
            pc+=d.len
        if end==0x82e5:
            for op in range(37):
                a=end+2*op
                f.write(f'{a+0x14000:05X}  {a:04X}  DW ${word(bank,a):04X}   ; ${op+128:02X}\n')

with (out/'commands.tsv').open('w',encoding='ascii') as f:
    f.write('id\taddress\tGT index\tslot\tstream\tchannel\tvolume\tenvelope\tvibrato\ttranspose\tdivider\topcodes in first 6000 ticks\n')
    for n in range(47):
        head=word(bank,0x8cf8+2*n)
        cmd=ALIASES.get(n,n)
        index=(f'music {ALL_SONGS.index(cmd)+1}' if cmd in ALL_SONGS else
               f'FX {ALL_FX.index(cmd)+1}' if cmd in ALL_FX else '')
        if cmd!=n:index+=f' (alias of {cmd:02X})'
        lanes=list(tracks(rom,n))
        if not lanes:f.write(f'{n:02X}\t{head:04X}\tno PSG track\n')
        for slot,v in lanes:
            s=v.s.copy()
            for i in range(6000):
                if not v.tick():break
            ops=' '.join(f'{k:02X}' for k in sorted(v.ops))
            f.write(f'{n:02X}\t{head:04X}\t{index}\t{slot}\t{word(s,7):04X}\t{s[6]}\t{s[1]}\t{s[2]}\t{s[3]}\t{s[4]}\t{s[5]}\t{ops}\n')
print(out)
