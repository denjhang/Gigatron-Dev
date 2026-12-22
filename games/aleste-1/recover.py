"""Create a compilable, symbolized view of both user-supplied MIDlets."""
from pathlib import Path
import hashlib
import re
import subprocess
from zipfile import ZipFile
from struct import pack, unpack_from

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/aleste-java'
TOOLS = OUT / 'tools'
CFR = TOOLS / 'cfr-0.152.jar'
NAMES = dict(zip('bcdef', ['AlesteMidlet','Game','Device','Sprite','Actor']))


def rename(data):
    # A field and a type may have the same spelling. Give classes their own
    # Utf8 entries before calling CFR. Keep String constants and member names.
    u2 = lambda i: unpack_from('>H',data,i)[0]
    cp = [None]
    pos = 10
    while len(cp)<u2(8):
        tag = data[pos]
        end = pos+1+(2+u2(pos+1) if tag==1 else
                     {3:4,4:4,5:8,6:8,7:2,8:2,9:4,10:4,11:4,12:4}[tag])
        cp.append(data[pos:end])
        if tag in (5,6):
            cp.append(b'')
        pos = end
    for i,b in enumerate(cp[:]):
        if not b:
            continue
        if b[0]==7:
            name = cp[int.from_bytes(b[1:],'big')][3:]
            if name.decode('ascii') in NAMES:
                new = NAMES[name.decode('ascii')].encode()
                cp[i] = b'\x07'+pack('>H',len(cp))
                cp.append(b'\x01'+pack('>H',len(new))+new)
        if b[0]==1 and b[3:4] in (b'L',b'[',b'('):
            new = re.sub(rb'L([bcdef]);',lambda m:b'L'+NAMES[m[1].decode()].encode()+b';',b[3:])
            cp[i] = b'\x01'+pack('>H',len(new))+new
    return data[:8]+pack('>H',len(cp))+b''.join(cp[1:])+data[pos:]


def signatures(b):
    # Old javac cannot parse Java 8 invokedynamic constants even in unused Code.
    # Replace those internal slots with harmless constants for signature reads.
    out = bytearray(b[:6]+b'\0\x32'+b[8:10])
    pos = 10
    index = 1
    while index<int.from_bytes(b[8:10],'big'):
        tag = b[pos]
        end = pos+1+(2+int.from_bytes(b[pos+1:pos+3],'big') if tag==1 else
                     {3:4,4:4,5:8,6:8,7:2,8:2,9:4,10:4,11:4,12:4,15:3,16:2,18:4}[tag])
        out.extend(b'\x03\0\0\0\0' if tag>=15 else b[pos:end])
        pos = end
        index += 2 if tag in (5,6) else 1
    return out + b[pos:]


def methods(data):
    """Read the exact JVM member name + descriptor pairs carrying Code."""
    u2 = lambda i: unpack_from('>H',data,i)[0]
    cp = {}
    pos,index = 10,1
    while index < u2(8):
        tag = data[pos]
        if tag==1:
            length=u2(pos+1)
            cp[index]=data[pos+3:pos+3+length]
            pos+=3+length
        else:
            pos+=1+{3:4,4:4,5:8,6:8,7:2,8:2,9:4,10:4,11:4,12:4,15:3,16:2,18:4}[tag]
        index+=2 if tag in (5,6) else 1
    pos+=8+2*u2(pos+6)
    result=set()
    for section in ('fields','methods'):
        count=u2(pos)
        pos+=2
        for _ in range(count):
            key=cp[u2(pos+2)]+cp[u2(pos+4)]
            attrs=u2(pos+6)
            pos+=8
            for _ in range(attrs):
                if section=='methods' and cp[u2(pos)]==b'Code':
                    result.add(key.decode('ascii'))
                pos+=6+unpack_from('>I',data,pos+2)[0]
    return result


def recover(version):
    work = OUT/version
    temp = work/'named'
    temp.mkdir(exist_ok=True)
    src = work/'recovered'
    dest = work/'compiled'
    dest.mkdir(exist_ok=True)
    files = []
    for obf, name in NAMES.items():
        path = temp/(name+'.class')
        path.write_bytes(rename((work/(obf+'.class')).read_bytes()))
        files.append(path)
    subprocess.run(['java','-Xmx512m','-jar',CFR,*files,'--outputdir',src,
                    '--extraclasspath',TOOLS/'freej2me-web.jar',
                    '--renameillegalidents','true','--renamedupmembers','true',
                    '--silent','true','--removeboilerplate','false',
                    '--hidebridgemethods','false','--liftconstructorinit','false',
                    '--outputencoding','utf-8'],check=True)
    for name in NAMES.values():
        path = src/(name+'.java')
        content = path.read_text('utf8')
        # The original anewarray is java/lang/String, and the element
        # read in the RMS upload encoder uses baload after a checkcast.
        content = content.replace('Object[] objectArray = new String[', 'String[] objectArray = new String[')
        content = content.replace('^ object[i % ((byte[])object).length]', '^ ((byte[])object)[i % ((byte[])object).length]')
        path.write_text(content,'utf8')
    subprocess.run(['javac','-J-Duser.language=en','-encoding','UTF-8','-g','-proc:none','-cp',TOOLS/'api.jar',
                           '-d',dest,*src.glob('*.java')],check=True)
    listing=[]
    for f in files:
        expected=methods(f.read_bytes())
        actual=methods((dest/f.name).read_bytes())
        if expected!=actual:
            raise ValueError((version,f.name,expected-actual,actual-expected))
        listing.extend(f.stem+'\t'+k for k in sorted(expected))
    (work/'methods.tsv').write_text('\n'.join(listing)+'\n','utf8')
    print(version,len(listing),'compiled JVM signatures match')
    return 0


if __name__=='__main__':
    if hashlib.sha256(CFR.read_bytes()).hexdigest()!='f686e8f3ded377d7bc87d216a90e9e9512df4156e75b06c655a16648ae8765b2':
        raise SystemExit('Unexpected CFR version')
    PLAYER = TOOLS/'freej2me-web.jar'
    if hashlib.sha256(PLAYER.read_bytes()).hexdigest()!='4b0bf929fd1bef8d3fd0c4d0f286ba9d1a7e7ba2b83914ec601f6c1559510130':
        raise SystemExit('Unexpected FreeJ2ME-Web version')
    # javac 6 needs pre-52 signatures. This jar is only a compile-time classpath.
    with ZipFile(PLAYER) as lib, ZipFile(TOOLS/'api.jar','w') as api:
        for n in lib.namelist():
            if n.endswith('.class'):
                b=lib.read(n)
                api.writestr(n,signatures(b))
    raise SystemExit(max(recover(v) for v in ('nokia102','english103')))
