"""Hand-pixelled replacements for high-frequency HGR fields at 160x120.
Only used for native game art. Never mutate the source or audit reference.
Coordinates match the playfield projection: HGR y=153..180 is y=89..110.
"""
SKY, WHITE, BLACK = 56, 63, 0
STONE, CEDAR, INDIGO = 42, 6, 36
SNOW_SHADE = 58
# The flat, broken rim and the asymmetrical snow line are deliberately
# wider than a dot. Offsets are from the centre of the summit.
RIDGE = (
    (-3,  3, ()),
    (-4,  4, ()),
    (-5,  5, ()),
    (-6,  6, ()),
    (-7,  7, ()),
    (-8,  8, ()),
    (-9,  9, ()),
    (-10,10, ()),
    (-11,11, ()),
    (-12,12, ()),
    (-14,13, ((-3,-2),)),
    (-15,15, ((-5,-2),(5,6))),
    (-17,17, ((-7,-3),(0,1),(5,7))),
    (-19,19, ((-10,-4),(-1,1),(6,9))),
    (-21,21, ((-14,-5),(-3,1),(7,11))),
    (-24,24, ((-18,1),(8,14))),
    (-27,27, ((-22,1),(9,18))),
    (-30,30, ((-26,2),(10,23))),
    (-34,34, ((-30,3),(11,28))),
)
def sky_row(y,c):
    row=bytearray([SKY])*160
    if 31<=y<=49:
        lo,hi,gaps=RIDGE[y-31]
        row[c+lo:c+hi+1]=bytes([WHITE])*(hi-lo+1)
        for a,b in gaps:row[c+a:c+b]=bytes([SKY])*(b-a)
        # Thin shade on the lee side and one crack in the crater lip.
        if 33<=y<=41:row[c+hi-1:c+hi+1]=bytes([SNOW_SHADE])*2
        if y==31:row[c+1]=SNOW_SHADE
    return row

def draw(rows,scene):
    a=list(map(bytearray,rows))
    def line(y,l,r,v):a[y][l:r]=bytes([v])*(r-l)
    if scene in (1,15,16):
        # Summit, black railing and its white upper edge. Preserve the
        # cliff opening on the left until it scrolls off the screen.
        start=52 if scene==15 else 0
        posts={1:[16,84,152],15:[52,120],16:[52,120]}[scene]
        for y in range(58):
            a[y]=sky_row(y,101 if scene==15 else 81)
            if y>=50:line(y,start,160,WHITE if y in (50,55) else SKY if y in (53,54) else BLACK)
            if y>=47:
                for x in posts:
                    line(y,x,x+4,BLACK)
                    if y not in (51,52,56,57):a[y][x+4]=WHITE
        if scene==15:
            # The original alternates dark and cyan rows below the
            # horizon. Flatten the distant haze right up to the cliff.
            for y in range(58,89):
                line(y,0,52,INDIGO)
                line(y,52,160,BLACK)
        if scene==16:
            # Roof in ten stepped courses. Reserve separate video rows
            # for the summit rather than merging arbitrary mountain rows.
            for y in range(3,32):
                x=158-2*((y-3)//2)
                line(y,x,min(x+10,160),BLACK)
                line(y,x,min(x+6,160),WHITE)
                if x+13<160:line(y,x+13,min(x+17,160),WHITE)
            for y in range(31,90):
                line(y,137,146,BLACK)
                line(y,138,140,WHITE)
                line(y,140,144,CEDAR)
                a[y][140]=7
    elif scene in (2,17,18):
        left,right={2:(0,160),17:(48,160),18:(0,103)}[scene]
        c={2:81,17:106,18:44}[scene]
        for y in range(30,48):
            a[y][left:right]=sky_row(y,c)[left:right]
            if y in (30,39,40):line(y,left,right,0 if y==39 else WHITE)
            for x in range(44 if scene==2 else left+44,right,46):
                line(y,x-3,x,BLACK)
                if y!=39:a[y][x]=WHITE
    if scene==19:
        # The upper portion of the doorway sits above both actor buffers.
        # Align the lintel with the jambs at x=135 and 145.
        for y in range(34,58):
            line(y,127,160,BLACK)
            if y<40:
                x=145-(y-34)*3
                line(y,x,x+6,WHITE)
                line(y,x+6,min(155,x+9),SKY)
            if y>=36:line(y,145,148,WHITE)
            if y>=37:line(y,137,145,SKY)
            if y>=39:line(y,135,136,WHITE)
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
        if scene==16 and y<=101:
            r=min(160,136+(y-89)*2)
            line(y,r,min(160,r+10),BLACK)
            if r+10<160:line(y,r+10,160,color)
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
    return out.tobytes()
