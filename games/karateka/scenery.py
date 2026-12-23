"""Hand-pixelled replacements for high-frequency HGR fields at 160x120.
Only used for native game art. Never mutate the source or audit reference.
Coordinates match the playfield projection: HGR y=153..180 is y=89..110.
"""
SKY, WHITE, BLACK = 56, 63, 0
STONE, CEDAR, INDIGO = 42, 6, 36
# Keep the original stepped outline, including the thin fork in the
# west gully. Offsets are relative to the summit, cut ends exclusive.
RIDGE=(
    (-2,2,()),(-3,3,()),(-4,4,()),(-5,5,()),(-6,6,()),(-7,7,()),
    (-8,8,()),(-9,9,()),(-10,10,((-5,-4),)),
    (-11,11,()),(-12,12,((-6,-4),)),(-14,14,((-7,-4),(5,6))),
    (-16,16,((-9,-4),(-2,-1),(5,7))),
    (-18,18,((-12,-3),(-2,0),(6,9))),
    (-20,20,((-14,0),(7,12))),
    (-22,22,((-15,1),(7,15))),
    (-24,24,((-16,1),(8,17))),
    (-26,26,((-17,2),(8,21))),
    (-28,28,((-18,2),(9,23))),
)

def sky_row(y,c):
    row=bytearray([SKY])*160
    if not 31<=y<=49:return row
    west,east,cuts=RIDGE[y-31]
    left,right=c+west,c+east
    if y==31:
        row[left:right+1]=bytes((41,21,21,21,41))
        return row
    row[left:right+1]=bytes([WHITE])*(right-left+1)
    # Narrow blue fringe on the outer contour only. Keep the rock
    # visible on the shaded side and leave the inner snowfields white.
    row[left]=58 if y<41 else 37
    row[right]=41 if y==32 else 21
    if 41<=y<49:
        row[left-1]=row[right+1]=57
    for begin,end in cuts:
        row[c+begin:c+end]=bytes([SKY])*(end-begin)
        if end-begin>=2:row[c+end-1]=BLACK
    return row


def snow_course(y,centre,height):
    # A shared pair must keep the actual fork at row 44 and the nick at
    # row 39. Averaging two rows used to fill in those narrow details.
    if height==2 and y in (41,43):y+=1
    row=sky_row(y,centre)
    if height==2 and 31<y<41:
        west,east,_=RIDGE[y-31]
        row[centre+west-1]=57
        row[centre+east+1]=41
    return row


def draw(rows,scene):
    a=list(map(bytearray,rows))
    def line(y,l,r,v):a[y][l:r]=bytes([v])*(r-l)
    if scene in (1,15,16):
        # Summit, black railing and its white upper edge. Preserve the
        # cliff opening on the left until it scrolls off the screen.
        start=52 if scene==15 else 0
        posts={1:[16,84,152],15:[52,120],16:[52]}[scene]
        for y in range(58):
            a[y]=sky_row(y,101 if scene==15 else 81)
            if y>=50:line(y,start,160,WHITE if y in (50,55) else SKY if y in (53,54) else BLACK)
            if y>=47 and scene!=1:
                for x in posts:
                    line(y,x,x+4,BLACK)
                    if y not in (51,52,56,57):a[y][x+4]=WHITE
        if scene==1:
            a[37]=snow_course(37,81,2)
            a[38]=a[37].copy()
        if scene==15:
            # Reserve five pages for the teaching strip. Use exactly
            # the same grouped summit rows during the climb and play.
            for y in (35,37,39,41):
                a[y]=snow_course(y,101,2)
                a[y+1]=a[y].copy()
            # The original alternates dark and cyan rows below the
            # horizon. Flatten the distant haze right up to the cliff.
            for y in range(58,89):
                line(y,0,52,INDIGO)
                line(y,52,160,BLACK)
        if scene==16:
            from portal import torii
            torii(a,snow_course)
    elif scene in (2,17,18):
        left,right={2:(0,160),17:(48,160),18:(0,103)}[scene]
        c={2:81,17:106,18:44}[scene]
        for y in range(30,48):
            height=2 if scene!=2 and y in (31,33,35,37,41,43,45) else 1
            a[y][left:right]=snow_course(y,c,height)[left:right]
            if y in (30,39,40):line(y,left,right,0 if y==39 else WHITE)
            if scene==2:continue
            for x in range(left+44,right,46):
                line(y,x-3,x,BLACK)
                if y!=39:a[y][x]=WHITE
    # Dark HGR rows are part of a colour field. Reconstruct that field
    # before stamping feet and bars. Keep silhouette pixels at the edges.
    color=STONE if scene in (1,15,16) else CEDAR if scene in (2,17,18) else INDIGO
    top=90 if scene in (2,17,18) else 89
    for y in range(top,111 if color!=INDIGO else 112):
        l,r=0,160
        if scene==15:
            # Two projecting ledges. Cover the entire sea/rock interval,
            # not a two-dot diagonal that breaks up when the camera moves.
            ledge=((36,36),(35,39),(34,42),(34,46),(34,50),(34,52),
                   (34,53),(34,51),(33,47),(32,42),(30,36),(29,32),(27,28),
                   (26,26),(26,26),(24,28),(24,28),(24,28),(24,37),(24,37),
                   (24,37),(24,37))
            sea,l=ledge[y-89]
            line(y,0,sea,INDIGO)
            line(y,sea,l,BLACK)
        if scene==16 and y<=110:
            line(y,0,160,STONE)
            for x,base,wid in [(116,90,8),(141,99,10)]:
                if y<=base:
                    line(y,x,x+wid,BLACK)
                    line(y,x,x+2,WHITE)
                    line(y,x+2,x+wid-1,CEDAR)
                    a[y][x+2]=7
                    a[y][x+wid-2]=2
                else:
                    start=min(160,x+2*(y-base-1))
                    if y<102:
                        line(y,start,min(160,start+wid),BLACK)
                        if start<160 and (x==116 or start>=x+wid):a[y][start]=21
                        if start+wid<=160:a[y][start+wid-1]=21
            continue
        if scene==17:
            l=max(0,36-(y-90)*2)
            if l:
                line(y,l,l+2,BLACK)
                l+=2
        if scene==18:
            r=110+2*(y-90)
            line(y,r,149,BLACK)
        if scene in (3,4,13,14,19):
            l,r=6,154
            if y>=95:l,r=0,160
        line(y,l,r,color)
    if scene==17:
        from portal import entry
        entry(a)
    if scene==18:
        from portal import grille
        grille(a)
    if scene in (3,4,13,14,19):
        from portal import palace
        palace(a,scene)
    return [bytes(row) for row in a]

