# Appended to the terrain ROM by fly3d.py. The $6430..$6470 SYS
# slots each contain LD high(entry),Y / JMP Y,entry / NOP. All register
# addresses follow world.py. Invoke fast_panel during vertical blanking.
assert pc() <= 0xd000, hex(pc())
while pc() < 0xd000: nop()
f_keys, f_lean, f_pitch, f_boost = range(0x54,0x58)
f_x,f_y,f_vx,f_vy,f_ship = range(0x58,0x62,2)
f_lock,f_src,f_gauge,f_hits = 0x6b,0x6c,0x6e,0x6f
f_page,f_cx,f_cy,f_alt,f_yaw,f_roll,f_horizon,f_fx,f_fy = range(0x70,0x79)
f_draws, f_aim = 0x51, 0x69
f_tmp, f_aux, f_row, f_idx, f_color, f_u, f_v = range(0x79,0x80)
f_buf = 0x90

# Each state executes fully within a vCPU slice, then debits its actual
# cycle count (including the three clocks in NEXT). Page transitions update
# vCpuSelect so an interrupted state resumes at the right instruction.
def fast_entry(name,first,group):
    label(name)
    ld(first); st([fsmState])
    ld(hi(group+'_enter')); st([vCpuSelect]); adda(1,Y)
    nop(); jmp(Y,'NEXT'); ld(-26//2)

def fast_page(group):
    global fast_group, fast_base
    fast_group = group
    fillers(until=255)
    label(group+'_enter')
    bra(pc()+4)
    align(0x100,size=0x100)
    fast_base = pc()
    bra([fsmState])
    label(group+'_next')
    adda([vTicks]); bge([fsmState],warn=False); st([vTicks])
    adda(maxTicks); bgt(pc()&255); suba(1); ld(hi('vBlankStart'),Y)
    jmp(Y,[vReturn]); ld([channel])

def fast_state(name):
    global fast_start
    label(name)
    fast_start = pc()

def fast_cost():
    return 3+pc()-fast_start

def fast_end(next_state=None, group=None, cost=None):
    cost = fast_cost() if cost is None else cost
    if next_state is None:
        # NEXTY includes one more cycle before normal vCPU dispatch.
        ld(hi('ENTER')); st([vCpuSelect]); adda(1,Y)
        cost += 6
        if cost%2: nop(); cost+=1
        jmp(Y,'NEXTY'); ld(-cost//2)
    else:
        ld(next_state); st([fsmState])
        if group:
            ld(hi(group+'_enter')); st([vCpuSelect]); adda(1,Y)
        cost += 7 if group else 4
        if cost%2: nop(); cost+=1
        if group: jmp(Y,group+'_next')
        else: bra(fast_group+'_next')
        ld(-cost//2)
    assert cost <= maxTicks*2, (hex(fast_start),cost)
    assert pc()-fast_base <= 255, (fast_group,pc()-fast_base)

fast_entry('fast_move','fm_read','fm')
fast_entry('fast_panel','fp_init','fp')
fast_entry('fast_effects','fe_first','fe')
fast_entry('fast_trails','fw_dispatch','fw')
fast_entry('fast_project','fa_begin','fa')

fast_page('fm')
fast_state('fm_read')
ld([15]); xora(255); anda(0xcf); st([f_keys]); anda(64); st([f_boost])
fast_end('fm_bank')

# With both or neither button pressed, damp one unit toward centre.
for key,reg,plus,minus,mid,following in (
        ('fm_bank', f_lean, 1,2,8,'fm_pitch'), ('fm_pitch',f_pitch,8,4,6,'fm_turn')):
    fast_state(key)
    ld([f_keys]); anda(plus+minus); xora(plus)
    beq(key+'_go_plus'); xora(plus+minus)
    beq(key+'_go_minus'); ld([reg])
    suba(mid); beq(key+'_centre'); nop()
    bgt(key+'_damp'); nop()
    fast_end(key+'_plus')
    label(key+'_damp'); fast_end(key+'_minus',cost=3+12)
    label(key+'_centre'); fast_end(following,cost=3+10)
    label(key+'_go_plus'); fast_end(key+'_plus',cost=3+5)
    label(key+'_go_minus'); fast_end(key+'_minus',cost=3+7)
    fast_state(key+'_plus')
    ld([reg]); suba(2*mid); beq(key+'_stay'); ld([reg])
    adda(1); st([reg]); fast_end(following)
    fast_state(key+'_minus')
    ld([reg]); nop(); beq(key+'_stay'); nop()
    suba(1); st([reg]); fast_end(following)
    label(key+'_stay'); fast_end(following,cost=3+4)

fast_state('fm_turn')
ld([f_lean]); suba(8); st([f_roll])
ld([f_lean]); adda([f_lean]); adda([f_lean]); adda(160,X)
ld(22,Y); ld([Y,X]); adda([f_yaw]); st([f_yaw])
fast_end('fm_alt')
fast_state('fm_alt')
ld([f_keys]); anda(12); xora(8); beq('fm_up'); xora(12)
bne('fm_hold'); ld([f_alt]); suba(7); ble('fm_low'); ld([f_alt])
suba(1); st([f_alt])
fast_end('fm_dx','fv')
label('fm_up')
nop(); ld([f_alt]); suba(46); bge('fm_low'); ld([f_alt])
adda(1); st([f_alt])
fast_end('fm_dx','fv',cost=3+5+7)
label('fm_hold')
fast_end('fm_dx','fv',cost=3+7)
label('fm_low')
fast_end('fm_dx','fv',cost=3+10)

# Load signed 8.8 direction components from the GT1's original sine data.
# The byte shift table at $0600 also serves the terrain renderer.
fast_page('fv')
for key,angle,reg,following in [('fm_dx',0,f_vx,'fm_dy'),('fm_dy',192,f_vy,'fv_boost')]:
    fast_state(key)
    ld([f_yaw]); adda(angle); st([f_tmp],X)
    ld(6,Y)
    for _ in range(4): ld([Y,X]); ld(AC,X)
    ld([Y,X]); adda(14,Y)
    ld([f_tmp]); adda([f_tmp]); anda(62); adda(160,X)
    ld([Y,X]); st([reg]); st([Y,Xpp]); ld([Y,X]); st([reg+1])
    fast_end(following)

def fast_double(src,dst):
    ld([src]); anda(128,X); ld([X]); adda([src+1]); adda([src+1]); st([dst+1])
    ld([src]); adda([src]); st([dst])

fast_state('fv_boost')
ld([f_boost]); beq('fv_slow'); nop()
fast_double(f_vx,f_vx)
fast_double(f_vy,f_vy)
fast_end('fv_x')
label('fv_slow')
fast_end('fv_x',cost=6)

def fast_sum(name,reg,inc):
    # The carry is the AND of the two sign bits when sum bit 7 is set,
    # otherwise the OR. [$00] and [$80] convert it to zero or one.
    ld([reg]); adda([inc]); st([reg]); bmi(name+'_and'); suba([inc])
    bra(name+'_carry'); ora([inc])
    label(name+'_and')
    anda([inc]); nop()
    label(name+'_carry')
    anda(128,X); ld([X]); adda([reg+1]); adda([inc+1])

for key,pos,speed,cam,frac,following in (
        ('fv_x',f_x,f_vx,f_cx,f_fx,'fv_y'),('fv_y',f_y,f_vy,f_cy,f_fy,'fv_floor')):
    fast_state(key)
    fast_sum(key,pos,speed)
    anda(127); st([pos+1]); st([cam])
    ld([pos]); st([frac])
    fast_end(following,cost=3+11+5)

fast_state('fv_floor')
ld([f_cx],X); ld([f_cy]); ora(128,Y); ld([Y,X]); adda(5)
suba([f_alt]); ble('fv_over'); adda([f_alt]); st([f_alt])
fast_end('fc_x','fc')
label('fv_over')
fast_end('fc_x','fc',cost=3+8)

# The player's clearance probe is four motion steps ahead of the camera.
fast_page('fc')
for key,pos,speed,target,following in (
        ('fc_x',f_x,f_vx,f_u,'fc_y'),('fc_y',f_y,f_vy,f_v,'fc_clear')):
    fast_state(key)
    fast_double(speed,f_tmp)
    fast_double(f_tmp,f_tmp)
    fast_end(key+'_add')
    fast_state(key+'_add')
    fast_sum(key,f_tmp,pos)
    st([target])
    fast_end(following,cost=3+12)

fast_state('fc_clear')
ld([f_u]); anda(127,X); ld([f_v]); ora(128,Y); ld([Y,X]); adda(6)
suba([f_alt]); ble('fc_over'); adda([f_alt]); st([f_alt])
fast_end('fc_eye')
label('fc_over')
fast_end('fc_eye',cost=3+9)
fast_state('fc_eye')
ld([f_alt]); adda(160,X); ld(32,Y); ld([Y,X]); st([f_aux])
ld(22); suba([f_aux]); st([f_aim])
ld([f_pitch]); adda(16); suba([f_aux]); st([f_horizon])
fast_end()

# Copy compass, bars and score directly from their GT1 assets. Up to four
# bytes per slice can be transposed into a fixed destination without a
# general-purpose COPY loop. Xpp uses a write-back of the unchanged byte.
def fast_strip(key,src_page,src_x,dst_page,dst_x,length,following):
    for off in range(0,length,4):
        fast_state(key+str(off))
        size = min(length-off,4)
        ld([src_x]); adda(off,X); ld(src_page,Y)
        for i in range(size-1):
            ld([Y,X]); st([Y,Xpp]); st([f_buf+i])
        ld([Y,X]); ld(dst_page,Y); st([Y,dst_x+off+size-1])
        for i in range(size-1):
            ld([f_buf+i]); st([Y,dst_x+off+i])
        fast_end(key+str(off+4) if off+4<length else following)

fast_page('fp')
fast_state('fp_init')
ld([f_yaw],X); ld(6,Y); ld([Y,X]); ld(AC,X); ld([Y,X])
adda(56); anda(63); adda(160); suba([f_gauge])
beq('fp_keep'); adda([f_gauge]); st([f_gauge])
fast_end('fp_c0_0','fp_c0')
label('fp_keep')
fast_end('fp_alt','fp_bars',cost=3+11)

for i in range(5):
    key = 'fp_c'+str(i)
    fast_page(key)
    fast_strip(key+'_',23+i,f_gauge,9+i,66,32,key+'_done')
    fast_state(key+'_done')
    if i<4:
        fast_end('fp_c'+str(i+1)+'_0','fp_c'+str(i+1))
    else:
        fast_end('fp_alt','fp_bars')

fast_page('fp_bars')
fast_state('fp_alt')
ld([f_alt],X); ld(6,Y); ld([Y,X]); st([f_aux])
ld(184); suba([f_aux]); st([f_idx])
fast_end('fp_a0')
fast_strip('fp_a',28,f_idx,11,37,21,'fp_speed')
fast_state('fp_speed')
ld([f_boost]); beq('fp_dry'); ld(171); ld(160); st([f_idx])
fast_end('fp_s0','fp_speed_page')
label('fp_dry')
st([f_idx])
fast_end('fp_s0','fp_speed_page',cost=3+4)

fast_page('fp_speed_page')
fast_strip('fp_s',29,f_idx,11,126,21,'fp_hits')
fast_state('fp_hits')
ld([f_hits]); anda(7); st([f_aux])
ld(176); suba([f_aux]); suba([f_aux]); st([f_idx])
fast_end('fp_h0','fp_score')
fast_page('fp_score')
fast_strip('fp_h',33,f_idx,15,1,16,'fp_show')
fast_state('fp_show')
fast_end('fp_row0','fp_swap')

# Every display row already has a zero horizontal delta. Change only the
# even bytes in the video table, repeating each of the 56 pages twice.
fast_page('fp_swap')
for row in range(0,56,7):
    fast_state('fp_row'+str(row))
    ld(1,Y); ld([f_page]); adda(row)
    for i in range(7):
        if i: adda(1)
        st([Y,16+4*(row+i)]); st([Y,18+4*(row+i)])
    fast_end('fp_row'+str(row+7) if row<49 else 'fp_done')
fast_state('fp_done')
fast_end()

# Each nozzle starts at a signed offset relative to the jet origin. The
# two-byte core fades from white through yellow into orange on boost.
fast_page('fe')
for i,key in enumerate(('fe_first','fe_second')):
    done = 'fe_second' if not i else 'fe_sight'
    fast_state(key)
    ld([f_src]); adda(2*i,X); ld([f_src+1],Y)
    ld([Y,X]); st([Y,Xpp]); st([f_tmp])
    ld([Y,X]); st([f_aux])
    ld([f_tmp]); anda(128,X); ld([X]); adda([f_aux]); adda([f_ship+1]); st([f_v])
    ld([f_tmp]); adda([f_ship]); st([f_u])
    fast_end(key+'_core')
    fast_state(key+'_core')
    ld([f_u],X); ld([f_v],Y); ld(63); st([Y,Xpp]); st([Y,Xpp])
    ld([f_u],X); ld([f_v]); adda(1,Y); ld(31); st([Y,Xpp]); ld(11); st([Y,Xpp])
    ld([f_boost]); beq(key+'_short'); nop()
    fast_end(key+'_jet')
    label(key+'_short')
    fast_end(done,cost=3+15)
    fast_state(key+'_jet')
    ld([f_u],X); ld([f_v]); adda(2,Y); ld(31); st([Y,Xpp]); ld(11); st([Y,Xpp])
    ld([f_u],X); ld([f_v]); adda(3,Y); ld(11); st([Y,Xpp]); ld(7); st([Y,Xpp])
    ld([f_draws]); anda(1); beq(key+'_steady'); nop()
    fast_end(key+'_tip')
    label(key+'_steady')
    fast_end(done,cost=3+18)
    fast_state(key+'_tip')
    ld([f_u],X); ld([f_v]); adda(4,Y); ld(7); st([Y,Xpp]); ld(3); st([Y,Xpp])
    fast_end(done)
fast_state('fe_sight')
fast_end('fg_main','fg')

fast_page('fg')
fast_state('fg_main')
ld([f_lock]); beq('fg_white'); ld(63); ld(29); st([f_color])
fast_end('fg_cross')
label('fg_white')
st([f_color])
fast_end('fg_cross',cost=3+4)
fast_state('fg_cross')
for height,points in ((22,(74,75,84,85)),(19,(79,80)),(25,(79,80))):
    ld([f_page]); adda([f_aim]); adda(height-22,Y); ld([f_color])
    for x in points: st([Y,x])
fast_end('fg_fire')
fast_state('fg_fire')
ld([f_keys]); bpl('fg_quiet'); ld([f_draws]); anda(1); beq('fg_far'); nop()
for i,loc,dy,colors in ((0,(70,88),30,(63,31)),(1,(75,83),26,(31,11))):
    if i: label('fg_far')
    ld([f_page]); adda([f_aim]); adda(dy-22,Y)
    for j,col_ in enumerate(colors):
        ld(col_)
        for x in loc: st([Y,x+j])
    fast_end(cost=3+6+9)
label('fg_quiet')
fast_end(cost=3+3)


# Interceptor update and perspective projection. Inputs are the flight
# state and the GT1 tables in intercept.py. On visibility, T2:T3 contain
# the centre and source for the existing $6410 sprite blitter.
f_ex,f_ey,f_evx,f_evy = range(0x36,0x3e,2)
f_eh,f_age = 0x3e,0x3f
f_dx,f_dy,f_sin,f_cos,f_z,f_right,f_rise,f_target = range(0x40,0x50,2)
f_seen = 0x6a
f_sq1,f_sq2,f_p1,f_p2,f_q,f_dh,f_tilt,f_dist = range(0x90,0xa0,2)

def fast_check(keep,otherwise=None,group=None):
    # The conditional and its delay slot always run. Only the early exit
    # takes the transfer below; exclude that path from the normal cost.
    global fast_start
    resume = 'ff_pass_%04x' % pc()
    keep(resume); nop()
    start = pc()
    fast_end(otherwise,group)
    label(resume)
    fast_start += pc()-start

def fast_sub(a,b,dst):
    # Borrow at bit 7 is b's sign if the operands have opposite signs,
    # and the low result's sign when the operand signs agree.
    ld([a]); xora([b]); st([f_tmp])
    ld([a]); suba([b]); st([dst])
    xora([b]); anda([f_tmp]); xora([dst]); anda(128,X)
    ld([a+1]); suba([b+1]); suba([X]); st([dst+1])

fast_page('fa')
fast_state('fa_begin')
ld(0); st([f_seen]); st([f_lock])
ld([f_age]); fast_check(bne,'fq_spawn','fq')
suba(55); fast_check(bne,'fa_miss')
fast_end('fa_age')
fast_state('fa_miss')
ld(64); st([f_age]); fast_end()
fast_state('fa_age')
ld([f_age]); adda(1); st([f_age]); suba(90)
fast_check(blt,'fq_spawn','fq')
adda(27); fast_check(blt)
adda(7); fast_check(blt,'fr_ground','fr')
anda(1); fast_check(bne,'fr_ground','fr')
fast_end('fa_x')
fast_state('fa_x')
fast_sub(f_ex,f_evx,f_ex)
fast_end('fa_y')
fast_state('fa_y')
fast_sub(f_ey,f_evy,f_ey)
fast_end('fr_ground','fr')

# Launch 36 cells forward, independent of the initial boost. The stored
# closing velocity is sampled once, so banking never steers an enemy.
fast_page('fq')
fast_state('fq_spawn')
ld(1); st([f_age]); ld([f_alt]); adda(1); st([f_eh])
fast_end('fq_x')
for key,pos,speed,vel,enemy,following,group in (
        ('fq_x',f_x,f_vx,f_evx,f_ex,'fq_y','fq_y_page'),
        ('fq_y',f_y,f_vy,f_evy,f_ey,'fr_ground','fr')):
    if key=='fq_y': fast_page('fq_y_page')
    fast_state(key)
    ld([speed]); st([vel]); ld([speed+1]); st([vel+1])
    fast_double(speed,enemy)
    fast_end(key+'_2')
    fast_state(key+'_2')
    fast_double(enemy,enemy); fast_double(enemy,enemy)
    fast_end(key+'_4')
    fast_state(key+'_4')
    fast_double(enemy,enemy); fast_double(enemy,enemy)
    fast_end(key+'_6')
    fast_state(key+'_6')
    ld([f_boost]); fast_check(beq,key+'_sum')
    fast_double(enemy,enemy)
    fast_end(key+'_sum')
    fast_state(key+'_sum')
    fast_sum(key,enemy,pos); st([enemy+1])
    fast_end(following,group,cost=3+12)

fast_page('fr')
fast_state('fr_ground')
ld([f_ex+1]); anda(127,X); ld([f_ey+1]); ora(128,Y)
ld([Y,X]); adda(4); suba([f_eh]); fast_check(bgt,'fr_x')
adda([f_eh]); st([f_eh]); fast_end('fr_x')

# Relative positions wrap on a 128-cell torus. The high byte of the
# doubled difference, rounded, is the signed offset in half-cells.
for key,enemy,eye,dest,following in (
        ('fr_x',f_ex,f_x,f_dx,'fr_y'),('fr_y',f_ey,f_y,f_dy,'ft_sin')):
    fast_state(key)
    fast_sub(enemy,eye,dest)
    fast_end(key+'_round')
    fast_state(key+'_round')
    ld([dest]); anda(128,X); ld([X]); adda([dest+1]); adda([dest+1]); st([dest+1])
    ld([dest]); adda([dest]); anda(128,X); ld([X]); adda([dest+1]); st([dest])
    fast_end(following,'ft' if key=='fr_y' else None)

fast_page('ft')
for key,angle,dest,following in (
        ('ft_sin',0,f_sin,'ft_cos'),('ft_cos',64,f_cos,'fz_dx')):
    fast_state(key)
    ld([f_yaw]); adda(angle); st([f_idx],X); ld(6,Y)
    for _ in range(4): ld([Y,X]); ld(AC,X)
    ld([Y,X]); adda(14,Y)
    ld([f_idx]); anda(31); ora(224,X)
    ld([Y,X]); st([dest])
    fast_end(following,'fz' if angle else None)

# A signed multiplication uses the magnitudes of two 9-bit values in RAM's
# quarter-square table S(i) = floor(i*i/4), split into pages 3 and 5.
# S(|a+b|) - S(|a-b|) = a*b exactly for every signed operand pair used.
# No product here can require an index 256.
def fast_product(key,a,b,dst,following,group=None):
    for part,out in (('',f_sq1),('_diff',f_sq2)):
        k=key+part
        fast_state(k)
        ld([a]); xora([b]); st([f_tmp])
        ld([a])
        if part: suba([b])
        else: adda([b])
        st([f_aux]); xora([a]); anda([f_tmp])
        xora([f_aux if part else a])
        bmi(k+'_abs'); ld(0)
        bra(k+'_index'); ld([f_aux],X)
        label(k+'_abs')
        suba([f_aux],X); nop()
        label(k+'_index')
        ld(3,Y); ld([Y,X]); st([out])
        ld(5,Y); ld([Y,X]); st([out+1])
        fast_end(key+('_sub' if part else '_diff'),cost=3+19)
    fast_state(key+'_sub')
    fast_sub(f_sq1,f_sq2,dst)
    fast_end(following,group)

def fast_rounded_high(src,dst):
    ld([src]); anda(128,X); ld([X]); adda([src+1]); st([dst])

fast_page('fz')
fast_product('fz_dx',f_dx,f_sin,f_p1,'fz_dy')
fast_product('fz_dy',f_dy,f_cos,f_p2,'fz_calc')
fast_state('fz_calc')
fast_sub(f_p1,f_p2,f_z)
fast_end('fz_clip')
fast_state('fz_clip')
fast_rounded_high(f_z,f_z)
suba(8); fast_check(bge)
suba(40); fast_check(blt)
ld(0); st([f_z+1])
fast_end('fx_dy','fx')

fast_page('fx')
fast_product('fx_dy',f_dy,f_sin,f_p1,'fx_dx')
fast_product('fx_dx',f_dx,f_cos,f_p2,'fx_calc')
fast_state('fx_calc')
fast_sum('fx_sum',f_p1,f_p2); st([f_p1+1])
fast_rounded_high(f_p1,f_right)
fast_end('fx_clip','fx2',cost=3+17)
fast_page('fx2')
fast_state('fx_clip')
ld([f_right]); adda([f_z]); fast_check(bge)
ld([f_right]); suba([f_z]); fast_check(blt)
ld([f_z]); adda(64,Y); ld([f_right]); adda(208,X)
ld([Y,X]); st([f_target])
fast_end('fx_scale')
fast_state('fx_scale')
ld([f_target]); suba(16); fast_check(bge)
suba(128); fast_check(blt)
ld([f_z]); adda([f_z]); adda(144,X)
ld(112,Y); ld([Y,X]); st([f_q]); st([Y,Xpp])
ld([Y,X]); st([f_q+1])
ld([f_alt]); suba([f_eh]); st([f_dh])
fast_end('fy_height','fy')

fast_page('fy')
fast_product('fy_height',f_q,f_dh,f_rise,'fy_scale')
fast_state('fy_scale')
# q ranges from 131..768. Interpreting its low byte as a signed
# multiplicand means one must add its sign to q's upper byte.
ld([f_q]); anda(128,X); ld([X]); adda([f_q+1])
suba(2); fast_check(bge,'fy_scale1')
fast_check(bne,'fy_scale2')
suba(1); fast_check(bne,'fy_scale3')
fast_end('fy_scale4')
for n in range(1,5):
    fast_state('fy_scale'+str(n))
    ld([f_rise+1])
    for _ in range(n): adda([f_dh])
    st([f_rise+1])
    fast_end('fy_tilt','fy2')

fast_page('fy2')
fast_state('fy_tilt')
ld([f_roll]); adda([f_roll]); st([f_tilt])
ld(80); suba([f_target]); st([f_dist])
fast_end('fy_roll')
fast_product('fy_roll',f_tilt,f_dist,f_p1,'fy_sum')
fast_state('fy_sum')
fast_sum('fy_add',f_rise,f_p1); st([f_rise+1])
fast_rounded_high(f_rise,f_v)
fast_end('fy_clip',cost=3+17)
fast_state('fy_clip')
ld([f_v]); adda([f_horizon]); suba(6); fast_check(bge)
suba(44); fast_check(blt)
adda(50); st([f_v]); adda([f_page]); st([f_target+1])
fast_end('fl_init','fl')

# Same 15 points as the standalone sight SYS. Their per-axis deltas
# are (8*DX, 8*DY, -16*DH) in 8.8 format.
fast_page('fl')
fast_state('fl_init')
ld(0); suba([f_dh]); st([f_dh])
ld(15); st([f_idx]); ld(128); st([f_rise])
ld([f_alt]); st([f_rise+1])
for src,dst in ((f_x,f_sin),(f_y,f_cos)):
    for i in (0,1): ld([src+i]); st([dst+i])
fast_end('fl_dx')
for key,src,following,group in (('fl_dx',f_dx,'fl_dy',None),
        ('fl_dy',f_dy,'fl_dz',None),('fl_dz',f_dh,'fl_x','fl_ray')):
    fast_state(key)
    ld([src]); anda(128,X); ld(0); suba([X]); st([src+1])
    if src!=f_dh: fast_double(src,src)
    fast_end(key+'_step')
    fast_state(key+'_step')
    fast_double(src,src); fast_double(src,src)
    if src==f_dh:
        fast_end('fl_dz_more')
        fast_state('fl_dz_more')
        fast_double(src,src); fast_double(src,src)
    fast_end(following,group)

fast_page('fl_ray')
for key,pos,delta,following in (
        ('fl_x',f_sin,f_dx,'fl_y'),('fl_y',f_cos,f_dy,'fl_z'),
        ('fl_z',f_rise,f_dh,'fl_test')):
    fast_state(key)
    fast_sum(key,pos,delta); st([pos+1])
    fast_end(following,cost=3+12)
fast_state('fl_test')
ld([f_sin+1]); anda(127,X); ld([f_cos+1]); ora(128,Y)
ld([Y,X]); suba([f_rise+1]); fast_check(blt)
ld([f_idx]); suba(1); st([f_idx]); fast_check(beq,'fl_x')
fast_end('fk_seen','fk')

fast_page('fk')
fast_state('fk_seen')
ld(1); st([f_seen])
ld([f_age]); suba(56); fast_check(blt,'fk_explosion')
ld([f_target]); suba(73); fast_check(bge,'fk_plane')
suba(14); fast_check(ble,'fk_plane')
fast_end('fk_lock')
fast_state('fk_lock')
ld([f_v]); suba([f_aim]); adda(3); fast_check(bge,'fk_plane')
suba(6); fast_check(ble,'fk_plane')
ld(1); st([f_lock])
ld([f_keys]); fast_check(bmi,'fk_plane')
ld([f_hits]); adda(1); st([f_hits]); ld(56); st([f_age])
fast_end('fk_explosion')
fast_state('fk_explosion')
ld([f_age]); adda(120-56); st([vT3+1])
fast_end('fk_paint')
fast_state('fk_plane')
ld([f_z]); adda(160-8,X); ld(113,Y); ld([Y,X]); st([vT3+1])
fast_end('fk_paint')
fast_state('fk_paint')
ld(160); st([vT3])
ld([f_target]); st([vT2]); ld([f_target+1]); st([vT2+1])
fast_end()
# Draw the wingtip wakes first so the voxel silhouette occludes their
# origins. The jet sheet starts at page 36 with four pages per pose.
# The reserved last row is 55. Shorten the lower wake at full bank.
tips = (((-10,8),(10,-5)),((-13,6),(13,-3)),((-15,4),(14,-1)),
        ((-16,2),(15,2)),((-15,-1),(14,4)),((-14,-3),(12,6)),((-11,-5),(9,8)))
fast_page('fw')
fast_state('fw_dispatch')
ld([vT3+1]); suba(36)
for i in range(7):
    beq('fw_goto%d'%i); suba(4)
fast_end()
for i in range(7):
    label('fw_goto%d'%i)
    fast_end('fw%d_0'%i,'fw%d'%i,cost=7+2*i)

for i,pair in enumerate(tips):
    name='fw%d'%i
    fast_page(name)
    for t in range(9):
        fast_state(name+'_'+str(t))
        if t==3:
            ld([f_boost]); fast_check(bne)
        for side,(x,y) in enumerate(pair):
            if y+t+1>17: continue
            dx = x + round((2*side-1)*t*.37-(i-3)*t*.29)
            ld([f_ship]); adda(dx,X)
            ld([f_ship+1]); adda(y+1+t,Y)
            ld(63 if t<4 else 62 if t<7 else 57); st([Y,X])
        if t<8: fast_end(name+'_'+str(t+1))
        else: fast_end()
align(256)
assert pc()<=0xff00, hex(pc())
