"""Six hand-pixelled falcon poses at the original flight and attack anchors."""
# White hood, dark eye, hooked bill and two separate claws. The opposite
# direction has its own centre in HGR. Mirror around those paired bounds.
FLIGHT=(
(62,76,101,[
'            bbb',
'          bbbbbbb',
'         bbbbbbbbbb',
'        bbbbbbbbbbbbb',
'        bbbbbbbbbbbbbbbbb',
'       bbbbbbbbbbbbbbb',
'       bbbbbbbbbbbbbbbbb',
'       bbbbbbbbbbbb  bbb',
'   wwwbbbbbbbbbbb',
'  w wwwbbbbbbbbbbbb',
' rrwwwwwbbbbbbbbbbbbb',
' r  wwwwwbbbbbbbbbbbbbb',
'       wwwbbbbbb  bbbbbbbb',
'          w  w       bbbb',
'         rr rr',
'          r  r']),
(70,76,101,[
'   www  bbbbbbbbb',
'  w wwwbbbbbbbbbbbb',
' rrwwwwwbbbbbbbbbbbbb',
' r  wwwwwbbbbbbbbbbbbbbbb',
'       wwwbbbbbbbbbbbbbbbb',
'          w  w   bbbbb',
'         rr rr',
'          r  r']),
(70,76,102,[
'   www  bbbbbbb',
'  w wwwbbbbbbbbbbb',
' rrwwwwwbbbbbbbbbbbb',
' r  wwwbbbbbbbbbbbbbbb',
'      bbbbbbbbbbbbbbbbbbb',
'     bbbbbbbbbbb  bbbbb',
'    bbbbbbbbbbbb',
'   bbbbbbbbbbbb',
'  bbbbbbbbbbbb',
' bbbb bbbbb b',
' bb  bbb b',
'b   bb']),
(64,78,100,[
'                bbb',
'            bbbbbbbbbb',
'         bbbbbbbbbbbbbbbb',
'       bbbbbbbbbbbbb',
'   wwwbbbbbbbbbbbbbbbb',
'  w wwwbbbbbbbbbb',
' rrwwwwwbbbbbbbb',
' r   wwwbbbbbbbbb',
'        wbbbbbbbbbb',
'       wwwbbbbbbbbbbb',
'      ww w  bbbb  bbbbbbb',
'    rr  ww           bbb',
'     r rr',
'        r']),
(66,77,95,[
'         bbb',
'        bbbbbb',
'       bbbbbbbbb',
'     bbbbbbbbbbbb',
'   wwwbbbbbbbbbbb',
'  w wwwbbbbbbbbbbb',
' rrwwwwwbbbbbbbbbbb',
' r    wwbbbbbbbbbbbb',
'     ww  bbbbbbbbbbbb',
'   rr w  bbbbbbbbb bb',
'    r ww bbbbbbbb   b',
'     rr   bbbbbbb',
'      r    bbbbb',
'           bb bb',
'           b  b',
'              b']),
(62,76,107,[
'                bbbb',
'              bbbbbbbbbb',
'           bbbbbbbbbbbbbbbb',
'          bbbbbbbbbbbbbbbbbbbbbb',
'     www bbbbbbbbbbbbbbbbbbb',
'    w wwwbbbbbbbbbbbbbbbbb',
'   rrwwwwwbbbbbbbbbbbbbbbbbb',
'   r   wwwbbbbbbbbbb',
'       wwwbbbbbbbbbbb',
'   w  wwwbbbbbbbbbbb',
' rrwwww  bbbbbbbbb',
'  r    bbbbbbbbb',
'   wwwwbbbbbbbbbbb',
' rrww    bb  bbbbbbb',
'  r      b     bbbbbbb',
'                  bbbbb',
'                     bb'])
)

def falcon(a,lo):
    top,left,right,rows=FLIGHT[lo%15]
    a[:]=0
    for i,line in enumerate(rows):
        dots=[{' ':0,'w':63,'r':7,'b':56}[c] for c in line]
        if lo<15:a[top+i,left:left+len(dots)]=dots
        else:a[top+i,right+1-len(dots):right+1]=dots[::-1]
