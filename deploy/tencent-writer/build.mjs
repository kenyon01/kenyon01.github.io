import {build} from '../../cms-customization/studio/node_modules/esbuild/lib/main.js';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const here=fileURLToPath(new URL('.',import.meta.url));
const source=path.resolve(here,'../../cms-customization/studio');
const target=path.resolve(here,'../../.cms-build/writer-release');
await mkdir(target,{recursive:true});
const load=file=>readFile(file,'utf8');
await build({absWorkingDir:source,entryPoints:[path.join(here,'reader.js')],
  nodePaths:[path.join(source,'node_modules')],outfile:path.join(target,'reader.js'),bundle:true,minify:true});
const original=await load(path.join(source,'editor.js'));
const begin=original.indexOf("$('#reset').hidden");
if(begin<0) throw Error('Editor integration changed');
const code=original.slice(0,begin)+`
if (embedded) throw Error('Standalone editor only');
let initial='';
try { initial=localStorage.getItem(draft)||'' }catch{}
start(initial);
addEventListener('pagehide',persist);
function replaceDocument(body) {
  // Start a new undo history for each file.
  view.destroy();
  view=null;
  start(body);
  dirty=true;
  persist();
}
window.startWriter({text,replaceDocument,persist,render});
`;
await build({
  absWorkingDir:source,
  entryPoints:{editor:'editor.js',technical:'technical.js','katex.min':'node_modules/katex/dist/katex.min.css'},
  bundle:true,minify:true,format:'esm',splitting:true,outdir:target,chunkNames:'part-[hash]',
  loader:{'.woff2':'dataurl','.woff':'dataurl','.ttf':'dataurl'},legalComments:'external',
  plugins:[{name:'writer',setup(b){
    b.onLoad({filter:/[\\/]editor\.js$/},args=>args.path===path.join(source,'editor.js') ?
      {contents:code,resolveDir:source} : undefined);
  }}],
});
const out=await load(path.join(target,'editor.js'));
if(!out.includes('startWriter')) throw Error('Writer hook missing');
for(const [,file] of out.matchAll(/"\.\/(part-[^"]+\.js)"/g)){
  const old=await load(path.join(source,'../../write/dist',file));
  if(old!==await load(path.join(target,file))) throw Error('Bundle differs '+file);
}
const proof=await load(path.join(here,'../tencent-magazine/press/proof.js'));
const start=proof.indexOf('  if (standalone) {');
const end=proof.indexOf("  document.querySelector('#outline')");
if(start<0||end<start) throw Error('Proof integration changed');
await writeFile(path.join(target,'preview.js'),proof.slice(0,start)+
  "  form.addEventListener('input', header);\n"+proof.slice(end));
