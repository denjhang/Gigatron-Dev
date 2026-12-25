"""The resident demo is a pad lesson. No changes to health, AI or RNG."""
import json
from disk import HERE

def playback():
    buttons={'.':0,'R':1,'L':2,'AB':192,'A':128,'UA':136,'DA':132,'B':64,'UB':72,'DB':68}
    route=bytearray()
    for token in (HERE/'showcase.txt').read_text().split():
        key,n=token.split('*')
        assert int(n)>0
        route.extend(bytes([buttons[key]])*int(n))
    assert route[0]==0
    return bytes(route)

def travel():
    """Source action number -> lesson action, excluding replanned fights."""
    return {src+i:dest+i for dest,src,length in json.loads((HERE/'showcase.json').read_bytes())
            for i in range(length)}
