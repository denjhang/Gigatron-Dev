"""Experimental centered 128-pixel viewport for the Mode 2 scan schedule."""

RELAY = """
assert pc()==0x02fb
label('window_relay')
ld(hi('window_bright'),Y)
jmp(Y,'window_bright')
ld([nextVideo])
"""

WINDOW = """
# ABI 1 bit 2. Set videoModeC to $fb after selecting Mode 2. Restore
# pixels ($0a) before full-width scenes. Keep the first row margins
# black in RAM because the first A scan enters through the stock path.
align(0x100)
assert pc()==0xf300
label('window_bright')
# A starts at 32, C at 41. C has already updated xout and reset sample.
xora('videoD'); bne('window_A'); nop()
ld([frameX]); adda(16,X)                         # 44..45
for _ in range(6): nop()
bra('window_pixels'); nop()                      # 52..53
label('window_A')
ld(videoTable>>8,Y); ld([videoY],X)              # 35..36
ld([Y,X]); st([Y,Xpp]); st([frameY])             # 37..39
ld([Y,X]); adda([frameX]); st([frameX]); adda(16,X) # 40..43
for _ in range(10): nop()
label('window_pixels')
ld([frameY],Y); ld(syncBits)                     # 54..55
for _ in range(128): ora([Y,Xpp],OUT)           # 56..183
ld(syncBits,OUT)                                  # 184
# Run the following dark line's oscillator in the right margin. Keep
# both edges of HSYNC and the XOUT latch at their original times.
ld([channel]); anda([channelMask]); adda(1); st([channel],Y) # 185..188
ld(0x7f); anda([Y,oscL]); adda([Y,keyL]); st([Y,oscL]) # 189..192
anda(0x80,X); ld([X]); adda([Y,oscH]); adda([Y,keyH]); st([Y,oscH]) # 193..197
anda(0xfc); xora([Y,wavX])                       # 198..199
ld(AC,X); ld([Y,wavA]); ld(soundTable>>8,Y); adda([Y,X]) # 0..3
ld(syncBits^hSync,OUT)                            # 4
bmi(pc()+3); bra(pc()+3); anda(63); ld(63)       # 5..7
adda([sample]); st([sample])                     # 8..9
ld([nextVideo]); xora('videoD'); beq('window_D'); ld('videoC') # 10..13
st([nextVideo])                                   # 14
for _ in range(5): nop()
bra('window_dark'); nop()                        # 20..21
label('window_D')
ld([videoY]); suba(238); beq('window_last'); adda(240) # 14..17
st([videoY]); ld('window_relay'); bra('window_dark'); st([nextVideo]) # 18..21
label('window_last')
if soundDiscontinuity==1: st(sample,[sample])
else: nop()
ld('videoE'); st([nextVideo]); nop()             # 19..21
label('window_dark')
for _ in range(4): nop()
ld([xout]); ld([ctrlCopy],X); ld(syncBits,OUT); ctrl(X) # 26..29
runVcpu_new(170,'Mode 2 window B/D')             # 30..199
assert pc()<=0xf400
"""

def extend(source):
    anchor="fillers(until=0xff)\nlabel('ENTER')"
    assert source.count(anchor)==1
    assert source.count(r"GTR\x01\x03")==1
    source=source.replace(r"GTR\x01\x03",r"GTR\x01\x07")
    # In Mode 3 both B and C are nopixels. A window uses a distinct
    # negative C address. Do not expose the hidden ring on Select.
    # Keep the regular four-mode cycle and the original 94-clock exit.
    start=source.index("  label('.select#86')")
    end=source.index("  label('.select#91')",start)
    source=source[:start]+"""  ld('nopixels')               #90 regular rotation delay slot
  label('.select#86')
  xora([videoModeC])              #86 B was loaded in the delay slot
  bne('window_keep')              #87
  ld('pixels')                    #88
  st([videoModeC])                #89
  st([videoModeB])                #90
"""+source[end:]
    anchor2="'---D line 40 select')"
    assert source.count(anchor2)==1
    source=source.replace(anchor2,anchor2+"""
label('window_keep')
bra('.select#91')                #89
ld('nopixels')                   #90 D remains dark
""")
    return source.replace(anchor,RELAY+anchor).replace('\nend()\n',WINDOW+'\nend()\n')
