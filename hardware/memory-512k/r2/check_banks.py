"""Behavioral checks for a proposed V7-compatible RAM adapter. No electrical simulation."""
from itertools import product

def ctl(b, n, code):
    # Abstract actions at the end of a valid CTRL, not timing of real clocks.
    lo = code & 255
    if lo & 12:
        return lo >> 6, 0 if lo & 3 == 3 else n
    if lo == 0xf0:
        return b, code >> 12
    return b, n

def addr(a, b, n, zp):
    # GAL2 supplies enable; new GAL drives the four high address pins.
    enable = (a >> 15) ^ (zp and (a & 0x7f80) == 0x80)
    b0,b1 = b & 1, b >> 1
    lo = int(b0 or (not b1 and n & 1))
    hi = int(b1 or (not b0 and (n >> 1) & 1))
    upper = (n & 12) if not (b0 or b1) else 0
    return (a & 32767) | ((upper | hi << 1 | lo) << 15 if enable else 0)

def check():
    if not __debug__:
        raise RuntimeError('Run without -O to enable checks')
    total = 0
    for a,b,zp in product(range(65536),range(4),(False,True)):
        expected = a ^ (0x8000 if zp and (128 <= a <= 255 or 0x8080 <= a <= 0x80ff) else 0)
        ref = (expected & 32767) + (b*32768 if expected >= 32768 else 0)
        assert addr(a,b,0,zp) == ref
        total += 1
    print('V7 mapping with N=0:',total)
    for code in range(65536):
        b,n=ctl(2,13,code)
        if code & 255 == 0xf0:
            assert (b,n)==(2,code>>12)
        elif code & 12:
            assert (b,n)==((code>>6)&3,0 if code & 3 == 3 else 13)
        else:
            assert (b,n)==(2,13)
    print('CTRL classification for starting B=2,N=13:',65536)
    total=0
    for n in range(16):
        b,ext=ctl(2,0,n<<12|0xf0)
        assert (b,ext)==(2,n)
        b,ext=ctl(b,ext,0x3c)
        for a in range(0x8000,0x10000):
            assert addr(a,b,ext,False)==n*32768+(a&32767)
            total+=1
        for spi in (0x3c,0x38,0x34,0x39,0x35,0x803c):
            b,ext=ctl(b,ext,spi)
            assert (b,ext)==(0,n)
        b,ext=ctl(b,ext,0x7c)
        assert addr(0x8800,b,ext,False)==0x8800
        b,ext=ctl(b,ext,0x3c)
        assert addr(0x8800,b,ext,False)==n*32768+0x800
        assert ctl(b,ext,0x007f)==(1,0)
    print('Upper-window addresses across all banks:',total)
    print('PASS: bank retention, example SPI controls, video switch and reset (logic only)')
if __name__=='__main__':
    check()
