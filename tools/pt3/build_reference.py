"""Build a local register dumper against the existing MinGW ZXTune wrapper build."""
from pathlib import Path
import subprocess,shlex,os,sys
converter = '--converter' in sys.argv
z=Path(os.environ['LIBZXTUNE']).resolve()
base=z/'win32_player/build'
obj=base/'CMakeFiles/zxtune_player.dir'
out=Path('build/ay-converter' if converter else 'build/ay-lab').resolve()
out.mkdir(exist_ok=True)
os.chdir(out)
bin=Path(os.environ['MINGW_BIN']).as_posix()
os.environ['PATH']=bin+';'+os.environ['PATH']
s=(z/'win32_player/zxtune_wrapper.cpp').read_text(encoding='utf-8-sig')
assert 'class CompositeAYMDevice' in s
s=s.replace('class CompositeAYMDevice', '''static FILE* out_regs;
static unsigned char shadow[15];
class CompositeAYMDevice''',1)
a=s.index('        if (primary_)',s.index('virtual void RenderData(const Devices::AYM::DataChunk&'))
b=s.index('    virtual void Reset()',a)
s=s[:a]+'''        const auto& r=src.Data;
        shadow[14]=0;
        for(Devices::AYM::Registers::IndicesIterator it(r); it; ++it) {
            auto reg=*it;
            if(unsigned(reg)<14)shadow[reg]=r[reg];
            if(unsigned(reg)==13)shadow[14]=1;
        }
        fwrite(shadow,1,15,out_regs);
    }
    virtual void RenderData(const std::vector<Devices::AYM::DataChunk>& src) override {
        for(const auto& v:src)RenderData(v);
    }
'''+s[b:]
a=s.index('        try {',s.index('    int renderSamples('))
s=s[:a]+'''        if(!aymHolder_)return -1;
        for(int j=0;j<maxSamples;j++) if(!renderer_->RenderFrame())return j+1;
        return maxSamples;
'''+s[a:]
s+='''
int main(int argc,char** argv){
 std::string name;
 while(std::getline(std::cin,name)){
  if(name.size()!=20 || name.find_first_not_of("0123456789abcdef")!=std::string::npos)return 3;
  std::ofstream result(name+".result");
  try{
   ZXTuneWin32Wrapper w;
   if(!w.loadFile(name+".pt3")){result<<"reject";continue;}
   w.setLoopMode(false);
   memset(shadow,0,15);
   out_regs=fopen((name+".regs").c_str(),"wb");
   if(!out_regs)return 2;
   int frames=w.getDurationMs()/20;
   int n=w.renderSamples(nullptr,frames>0 && frames<180000 ? frames:180000);
   result<<frames<<" "<<n<<" "<<ftell(out_regs)/15<<" "<<w.getFormat();
   fclose(out_regs);
  }catch(...){result<<"error";}
 }
}
'''
if converter:
    # Exercise the real chip as well as observing R13 writes. Drain the
    # receiver each frame so long tracks do not accumulate PCM in memory.
    s=s.replace('const auto& r=src.Data;', 'primary_->RenderData(src); const auto& r=src.Data;')
    s=s.replace('if(!renderer_->RenderFrame())return j+1;',
                '{ simpleReceiver_->samples_.clear(); if(!renderer_->RenderFrame())return j+1; }')
Path('ref.cpp').write_text(s,encoding='utf8')
flags=[]
for line in (obj/'flags.make').read_text().splitlines():
 if line.startswith('CXX_'):flags+=shlex.split(line.split(' = ',1)[1].replace('/d/working',os.environ.get('ZXTUNE_BUILD_ROOT','/d/working')))
cc=bin+'/g++.exe'
subprocess.run([cc,*flags,'-O2','-c','ref.cpp','-o','ref.o'],check=True)
args=shlex.split((obj/'link.txt').read_text())[1:]
args=[(out/'ref.o').as_posix() if i.endswith('/main.cpp.o') else (out/'ref.exe').as_posix() if i=='bin/zxtune_player.exe' else i.replace('/mingw64/lib/',str(Path(bin).parent.as_posix())+'/lib/') for i in args if not i.endswith('/zxtune_wrapper.cpp.o')]
Path('args.txt').write_text('\n'.join(args))
subprocess.run([cc,'@'+str(out/'args.txt')],cwd=base,check=True)
