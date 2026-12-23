"""Architectural pixel art in the GT 160 x 120 projection."""
# Six-bit Gigatron RGB. Each visible side has its own highlight and shadow.
SKY,WHITE,BLACK=56,63,0
VERMILION,CEDAR,OXBLOOD=7,6,2

def torii(rows,snow_course):
    # Plan the entire bank together: 23 courses for roof and snow,
    # plus sky, railing and floor. A double-height course is sampled
    # at its centre, with a wider transition across the sloped edges.
    courses=(13,14,16,17,19,21,23,25,27,29,31,32,33,34,35,37,39,41,43,45,47,48,49,50)
    for first,stop in zip(courses,courses[1:]):
        centre=(first+stop-1)/2
        y=int(centre)
        row=rows[first].copy()
        row[:110]=snow_course(y,81,stop-first)[:110]
        if first>=17:
            row[141:151]=bytes((63,63,7,6,6,6,6,6,2,0))
        if first>=34:
            row[116:124]=bytes((63,63,7,6,6,6,2,0))
        # Project the two beams as planes. Each row resolves the
        # sunlit face, the fascia in shadow and the blue reflected edge.
        if first<=39:
            span=stop-first
            x=149-(centre-13)*1.64
            if first>=21:
                r=x+13
                for i in range(124,141):
                    d=(i-r)/span
                    if d< -0.75 or i>r+10:continue
                    if d<0.8:row[i]=shade(d,SKY_WHITE)
                    elif i<r+5.5:row[i]=shade((r+4.8-i)/span,DARK_WHITE)
                    elif i<=r+8:row[i]=0
                    else:row[i]=shade((i-r-9)/span,DARK_SKY)
            if first<=35:
                for i in range(110,151):
                    if i>=141 and first>=17:continue
                    v=i-x
                    if v< -span or v>13+span:continue
                    if v<4:row[i]=shade(v/span,SKY_WHITE)
                    elif v<10:row[i]=shade((7-v)/span,DARK_WHITE)
                    else:row[i]=shade((v-12)/span,DARK_SKY)
            if first in (13,14,16):
                row[150:157]=bytes({13:(7,7,7,7,7,7,2),14:(7,6,6,6,6,6,2),16:(2,2,2,2,2,2,0)}[first])
        if first==35:
            row[116:124]=bytes((63,63,7,6,6,6,2,0))
        for j in range(first,stop):rows[j]=row.copy()
    for y in range(50,90):
        if y>=58:rows[y]=bytearray(160)
        rows[y][116:124]=bytes((63,63,7,6,6,6,2,0))
        rows[y][141:151]=bytes((63,63,7,6,6,6,6,6,2,0))

# RGB222 ramps, from the material outside an edge to the inside.
# Evaluate them while compiling assets. The game only loads colour spans.
SKY_WHITE=(56,57,58,62,63)
DARK_WHITE=(0,21,42,63,63)
DARK_SKY=(0,16,36,52,56)

def shade(d,ramp):
    return ramp[max(0,min(4,round(2+d*2)))]

def beam(d):
    # The outer white plane is two pixels deep. Keep an unbroken blue
    # reflected border on the underside, including the mitred ends.
    if d<0:return shade(d+0.55,DARK_WHITE)
    if d<1:return WHITE
    if d<2:return shade(1.4-d,(41,57,58,62,63))
    return shade(2.8-d,(0,16,36,37,41))

def entry(rows):
    # Follow a common vanishing point for both leaves. Supersample the
    # thin bevel and the lower edge relative to the actual pixel centre.
    edges=(14,15,16,17,18,19,20,21,22,23,24,25,26,28,30)
    for y in range(9,110):
        row=rows[y]
        row[:38]=bytes(38)
        h=2 if 26<=y<30 else 1
        centre=y+.5 if h==2 and y%2==0 else y
        for x in range(36):
            top=14.5+x*.36
            foot=100.8-x*.33
            border=min(centre-top,foot-centre)
            if border< -h or x==21:continue
            u=x if x<21 else 35-x
            c=shade((border-.6)/(h*1.3),(0,1,2,6,7))
            if x in (0,1,20,22,35):c=2 if border>=0 else 0
            elif x in (2,23):c=6 if border>=0 else 1
            elif border>=1:
                if border<2.2 and c==7:c=6
                # White ironwork is inset, so the narrow red rim carries
                # continuously around the top and bottom of every plate.
                s=min(border-3.2,14-u-border)
                if 3<=u<5:s=border-3.2
                if 3<=u<=10 and s>=-h:
                    c=shade(s/h,(7,27,43,47,63))
                    if u in (5,6) and 4.6<=border<6.6:c=0
                if 5<=u<=10 and abs(y-60)<=3 and abs(y-60)+u<11:
                    c=0 if u==5 and y in (59,60) else 47 if abs(y-60)+u==10 else 63
                if x in (17,18,25,26) and 69<=y<=71:c=0
                if x in (16,24) and 69<=y<=71:c=63
            row[x]=c
        if y>=90:
            for x in range(40):
                gap=y-(101.8-.331*x)
                if gap>=-.5:row[x]=shade(gap,(0,1,5,6,6))
    sample(rows,14,48,edges+(31,33,35,37,39,40,41,43,45,47))

