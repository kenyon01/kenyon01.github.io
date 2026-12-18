import {build} from 'esbuild';
import {copyFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
process.chdir(fileURLToPath(new URL('.',import.meta.url)));
await build({
  absWorkingDir:process.cwd(),
  entryPoints:{editor:'editor.js',technical:'technical.js','katex.min':'node_modules/katex/dist/katex.min.css'}, bundle:true, minify:true,
  chunkNames:'part-[hash]',
  format:'esm', splitting:true, outdir:'../../write/dist',
  loader:{'.woff2':'dataurl','.woff':'dataurl','.ttf':'dataurl'},
  legalComments:'external'
});
await copyFile('node_modules/mermaid/dist/mermaid.min.js','../../write/dist/mermaid.min.js');
