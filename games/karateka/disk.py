"""Reconstruct the six Apple II address spaces from the local DOS-order DSK."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'build' / 'karateka'
SHA = '4399db1c5469299f6a519abd890456ba1bbba70596d72096f1db4a84e5669370'


def read_disk():
    with ZipFile(HERE.parent / 'Karateka (1984)(Broderbund).zip') as z:
        name, = [s for s in z.namelist() if s.lower().endswith('.dsk')]
        if z.getinfo(name).file_size != 35 * 4096:
            raise ValueError('Expected a 35-track Apple II disk')
        disk = z.read(name)
    if sha256(disk).hexdigest() != SHA:
        raise ValueError('This loader map is specific to the Broderbund DSK')
    return disk


def images(disk):
    # Boot $B715 reads tracks 1..10, sector 15 first, high page first.
    # $2100 copies 28..3F to A8..BF and 20..27 to 00..07.
    def stream(track, sector=15):
        while track < 35:
            yield track * 16 + sector
            if sector == 0:
                track += 1
            sector = (sector - 1) % 16

    pages = dict(zip(range(0xa7, 7, -1), stream(1)))
    for scene in range(6):
        if not scene:
            for i in range(32):
                pages[i if i < 8 else i + 160] = pages[32+i]
            for i in range(32, 96):
                pages.pop(i)
        else:
            # $BE95 and $B765 read two display pages, then a scatter list.
            start = 0x900 + scene * 256
            track, other, sector = disk[start:start+3]
            pages.update(zip(range(95, 31, -1), stream(track)))
            for dest, block in zip(disk[start+3:start+256], stream(other, sector)):
                if not dest:
                    break
                pages[dest] = block
            for i in range(8):
                pages[i] = pages[160+i]
            for i in range(32):
                pages[160+i] = pages[64+i]
                if scene == 1:
                    pages[32+i] = pages[64+i]
                elif scene == 3 and i:
                    # Gate loader $0151 is CPX #$EE, not BNE. Its fill stops
                    # after $4000-$40FF, leaving 31 copied pages intact.
                    pass
                elif scene == 4:
                    pages.pop(32+i, None)
                    pages.pop(64+i, None)
                elif scene == 5:
                    pages[64+i] = pages[32+i]
                else:
                    pages.pop(64+i, None)
        ram = bytearray(65536)
        ram[0x2000:0x6000] = b'\x80' * 16384
        for page, sector in pages.items():
            ram[page*256:page*256+256] = disk[sector*256:sector*256+256]
        # The relocated loader modifies the high bytes of its own indexed
        # operands. They survive in the stack page even after the last JMP.
        if not scene:
            patches={4:64,7:192,0x1e:96,0x3c:33,0x3f:1,0x59:64}
        elif scene==4:
            patches={6:64,0x24:161,0x27:1,0x3f:96,0x42:192,0x59:96}
        else:
            patches={0x10:161,0x13:1,0x2b:96,0x2e:192}
            if scene==1: patches[0x31]=64
            elif scene==5: patches.update({0x41:64,0x44:96})
            else: patches[0x45]=65 if scene==3 else 96
        for offset,value in patches.items():
            ram[256+offset]=value
        yield bytes(ram), pages.copy()


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True, parents=True)
    for n,(m,p) in enumerate(images(read_disk())):
        print(n, m[0xd0:0xd3].hex(), m[0x1e5:0x1eb].hex(),m[0xbffa:0xc000].hex(),
              m[0x250:0x260].hex(),m[0x2b4:0x2c4].hex(),m[0xb700:0xb710].hex())
        (OUT/f'{n}.ram').write_bytes(m)
