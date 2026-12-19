"""US PRG reset + one NMI per tick, stopping at Jungle's exit.

Use the local cartridge and FCEUX symbols. Keep traces and the address
inventory out of the game. The CPU model has no PPU rendering or stalls.
"""
import csv
import json
from pathlib import Path
import runpy
import zipfile

compare=runpy.run_path(str(Path(__file__).with_name('contra-compare.py')))
project=compare['project']
visited=[[bytearray(16384) for _ in range(8)] for _ in range(2)]
code=(8,8,4,4,2,1,2,1,64,128)


def play(upper):
    cpu=compare['Reference'](compare['rom'],0)
    cpu.visits=visited[int(upper)]
    m=cpu.m
    m[0x2002]=128
    # Leave the idle spin loop at reset. Emulate the controller read.
    cpu.hooks[0xc057]=lambda *args:args
    cpu.run(int.from_bytes(m[65532:65534],'little'))

    def read(a,x,y,c):
        m[0xf5]=keys&~m[0xf1]
        m[0xf1]=keys
        return a,x,y,c

    cpu.hooks[0xc35b]=read
    goals=iter((375,406,519,550,669,910,1005,1096,1147,1183,1217,
                1249,1276,1370,1402,1449,1494,5000))
    goal=next(goals)
    rows=[]
    door=None
    hit=None
    rooms=set()
    tunnel=[]
    transitions={}
    for i in range(6500):
        x=m[100]*128+(m[101]+m[0x334])//2
        keys=16 if i==310 else (1|(64 if i%5==0 else 0)) if m[0x2c]==4 else 0
        if upper:
            if m[0x2c]==8 and m[100]==12:keys=1
            if i in range(60,160,10):
                keys=code[(i-60)//10]
            if x>=goal and m[0x90]==1 and not m[0xa0] and not m[0xb2]:
                goal=next(goals)
                keys|=128
            if m[100]==12 and m[0x334]>=128 and m[0x2c]==4:
                keys|=8
        # Stable replacement for the idle loop's random seed.
        m[0x34]=(m[0x34]+m[0x1a])&255
        cpu.run(int.from_bytes(m[65530:65532],'little'))
        t=i-828
        if t==0:
            assert (m[24],m[0x2c],m[0x334],m[0x31a],m[0x32])==(5,4,48,32,29 if upper else 2)
        if t<1:continue
        rooms.add(m[100])
        if not upper:
            j=next((k for k in range(16) if m[0x4b8+k] and m[0x528+k] in (0,3)),None)
            item=[-1,0,0] if j is None else [m[0x33e+j],m[0x324+j],m[0x528+j]]
            rows.append([256*m[100]+m[101],m[0x334],m[0x31a],m[0xb2],m[0xcc],*item])
            if t==1450:return rows
            continue
        if m[100]!=12:continue
        if door is None:
            door=next((j for j in range(16) if m[0x528+j]==17 and m[0x4b8+j]),None)
            if door is None:continue
            assert m[0x578+door]==32
        if hit is None and m[0x4b8+door]==3:hit=t
        if hit is None:continue
        elapsed=t-hit
        if elapsed==200:assert (m[0x334],m[0x31a])==(145,192)
        if elapsed==304:assert (m[0x334],m[0x31a])==(249,180)
        transitions.setdefault(m[0x2c],elapsed)
        if m[0x4b8+door]==7 and m[0x5b8+door]>len(tunnel):tunnel.append(elapsed)
        if m[0x2c]==5:
            assert rooms==set(range(13)),rooms
            assert transitions=={4:0,8:2,9:164,5:464},transitions
            assert tunnel==list(range(53,110,8)),tunnel
            print('US reset to Jungle exit, 13 screens, door at',hit,'exit at',t,'tunnel',tunnel)
            return
    raise AssertionError(('incomplete route',rooms,door,transitions,tunnel))


def scope(bank,label):
    # Attach a test scope, never a claim that an entire routine matches.
    if bank==7 and label in ('forever_loop','load_controller_state'):
        return 'host hook'
    if label.startswith(('exploding_bridge_', 'enemy_routine_init_explosion','enemy_routine_explosion')):
        return 'bridge replay: section, phase, mask, delay, cloud, explosion cel'
    if label.startswith(('weapon_item_', 'flying_capsule_')):
        return 'river replay: first drop and two flight segments'
    if label.startswith(('boss_wall_plated_door_', 'end_of_lvl_routine_lvl_1')):
        return 'gate replay: eight tunnel changes and exit checkpoints'
    if label.startswith(('player_state_routine_01','set_player_water_sprite','check_player_ledge')):
        return 'river replay: P1 anchors, scroll, water state and timer'
    if bank==1:return 'audio subset only, see contra-compare.py'
    if bank==6:return 'no instruction comparison, GT input test only'
    if bank==0:return 'object or enemy behavior unverified'
    return 'no label-specific comparison'


def inventory():
    with zipfile.ZipFile(project/'games/nes-contra-us-main.zip') as archive:
        rows=[['bank','address','label','visited','river','upper','test_scope']]
        count=0
        for bank in range(8):
            name=f'nes-contra-us-main/docs/debugging/fceux_namelists/contra/contra.nes.{bank}.nl'
            for line in archive.read(name).decode('utf8').splitlines():
                if not line.startswith('$'):continue
                address,label,*_=line[1:].split('#')
                if not label:continue
                river,upper=(v[bank][int(address,16)&16383] for v in visited)
                hit=river|upper
                count+=hit
                if hit:rows.append([bank,address,label,hit,river,upper,scope(bank,label)])
    report=project/'build/contra-ntsc-labels.csv'
    with report.open('w',newline='',encoding='utf8') as output:
        csv.writer(output).writerows(rows)
    print(count,'visited labels including branches and hooks. This is not a function match count.')


def river():
    lines=compare['replay']('--ntsc').splitlines()
    gt=json.loads(next(line.split(' ',1)[1] for line in lines if line.startswith('ntsc-trace ')))
    nes=play(False)
    assert len(gt)>=len(nes)
    diffs=[(t,a[:5],b[:5]) for t,(a,b) in enumerate(zip(gt,nes),1) if a[:5]!=b[:5]]
    assert not diffs,(len(diffs),diffs[:3],diffs[-3:])
    for start,end in ((321,604),(1218,1391)):
        for t in range(start,end+1):
            a,b=gt[t-1],nes[t-1]
            assert a[7] and b[7]==3 and a[5:7]==b[5:7],(t,a,b)
    for t in range(605,823):
        a,b=gt[t-1],nes[t-1]
        assert a[7]==b[7]==0 and a[5:7]==b[5:7],(t,a,b)
    assert gt[822][5]==nes[822][5]==-1
    print('1450 player/camera/water ticks, 458 capsule and 218 pickup positions matched')


if __name__=='__main__':
    river()
    play(True)
    inventory()
