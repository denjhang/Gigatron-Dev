"""Architectural pixel art in the GT 160 x 120 projection."""
# Six-bit Gigatron RGB. Each visible side has its own highlight and shadow.
SKY,WHITE,BLACK=56,63,0
VERMILION,CEDAR,OXBLOOD=7,6,2

# In screen space both members rise one pixel in two. Keep the full
# structure, including the protruding tenons, in the 50-dot pan strip.
POSTS=((116,90,bytes((11,7,7,6,6,2,2,0))),
       (141,99,bytes((11,7,7,6,6,6,6,2,2,0))))

def torii(rows,snow_course):
    # The short courses at the summit share the same two-row timber grid.
    heights=(11,12,14,16,18,20,22,24,26,28,30,31,32,34,36,38,40,42,44,45,46,48,49,50)
    shine,light,mid,shadow=27,11,7,2
    cap_line=171
    tie_line=cap_line+2*13
    # Project a two-scanline footprint across four horizontal dots.
    # Cover both edges, keeping the highlights and mortises solid.
    edge=(57,42,shine,light)
    shade=(mid,6,1,0,16,36)
    head=edge+(light,)*5+shade
    tie=edge+(light,)*3+shade
    grain=bytes((mid,6,6,6,6,2,0))
    for y,stop in zip(heights,heights[1:]):
        row=snow_course(y,81,stop-y)
        row[110:]=bytes([SKY])*50
        v=y&~1
        # The tie passes through the uprights, thirteen dots below the cap.
        for x in range(124,141):
            d=x+2*v-tie_line
            if 0<=d<len(tie):row[x]=tie[d]
        if v==42:row[111:116]=bytes([shine,shine,light,light,light])
        if v==44:row[111:116]=bytes([light,light,light,light,mid])
        if v==46:row[111:116]=bytes([1,1,0,0,0])
        for (x,_,post),start in zip(POSTS,(30,18)):
            if v>=start:row[x:x+len(post)]=post
        # Both sockets lie on one ray, displaced 24 across and 12 up.
        for at,level in ((120,40),(144,28)):
            if v==level-2:row[at:at+5]=bytes([1,shine,light,light,light])
            if v==level:row[at:at+5]=bytes([1,light,light,light,mid])
            if v==level+2:row[at:at+5]=bytes([1,1,1,0,0])
        if v in (24,26):row[150:156]=bytes((mid,6,6,6,2,0))
        if v==24:row[147:150]=bytes([shine,light,light])
        if v==26:row[149]=light
        if v==28:row[149:156]=bytes(7)
        # Lay the cap over both post heads. Its shadow crosses the joints.
        for x in range(110,150):
            d=x+2*v-cap_line
            if 0<=d<len(head):
                row[x]=0 if d>=12 and row[x]!=SKY else head[d]
        if y==11:row[150:157]=bytes([shine,light,light,light,light,mid,6])
        if 12<=v<18:row[150:157]=grain
        if v==12:row[148:150]=bytes([shine,light])
        if v==16:row[148:150]=bytes([light,mid])
        if v==18:row[146:157]=bytes(11)
        if v==20:row[145:151]=bytes(POSTS[1][2][4:])
        if v==34:
            row[117:124]=POSTS[0][2][1:]
            row[110:116]=bytes([light,light,mid,shadow,1,0])
        if v==38:row[110]=SKY
        if v==36:row[110:116]=bytes([0,0,16,36,SKY,SKY])
        for j in range(y,stop):rows[j]=row.copy()
    for y in range(50,89):
        if y>=58:rows[y]=bytearray(160)
        for x,_,post in POSTS:rows[y][x:x+len(post)]=post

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
    # The raised portcullis hangs from the sloping lintel. Join the
    # five shafts to the crosspiece, in line with the live teeth below.
    for y in range(19,57):
        for x in (116,121,126,131,138):
            if y>=round(45-(x-107)*.5):
                rows[y][x:x+2]=bytes((42,63))
    sample(rows,19,48,(19,21,23,25,27,29,30,31,33,35,37,39,40,41,43,45,47))
    rows[57][115:149]=bytes([63])*34
    for y in range(58,111):
        row=rows[y]
        row[149:]=bytes([36]*3+[63]*5+[42]*3)
        if y<90:row[110:115]=bytes([36,36,63,63,63])
        if y>=102:
            x=(134,134,139,139,144,144,144,149,149)[y-102]
            row[133:x]=bytes([6])*(x-133)
            row[x:149]=bytes(149-x)

# Project the same blue door from the corridor and the reverse camera.
# u=0 is the near post. The head recedes down, the sill recedes up.
PANEL=(36,56,56,56,56,56,56,36)
def leaf(u,y,top,bottom):
    if y==bottom:return 42
    if y<top or y>bottom:return 36
    if y in (top,bottom-1):return 36
    if y in (top+5,bottom-6):return 58 if 0<u<7 else 36
    if u in (5,6) and y==(top+bottom)//2:return 63
    return PANEL[u]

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
                if y>=40:
                    for u in range(8):
                        if y>=40+u//3:line[144-u]=36 if y<44 else PANEL[u]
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
    # Mirror a single jamb assembly, including its lintel and returns.
    frames[:,56:105,13:15]=[56,63]
    frames[:,59:100,23:26]=[36,63,63]
    for u in range(8):
        x=15+u
        top=57+u//3
        sill=104-(u+1)//2
        frames[:,top-1:top+1,x]=36
        frames[:,sill:105,x]=36
        if not closed and not both:
            # Keep the threshold on the same diagonal in the open and
            # closed shot. Preserve Mariko's feet across the opening.
            gap=frames[:,99:sill,x]
            gap[(gap==SKY)|(gap==36)]=BLACK
        if closed:
            for y in range(top,sill+1):
                frames[:,y,x]=leaf(u,y,top,sill)
    frames[:,100:105,23:26]=36
    if both:
        # Rebuild both reveals from an unobstructed left opening. The
        # reverse HGR angle has a blue door and an extra white column
        # baked into the right side. Neither belongs to this shot.
        profile=frames[0,51:113,:30].copy()
        profile[10:45,15:23]=0
        profile[45:54,15:23]=36
        profile[54:,13:26]=36
        for y in range(96,106):
            profile[y-51,15:23]=0
            for u in range(8):
                bottom=104-(u+1)//2
                if y>=bottom:profile[y-51,15+u]=36
        for y in range(105,113):
            edge=max(0,12-3*(y-105))
            profile[y-51,:edge]=0
            profile[y-51,edge:]=36
        frames[:,51:113,130:]=profile[:,::-1]
        # Keep the guard walking through the opening on the left.
        for y in range(51,113):
            if 68<=y<101:continue
            frames[:,y,:30]=profile[y-51]
        frames[:,96:101,15:23]=profile[45:50,15:23]
