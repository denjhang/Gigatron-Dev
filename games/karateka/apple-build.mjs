// Build only Apple2js modules needed for the local II Plus / Disk II reference.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
const root=fileURLToPath(new URL('../../build/karateka/',import.meta.url));
const ts=createRequire(import.meta.url)(path.join(root,'package/lib/typescript.js'));
const web=path.join(root,'web');
const folders={apple:'apple2js-ee0aed25f73c69d0245e86a2a5fccb3324c3056c',
               cpu:'cpu6502-dca469ab95e38a3fa1a63e95be2f65aa155dc86d'};
const done=new Set();
function build(id) {
    if (done.has(id)) return;
    done.add(id);
    const [project,...parts]=id.split('/');
    const src=path.join(root,folders[project],'js',...parts)+'.ts';
    const dst=path.join(web,id+'.mjs');
    fs.mkdirSync(path.dirname(dst),{recursive:true});
    const js=ts.transpileModule(fs.readFileSync(src,'utf8'),{compilerOptions:{
        target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext
    }}).outputText;
    const rewritten=js.replace(/from ['"]([^'"]+)['"]/g,(_,rel)=>{
        const dep=rel==='@whscullin/cpu6502'?'cpu/index':path.posix.join(path.posix.dirname(id),rel);
        build(dep);
        return "from './"+path.posix.relative(path.posix.dirname(id),dep)+".mjs'";
    });
    fs.writeFileSync(dst,rewritten);
}
for(const id of ['cpu/cpu6502','apple/apple2io','apple/cards/disk2','apple/ram',
                'apple/roms/system/fpbasic','apple/canvas','apple/formats/do']) build(id);
for(const [folder,dir] of Object.entries(folders))
    fs.copyFileSync(path.join(root,dir,'LICENSE'),path.join(web,folder,'LICENSE'));
for(const name of ['machine.mjs','index.html','viewport.mjs','campaign.mjs','play.mjs','reference.html'])
    fs.copyFileSync(new URL(name,import.meta.url),path.join(web,name));