def movie_art(index,source):
    """Resolve the broad HGR dither fields. Preserve masks and outlines.
    Each film row uses a different projection from the native duel.
    """
    import numpy as np
    src=np.frombuffer(source,dtype='u1').reshape(-1,120,160)
    out=src.copy()
    if index==11:
        from climb_art import climb
        return climb(draw([bytes(160)]*120,15),len(src))
    for i,a in enumerate(out):
        if index==15:
            if i<232 or i>=510:continue
            kind=1 if i>=344 else 3 if i<286 else 4
        elif index in (16,17,18,19,22):kind=1
        elif index in (20,21):kind=2
        elif index in (7,10):kind=3
        elif index in (5,8,9):kind=4
        else:continue
        if kind==1:
            # The blue and orange portions of the stone change phase
            # every HGR line. Use the paired rows to find the cliff lip.
            # Preserve the black silhouette and coloured contact pixels.
            wall=0
            if a[73,0]==SKY:
                wall=int(np.argmax(a[73]!=SKY))
                if wall>=60:wall=0
            if wall:
                haze=a[70:96,:wall]
                haze[(haze==SKY)|(haze==BLACK)]=INDIGO
            if wall:
                lip=a[95,:wall]
                lip[lip==7]=INDIGO
            for y in range(96,113):
                row=a[y]
                l=0
                if wall:
                    sea,edge=((32,33),(31,36),(30,39),(30,42),(30,45),
                              (30,43),(29,39),(28,35),(26,31),(25,27),
                              (24,24),(23,23),(23,25),(22,27),(22,30),
                              (22,34),(22,39))[y-96]
                    sea=max(0,wall-45+sea)
                    l=max(0,wall-45+edge)
                if wall:
                    region=row[:wall]
                    region[(region==7)|(region==SKY)|(region==0)]=STONE
                    row[:sea]=INDIGO
                    row[sea:l]=BLACK
                # White clothes and black cut-outs are not pavement.
                ink=SKY if y%5 in (3,4) else 7
                r=row[l:]
                mask=r==ink
                # Keep accents in the pillars and the fighter's colours.
                if y<102:
                    keep=np.maximum.accumulate(np.where(~mask,np.arange(len(r)), -10))
                    broad=(np.arange(len(r))-keep)>=3
                    mask&=broad|np.roll(broad,-1)|np.roll(broad,-2)
                r[mask]=STONE
            # Painted timber uses a thin highlight, a solid core and a
            # dark edge. Only join repeated horizontal cuts in a post.
            wood=a[21:96]==7
            for x in np.flatnonzero(wood.sum(axis=0)>=10):
                yy=np.flatnonzero(wood[:,x])+21
                if yy[-1]-yy[0]<14:continue
                for y,z in zip(yy,yy[1:]):
                    if z-y<=4:
                        span=a[y:z+1,x]
                        span[(span==0)|(span==7)]=CEDAR
        elif kind==2:
            # Ochre gallery. Locate both sides of a dark row from its
            # nearest lit neighbour so the descending ironwork stays dark.
            orange=a==7
            for y in range(96,113):
                indices=[k for k in range(max(y-2,96),min(y+3,113)) if k%5 not in (3,4)]
                mask=np.logical_or.reduce(orange[indices])
                mask[:118]=True
                a[y,mask&((a[y]==0)|(a[y]==7))]=CEDAR
        else:
            # Interior landings have blue stipple and black drop-offs.
            # Interpolate the edge of the landing, not the sprite pixels.
            stop=114 if kind==3 else 109
            blue=a==SKY
            for y in range(96 if kind==3 else 97,stop):
                pins=[k for k in range(96,stop+1) if k%5 in (3,4) and blue[k].sum()>5]
                near=min(pins,key=lambda k:abs(k-y))
                mask=blue[near].copy()
                if y>=100:
                    other=sorted(pins,key=lambda k:abs(k-y))[1]
                    mask|=blue[other]
                a[y,mask&((a[y]==0)|(a[y]==SKY))]=INDIGO
    from portal import movie_jambs
    if index==15:
        movie_jambs(out[232:286],both=True)
        movie_jambs(out[286:319])
        movie_jambs(out[319:344],closed=True)
    if index in (7,10):movie_jambs(out,both=True)
    if index in (8,9):movie_jambs(out,closed=True)
    if index in (7,10,15):
        from court import court
        court(index,out,src)
    return out.tobytes()
