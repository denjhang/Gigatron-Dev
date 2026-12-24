# Appended by fly3d.py to a private 128k7s8 build. SYS_FlyTerrain_24 at
# $6400, SYS_FlySprite_22 at $6410 and SYS_FlySight_22 at $6420.
# $6430..$6470 enter the five flight routines in fly3d_fast.py.
# Keep all FSM paths <= 30 clocks (15 ticks).
import math
align(0x100)
assert pc() <= 0x6400, hex(pc())
while pc() < 0x6400: nop()

# The caller supplies a 128 x 128 toroidal height/colour field at $8000,
# a byte table n >> 1 at $0600 and a 56 page back buffer below $8000.
fb,cam_x,cam_y,cam_h,yaw,roll,eye,frac_x,frac_y = range(0x70,0x79)
origin_x,origin_y,ray_x,ray_y,col,depth,horizon = range(0x79,0x80)
sx,sy,elev,alt_index,above,top,ink,stage,again,lut,baseline = range(0x90,0x9b)
levels = (5,8,11,15,20,26,30,33,37,41,46,51,57,63)
# At altitude, reassign the close samples below the view to the sea
# and distant ridgelines. Only the initial page and four links vary.
start_page = 0x63
splits = (41,33,26,51)
links = {z: 0x88+i for i,z in enumerate(splits)}
first_depth = 0x8c
end_depth = 0x66
roll_zero = 0x71
plane, beam, group, pen = 0x9b,0x9d,0x9e,0x9f
shift = 6
sky_pen = 0x62
label('SYS_FlyTerrain_24')
ld(0); st([beam])
ld('fly_setup'); st([fsmState])
ld(hi('fly_enter')); st([vCpuSelect]); adda(1,Y)
jmp(Y,'NEXT'); ld(-24//2)

fillers(until=16)
label('SYS_FlySprite_22')
ld('fly_header'); st([fsmState])
ld(hi('fly_sprite_enter')); st([vCpuSelect]); adda(1,Y)
jmp(Y,'NEXT'); ld(-22//2)

fillers(until=32)
label('SYS_FlySight_22')
ld('fly_los_x'); st([fsmState])
ld(hi('fly_los_enter')); st([vCpuSelect]); adda(1,Y)
jmp(Y,'NEXT'); ld(-22//2)

for slot,entry in [(0x30, 'fast_move'),(0x40, 'fast_panel'),(0x50, 'fast_effects'),(0x60, 'fast_project'),(0x70,'fast_trails')]:
    fillers(until=slot)
    ld(hi(entry),Y); jmp(Y,entry); nop()

# All slice lengths below include the three instructions at NEXT. Counting
# the path to each branch separately keeps VGA timing constant across hills.
def fly_next(cost, state=None, far=False):
    if state is not None:
        ld(state); st([fsmState]); cost += 2
    if far:
        ld(hi('fly_next'),Y); cost += 1
    cost += 2
    if cost % 2: nop(); cost += 1
    assert cost <= maxTicks*2, (hex(pc()),cost)
    if far: jmp(Y,'fly_next')
    else: bra('fly_next')
    ld(-cost//2)

label('fly_select')
for i,inc in enumerate((22,5,6,6)):
    suba(inc); blt('fly_range%d'%i)
nop()
for i in reversed(range(5)):
    label('fly_range%d'%i)
    ld(first_depth+4*i); st([start_page])
    for j,z in enumerate(splits):
        ld(first_depth+4*(levels.index(z)+(1 if i>j else 2))); st([links[z]])
    fly_next(6+min(2*i+3,9)+10,'fly_inks',far=True)

fillers(until=255)
label('fly_enter')
bra(pc()+4)
align(0x100, size=0x100)
bra([fsmState])
label('fly_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

label('fly_setup')
# Half-cell coordinates. Add 1 here to compensate for the -1 trig bias.
for frac, integer, origin in [(frac_x,cam_x,origin_x),(frac_y,cam_y,origin_y)]:
    ld([frac]); anda(128,X); ld([X]); adda(1)
    adda([integer]); adda([integer]); st([origin])
ld(roll_zero); adda([roll]); st([group])
ld(62); suba([cam_h]); st([plane])
adda(80); st([plane+1])
fly_next(25, 'fly_start')
label('fly_start')
ld(hi('fly_select'),Y); jmp(Y,'fly_select'); ld([cam_h])
label('fly_inks')
ld('blue3'); st([sky_pen]); ld('fly_span3_more'); st([pen]); fly_next(7,'fly_column')

label('fly_column')
ld([fb]); adda(56); st([top])
ld([start_page]); st([depth])
ld('fly_march'); st([again])
fly_next(10,'fly_yaw')
label('fly_yaw')
ld([group],Y); jmp(Y,[beam]); nop()  # 6

label('fly_march')
ld([depth],Y); ld([ray_x]); jmp(Y,AC); bra(255)             # 7

label('fly_project')
ld([depth]); adda([lut],Y); ld([elev]); adda([alt_index])
jmp(Y,AC); bra(170)                                          # 9

label('fly_blue_setup')
ld(198); suba([baseline]); st([above])
ld(hi('blue_enter')); st([vCpuSelect]); adda(1,Y)
ld([sky_pen]); st([fsmState]); nop(); jmp(Y,'blue_next'); ld(-14//2)
label('fly_endcol')
ld([beam]); adda(6); st([beam]); xora(192); beq('fly_side'); nop()
fly_next(9,'fly_column')
label('fly_side')
ld(0); st([beam]); ld([group]); adda(17); st([group]); suba(roll_zero+26); bge('fly_end'); nop()
ld('blue2'); st([sky_pen]); ld('fly_span2_more'); st([pen])
fly_next(21,'fly_column')
label('fly_end')
ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); nop(); jmp(Y,'NEXTY'); ld(-24//2)

label('fly_clip')
ld([fb]); st([above]); ld('fly_endcol'); st([again])
fly_next(7,[pen])

# Three distinct tones per surface. Use the map coordinate to break
# up the contour without changing the texture on alternate buffers.
for width in (2,3):
    def put_row():
        for _ in range(width): st([Y,Xpp])
    prefix = 'fly_span%d_' % width
    label(prefix+'more')
    ld([top]); suba(2); st([top],Y); suba([above]); ble(prefix+'short'); ld([ink],X)
    ld([X]); ld([col],X); put_row()
    ld([top]); adda(1,Y); xora([sx]); adda([sy]); anda(7)
    bne(prefix+'plain'); ld([ink],X)
    ld([ink]); ora(2,X); ld([X]); ld([col],X); put_row()
    fly_next(22+2*width)
    label(prefix+'plain')
    ld([X]); ld([col],X); put_row()
    fly_next(20+2*width)
    label(prefix+'short')
    blt(prefix+'one'); ld([ink])
    ora(1,X); ld([X]); ld([col],X); put_row()
    ld([top]); adda(1,Y); ld([ink],X); ld([X]); ld([col],X); put_row()
    ld([again]); st([fsmState])
    fly_next(21+2*width)
    label(prefix+'one')
    ora(1,X); ld([above]); st([top],Y); ld([X]); ld([col],X); put_row()
    ld([again]); st([fsmState])
    fly_next(18+width)

# At the end of the march select a sky strip by azimuth. Each strip
# contains all the bands, so a column of broken cloud has exactly the
# same cost as clear sky. The terrain already covers rows >= top.
align(0x100)
assert pc() == end_depth*256
for angle in range(1,256):
    key = 0
    for centre,profile in (
        (11, (35,127,7,7,7,7,7,127,35)),
        (33, (1,1,2,3,4,4,3,2,3,4,5,5,5,6,6,3,2,1,1)),
        (64, (1,2,3,4,3,2,1,1,0,1,1)),
        (102,(1,1,2,3,6,6,5,5,5,6,3,2,2,2,1)),
        (145,(1,2,2,3,4,4,4,3,3,2,1)),
        (174,(1,2,3,3,2,2,1,0,1,1)),
        (200,(1,1,2,3,4,4,6,6,5,6,6,3,3,1,1,1)),
        (233,(1,1,2,2,3,4,4,4,3,3,2,2,1,1)),
        (248,(1,2,2,1))):
        i = angle-centre
        if 0<=i<len(profile): key=profile[i]
    ld(key if key in (35,127,7) else 64+key)
st([stage])
# On the zero-azimuth entry AC already contains $ff.
xora(255); bne('fly_clear'); ld(64)
st([stage]); nop()
fly_next(14,'fly_blue_setup',far=True)
label('fly_clear')
fly_next(12,'fly_blue_setup',far=True)

fillers(until=255)
label('blue_enter')
bra(pc()+4)
align(0x100, size=0x100)
bra([fsmState])
label('blue_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

for width in (2,3):
    label('blue%d'%width)
    ld([top]); suba(1); st([sx]); suba(1); st([top])
    suba([fb]); blt('blue_tail%d'%width); ld([top])
    adda([above],X); ld([stage],Y)
    ld([Y,X]); st([Y,Xpp]); st([ink]); ld([Y,X])
    ld([sx],Y); ld([col],X)
    for _ in range(width): st([Y,Xpp])
    ld([top],Y); ld([col],X); ld([ink])
    for _ in range(width): st([Y,Xpp])
    bra('blue_next'); ld(-(24+2*width)//2)
    label('blue_tail%d'%width)
    adda(1); suba([fb]); bne('blue_done%d'%width); ld([fb])
    adda([above],X); ld([stage],Y); ld([Y,X]); ld([fb],Y); ld([col],X)
    for _ in range(width): st([Y,Xpp])
    ld(hi('fly_enter')); st([vCpuSelect]); adda(1,Y)
    ld('fly_endcol'); st([fsmState])
    if width==2: nop()
    jmp(Y,'fly_next'); ld(-30//2)
    label('blue_done%d'%width)
    ld(hi('fly_enter')); st([vCpuSelect]); adda(1,Y)
    ld('fly_endcol'); st([fsmState])
    jmp(Y,'fly_next'); ld(-22//2)

# Emit a pair of packed lookup pages for each bank. The middle 32
# sightlines are 2 pixels apart. The peripheral 32 are 3 pixels apart.
scales = (1.05,1.24,1.49)
align(0x100)
while pc() < (roll_zero-8)*256: nop()
for half in (0,1):
    for tilt in range(-8,9):
        assert pc()==(roll_zero-8+half*17+tilt+8)*256
        for i in (range(16,48) if half else (*range(16),*range(48,64))):
            x = i*3 if i<16 else 48+2*(i-16) if i<48 else 112+3*(i-48)
            u = x + (1 if 16<=i<48 else 1.5) - 80
            angle = round(math.atan2(u,62)*128/math.pi)
            k = min(range(3), key=lambda k: abs(math.hypot(u,62)/62-scales[k]))
            ld(x); st([col]); ld(angle-1); st([ray_x])
            bra(192+20*k); ld(round(-tilt*u/124))
        for k in range(3):
            assert pc()&255==192+20*k
            adda([eye]); st([horizon]); adda([fb]); st([baseline])
            ld([ray_x]); adda([yaw]); st([ray_x]); suba(64); st([ray_y])
            ld([plane+k%2]); st([alt_index])
            ld(1+(k//2)*2); st([lut])
            fly_next(25,'fly_march',far=True)
            while pc()&255 < 212+20*k: nop()
        align(0x100)

# Each depth has two 256-entry sin tables followed by their continuations.
# In a JMP followed by BRA, the selected LD executes in the branch delay
# slot. Offset 255 is the continuation itself. Its input AC is already -1
# when angle = 0, so repeating the indexed ADD there leaves X unchanged.
while pc() < first_depth*256: nop()
for n,z in enumerate(levels):
    pg = first_depth + n*4
    closer = [links[z]] if z in links else pg+4 if n+1<len(levels) else end_depth
    assert pc() == pg*256
    for axis,origin in enumerate([origin_x,origin_y]):
        for angle in range(1,256):
            ld(round(2*z*math.sin(angle*math.pi/128))-1)
        adda([origin],X)
        ld(shift,Y); ld([Y,X])
        if axis:
            ora(128); st([sy],Y); ld([sx],X); ld([Y,X]); st([elev])
            fly_next(25,'fly_project',far=True)
        else:
            st([sx])
            ld(pg+2,Y); ld([ray_y]); jmp(Y,AC); bra(255)
        for bank in range(2):
            fillers(until=16+80*bank)
            for dh in range(-46,28):
                ld(max(-48,min(56,round(-24*scales[min(2,axis*2+bank)]*dh/z))))
        assert pc()&255==170
        key = 'fly_depth%d_%d_' % (n,axis)
        # A nearer opaque span has already covered every row >= top.
        adda([baseline]); st([above]); suba([top]); bge(key+'skip'); ld([sy],Y)
        ld([above]); suba([fb]); ble(key+'clip'); ld([sx])  # 19
        for clipped in [False,True]:
            if clipped: label(key+'clip')
            ora(128,X); ld([Y,X])
            if z>=41: adda(48)
            st([ink]); ld(closer); st([depth])
            fly_next(24+int(z>=41),'fly_clip' if clipped else [pen],far=True)
        label(key+'skip')
        ld(closer); st([depth])
        fly_next(17,'fly_march',far=True)
        align(0x100)

# T3 points into a linked list of rows, T2 is the on-screen centre.
# A zero length redirects to the next strip, $0000 terminates the list.
# As in the vCPU renderer, the caller keeps the complete sprite in bounds.
dx,dy,count,dstx,dsty = range(0x79,0x7e)
buf = 0x90
def sprite_next(cost,state=None):
    if state is not None:
        ld(state); st([fsmState]); cost+=2
    cost+=2
    if cost%2: nop(); cost+=1
    assert cost<=2*maxTicks, (hex(pc()),cost)
    bra('fly_sprite_next'); ld(-cost//2)

fillers(until=255)
label('fly_sprite_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('fly_sprite_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

label('fly_header')
ld([vT3],X); ld([vT3+1],Y)
ld([Y,X]); st([dx]); st([Y,Xpp])
ld([Y,X]); st([dy]); st([Y,Xpp])
ld([Y,X]); beq('fly_link'); st([count])                    # 14
ld([vT3]); adda(3); st([vT3])
# With |dx| < 128, the carry-in to dy is precisely the sign bit of dx.
ld([dx]); anda(128,X); ld([X]); adda([dy]); adda([vT2+1]); st([dsty])
ld([dx]); adda([vT2]); st([dstx])
sprite_next(26,'fly_read')
label('fly_link')
ld([dx]); st([vT3]); ld([dy]); st([vT3+1]); ora([dx]); beq('fly_sprite_done'); nop()
sprite_next(21)
label('fly_sprite_done')
ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); nop(); jmp(Y,'NEXTY'); ld(-28//2)

def fly_buffer(n):
    for i in range(n):
        ld([Y,X]); st([buf+i])
        if i+1<n: st([Y,Xpp])

label('fly_read')
ld([count]); suba(5); blt('fly_tail'); st([count])
ld([vT3],X); ld([vT3+1],Y); fly_buffer(5)                   # 23
ld([vT3]); adda(5); st([vT3])
sprite_next(26,'fly_write')
label('fly_write')
ld([dstx],X); ld([dsty],Y)
for i in range(5): ld([buf+i]); st([Y,Xpp])
ld([dstx]); adda(5); st([dstx]); ld([count]); beq('fly_full'); nop()
sprite_next(21,'fly_read')
label('fly_full')
sprite_next(21,'fly_header')

# At least three bytes (the next header) follow each run. Reading a
# four-pixel group is safe even for the last one-pixel run on a page.
label('fly_tail')
adda(5); st([count]); ld([vT3],X); ld([vT3+1],Y); fly_buffer(4)
ld([vT3]); adda([count]); st([vT3])
sprite_next(25,'fly_last')
label('fly_last')
ld([dstx],X); ld([dsty],Y)
for i in range(4):
    ld([buf+i]); st([Y,Xpp])
    if i<3: ld([count]); suba(i+1); beq('fly_last%d'%i); nop()
sprite_next(25,'fly_header')
for i in range(3):
    label('fly_last%d'%i)
    sprite_next(11+6*i,'fly_header')

# Traverse the 3-D line from the eye to the target in 8.8 arithmetic.
# $44, $46, $4c are X, Y, elevation. $40, $42, $79 hold signed increments.
# $7d returns zero for an unobstructed ray or the remaining step count.
fillers(until=255)
label('fly_los_enter')
bra(pc()+4)
align(0x100,size=0x100)
bra([fsmState])
label('fly_los_next')
adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
jmp(Y,[vReturn]); ld([channel])

for axis,value,delta,following in [('x',0x44,0x40,'y'),('y',0x46,0x42,'z'),('z',0x4c,0x79,'sample')]:
    key = 'fly_los_' + axis
    label(key)
    ld([value]); adda([delta]); st([value]); bmi(key+'_neg'); suba([delta])
    # If sum.lo has bit 7 set, both addends must have bit 7 set for
    # carry. Otherwise either high bit implies carry. [$80] holds 1.
    bra(key+'_carry'); ora([delta])
    label(key+'_neg')
    anda([delta]); nop()
    label(key+'_carry')
    anda(128,X); ld([X]); adda([value+1]); adda([delta+1]); st([value+1])
    ld('fly_los_'+following); st([fsmState]); nop()
    bra('fly_los_next'); ld(-20//2)

label('fly_los_sample')
ld([0x45]); anda(127,X); ld([0x47]); ora(128,Y)
ld([Y,X]); suba([0x4d]); bge('fly_los_blocked'); nop()  # 11
ld([0x7d]); suba(1); st([0x7d]); beq('fly_los_done'); nop()  # 16
ld('fly_los_x'); st([fsmState]); bra('fly_los_next'); ld(-20//2)
label('fly_los_done')
ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); jmp(Y,'NEXTY'); ld(-22//2)
label('fly_los_blocked')
ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y); nop(); jmp(Y,'NEXTY'); ld(-18//2)
align(0x100)
