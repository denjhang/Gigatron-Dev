"""Composite the palace film at 160 x 120, using one-based Apple page numbers."""
import numpy as np

def robe(frame,pose,cx):
    # Preserve the original six-dot shoulders, tapered waist and hem.
    # Use a clean pose so Mariko can pass behind the robe.
    skirt=pose[89:102,cx-7:cx+8]
    ink=(skirt==7)|(skirt==63)
    frame[89:102,cx-7:cx+8][ink]=skirt[ink]
    # The original waist is four dots across, one row above the skirt.
    mid=cx-1 if cx==104 else cx
    frame[85,mid-1:mid+3]=2
    # Mirror the half-pixel centre of the back in the reverse angle.
    frame[78:82,mid-2:mid+4]=7
    frame[78:82,mid:mid+2]=63
    frame[79:81,mid-1:mid+3]=63


def join_sleeves(frame,cx,reverse,raised):
    # Work in the same orientation for the two camera angles. The
    # falcon tail reaches row 80. The cuff turns under it into the robe.
    arm=frame[:,cx-12:cx+13]
    if reverse:arm=arm[:,::-1]
    arm[81,6:9]=(63,63,7)
    arm[82,5:8]=(63,63,7)
    # Fill only the seam between the outstretched sleeve and its red
    # shoulder. The lower poses meet the robe one row further down.
    arm[79:81,19]=63
    if raised:
        arm[78,19:21]=(7,63)
        arm[80,20]=63
    else:
        arm[81,18]=63


def walk_cycle(source):
    # Pages 297..300 are a complete walk in the clear on the room side.
    # Reference by the first white pixel in the hair, not by the moving
    # skirt edge. Blue pixels in this crop belong to the original floor.
    cycle=[]
    for n in range(297,301):
        cell=source[n-1,74:101,26:42].copy()
        anchor=int(np.flatnonzero(cell[0]==63)[0])
        cell[cell==56]=0
        cycle.append((cell,anchor))
    return cycle


def mariko(frame,cycle,n,x,far):
    cell,anchor=cycle[(n-297)%4]
    y,u=np.nonzero(cell)
    col=x+u-anchor
    # At the far post the dress is in front. Use a cool separator to
    # keep the white cloth legible against the white stone at contact.
    for j in range(27):
        line=col[y==j]
        if not len(line):continue
        left,right=line.min(),line.max()
        # Suppress the white sliver inside the face and the hollows in
        # the dress. Let the sleeve and hair occlude the rear jamb.
        if 3<=j<=11:right=max(x+2,right)
        start=max(far,left-1)
        end=min(far+3,right+2)
        if start<end:frame[74+j,start:end]=36
    frame[74+y,col]=cell[y,u]


def palace_passage(out,source):
    cycle=walk_cycle(source)
    # Mariko crosses behind Akuma before walking into the right opening.
    # Uncover the actual sleeve gesture and bird from unobstructed pages.
    for n in range(233,287):
        frame=out[n-1]
        frame[66:96,75:134]=0
        frame[96:106,75:134]=36
        frame[66:96,137:145]=0
        frame[96:101,137:145]=36
        frame[100:106,134:137]=36
        if n<=238:
            cell=source[n-1,74:101,78:90]
            mask=(cell==63)|(cell==7)
            frame[74:101,78:90][mask]=cell[mask]
        else:
            x=85+round((n-238)*55/48)
            mariko(frame,cycle,n,x,134)
        # The near post is the foreground on this side of the cut.
        frame[66:105,145:147]=[63,56]
        frame[105,145:147]=36
        arm=233 if n<=234 or n>=284 else 235 if n in (235,283) else 236
        top=source[arm-1,66:89,90:129].copy()
        bird=233 if n<243 else 243 if n<252 else 263 if n<264 else 286
        top[:13,:13]=source[bird-1,66:79,90:103]
        # Turning head, with the hair of the passing figure excluded.
        top[5:10,13:18]=source[n-1,71:76,103:108]
        mask=top!=0
        frame[66:89,90:129][mask]=top[mask]
        robe(frame,source[232],104)
        join_sleeves(frame,104,False,arm==236)
    # The reverse shot already contains an empty doorway after she
    # clears it. Use that floor and threshold, then draw the same walk.
    room=out[311,70:105,13:40].copy()
    for n in range(287,297):
        frame=out[n-1]
        frame[70:105,13:40]=room
        x=20+round((n-287)*13/10)
        mariko(frame,cycle,n,x,23)
        frame[70:105,13:15]=[56,63]


def court(index,out,source):
    if index==15:
        palace_passage(out,source)
    if index in (7,10):
        for i,frame in enumerate(out):
            # Mirrored reverse shot of the same outfit. The guard always
            # stays in the opposite half of the room.
            frame[96:106,88:111]=36
            robe(frame,source[0],99)
            join_sleeves(frame,99,True,14<=i<33)
            # The guard uses the same rear jamb. At the two crossings
            # restore the ink of the moving pose in front of the post.
            if i in (7,8,9,10,25,26,27,28):
                ink=source[i,71:99,23:26]
                region=frame[71:99,23:26]
                region[ink==63]=63
                region[ink==7]=7
