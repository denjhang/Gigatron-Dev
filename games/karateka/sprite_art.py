"""Remove ground dither baked into Apple sprite masks, before compression."""
import numpy as np

def clean_pose(pixels, key):
    kind,lo,_=key
    # The source cell is rendered at one HGR phase. On the Apple II a
    # shifted drawing address would compensate for the alternate phase.
    # Keep the bicolour captain's red mask distinct from his blue hands.
    if 1<=kind<=7:
        swap = lo in (7,8,11,12,13,26,29,35,36,39,41)
        if kind!=1 and swap:
            return pixels.translate(bytes.maketrans(bytes((7,56)),bytes((56,7))))
        return pixels
    a=np.frombuffer(pixels,'u1').copy().reshape(120,160)
    if kind==0 and lo not in (18,19):
        # Draw the lower silhouette at final resolution. The cuffs stop
        # above the contact shadow. Never map detached HGR dots to white.
        if lo in (7,39):
            a[93:96]=0
            x=69 if lo==7 else 68
            a[93,x:x+4]=63
            a[94,x+1:x+3]=21
            a[95,x+1:x+5]=21
        elif lo>=34:
            # Each tuple is (start x, exclusive end x, colour).
            # The trailing leg folds behind the thigh in 35 and 36.
            def row(y,*runs):
                a[y]=0
                for x,r,c in runs:a[y,x:r]=c
            if lo==40:
                row(92,(65,69,63),(73,76,63))
                row(93,(64,68,63),(74,77,21))
                row(94,(64,67,21))
                row(95,(65,68,21))
            if lo==34:
                a[84,80]=0
                row(91,(66,71,63),(83,86,63))
                row(92,(65,69,63),(83,85,21))
                row(93,(64,68,63),(83,87,21))
                row(94,(64,66,21))
                row(95,(65,68,21))
            if lo==35:
                a[84,80]=0
                a[87:91,60:70]=0
                a[87:89,67:70]=21
                a[89,67:69]=21
                row(93,(89,92,21))
                row(94,(89,94,21))
            if lo==36:
                a[86:90,65:71]=0
                a[86:88,69:71]=21
                a[88,69:71]=21
                row(94,(82,85,21))
                row(95,(82,87,21))
            if lo in (37,38):
                row(92,(65,70,63))
                row(93,(65,69,63))
                row(94,(65,67,21))
                row(95,(65,69,21))
            if lo==41:
                row(93,(59,62,21),(70,73,63))
                row(94,(70,73,21))
                row(95,(70,75,21))
            # Only interior phase pixels that still touch the leg.
            foot=a[84:96]
            foot[(foot==7)|(foot==56)]=63
        else:
            feet=a[91 if lo==17 else 90:96]
            feet[(feet==7)|(feet==56)]=21
    if kind==9 and lo in (*range(6),*range(15,21)):
        from falcon import falcon
        falcon(a,lo)
    if kind==9 and lo in (32,33,36):
        # $1EB9 draws the blue floor as part of the princess cell.
        # It belongs to the continuous background of the GT room.
        feet=a[89:96]
        feet[feet==56]=0
    if kind==9 and lo==30:
        # Preserve the five bottom tip pixels inside the 44-row strip.
        for x in np.flatnonzero(a[102:].any(axis=0)):
            a[101,x]=a[102:,x].max()
        a[102:]=0
    if kind==9 and lo==31:
        # Draw the top in scenery; leave the body in the movable atlas.
        a[:58]=0
        a[a==7]=56
        # The jambs share their cross section with the lintel. Close
        # the void at the hinge and trace a single continuous threshold.
        a[58:90,75:88]=[63,63,56,56,56,56,56,56,56,56,63,63,56]
        a[90:99,75:88]=0
        for x in range(13):
            end=90+x//2
            a[90:end,75+x]=56 if 1<x<10 or x==12 else 63
            # Half-step between the horizontal runs on the bevel.
            a[end,75+x]=63
            if 2<=x<=9:a[end-1,75+x]=58 if x%2==0 else 56
    if kind==8:
        # Two phases of a walking step invert orange and blue on HGR.
        if lo in (26,29):
            colored=(a==7)|(a==56)
            a[colored]^=63
        # A phase cut through a solid trouser leg is exactly one row
        # high. Only bridge it where both neighbouring rows carry cloth.
        if lo in (2,3,4,14,15,20,21,22,23):
            part=a[78:92]
            part[(part==0)&(a[77:91]==7)&(a[79:93]==7)]=7
        # Where the mask ORed the ground across both ankles, rebuild
        # the negative space from adjacent undamaged outlines.
        if lo in (5,6,14,15,20,21,22,23,24,25,30,31,32,33):
            for y in (90,91,93):
                prev,nxt=(89,92) if y<92 else (92,94)
                def gap(row):
                    x=np.flatnonzero(a[row])
                    if len(x)<2:return None
                    k=int(np.argmax(np.diff(x)))
                    if x[k+1]-x[k]<2:return None
                    return int(x[k]+1),int(x[k+1])
                b,c=gap(prev),gap(nxt)
                if not b:continue
                if not c:c=b
                l,r=(round((u*(nxt-y)+v*(y-prev))/(nxt-prev)) for u,v in zip(b,c))
                part=a[y,l:r]
                part[part==7]=0
    return a.tobytes()