def sample(rows,top,stop,heights):
    for y in range(top,stop):
        rows[y]=rows[max(h for h in heights if h<=y)].copy()

def grille(rows):
    # The spikes are on the sliding sprite. The void above it in the
    # Apple shot shows the black interior all the way to the lintel.
    for y in range(9,58):
        row=rows[y]
        row[103:]=bytes(57)
        for x in range(107,160):
            top=40-(x-107)*.5 if x<149 else 19
            # Resolve both diagonal edges on the same projected line.
            wide=y in (19,21,23,25,27,31,33,35,37,41,43,45)
            h=2 if wide else 1
            d=y+(h-1)/2-top
            if d< -h or y<19:continue
            if x>=149:
                row[x]=36 if x<152 else 63 if x<157 else 42
            elif d<2:
                row[x]=shade(d/h,DARK_WHITE)
            elif d<5+h:
                row[x]=shade((4.7-d)/h,(0,21,41,62,63))
            elif 110<=x<115:
                row[x]=36 if x<112 else 63
    sample(rows,19,48,(19,21,23,25,27,29,30,31,33,35,37,39,40,41,43,45,47))
    # The moving teeth hang off a fixed bright cross rail.
    rows[57][115:149]=bytes([63])*34
    for y in range(58,111):
        row=rows[y]
        row[149:]=bytes([36]*3+[63]*5+[42]*3)
        if y<90:row[110:115]=bytes([36,36,63,63,63])
        if y>=102:
            x=(134,134,139,139,144,144,144,149,149)[y-102]
            row[133:x]=bytes([6])*(x-133)
            row[x:149]=bytes(149-x)

def palace(rows,scene):
    # The outer white reveals sit flush against the black room. The
    # architrave casts a blue shadow, with a cap projecting past the jamb.
    for y in range(36,95):
        line=rows[y]
        for right in (False,True):
            if right and scene in (14,19):continue
            edge=bytearray(10)
            if y<44:
                for x in range(10):
                    edge[x]=beam(y-37.5-x/3)
            if y>=41:edge[:6]=bytes((36,56,63,63,63,42))
            if y>=93:edge[:6]=bytes((36,56,63,63,42,42))
            if right:line[154:]=edge[:6][::-1]
            else:line[:6]=edge[:6]
            if y<58:
                if right:line[150:154]=edge[6:][::-1]
                else:line[6:10]=edge[6:]
        if scene==19:
            if y<58:
                line[126:]=bytes(34)
                for x in range(130,153):
                    if y<44:line[x]=beam(y-35.75-(152-x)*.255)
                if y>=40:line[145:148]=bytes((63,63,56))
                if y>=42:line[137:145]=bytes([56 if y>=44 else 36])*8
                if y>=43:line[135:137]=bytes((63,63))
            else:
                line[130:]=bytes([0 if y<89 else 36])*30
                if y<91:line[135:137]=bytes((63,63))
                line[145:148]=bytes((63,63,56))
                if y>=89:
                    for x in range(135,148):
                        if y==90+(x-135)//2:line[x]=42
    if scene==19:
        for y in (95,96):rows[y][145:148]=bytes((63,63,56))
        assert len(set(map(bytes,rows[44:58])))==1

def movie_jambs(frames,closed=False,both=False):
    # The near and far reveals meet the two ends of the sloping head.
    # Keep the clear opening for Mariko's entrance until the door closes.
    for x in range(8,29):
        for y in range(51,61):
            color=beam(y-52.6-(x-8)*.29)
            frames[:,y,x]=color
            if both:frames[:,y,159-x]=color
    frames[:,56:105,13:15]=[56,63]
    frames[:,59:100,23:26]=[36,63,63]
    frames[:,57,15:23]=[36,36,58,58,58,63,63,63]
    if both:
        frames[:,56:105,145:147]=[63,56]
        frames[:,59:100,134:137]=[63,63,36]
    if closed:
        frames[:,58:100,15:23]=[5,6,26,6,6,26,6,5]
        for y in (58,66,90,98):
            frames[:,y:y+2,15:23]=5
            frames[:,y,16:22]=6
        frames[:,77:80,20:22]=1
        frames[:,78,20:22]=15
        frames[:,100:105,15:26]=36
        frames[:,100,14:26]=42
