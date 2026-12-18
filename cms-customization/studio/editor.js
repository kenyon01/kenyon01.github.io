import {basicSetup,EditorView} from 'codemirror';
import {Compartment} from '@codemirror/state';
import {keymap,placeholder} from '@codemirror/view';
import {markdown} from '@codemirror/lang-markdown';
import {languages} from '@codemirror/language-data';
import {oneDark} from '@codemirror/theme-one-dark';
import {undo,redo,indentWithTab} from '@codemirror/commands';
import {openSearchPanel} from '@codemirror/search';
import MarkdownIt from 'markdown-it';
import tasks from 'markdown-it-task-lists';
import footnote from 'markdown-it-footnote';
import hljs from 'highlight.js/lib/common';
import 'highlight.js/styles/github-dark.css';
import purify from 'dompurify';
import {enhance} from './technical.js';

const $=s=>document.querySelector(s);
const embedded=parent!==window;
const draft='qingyan.studio.v1';
const status=msg=>$('[role=status]').textContent=msg;
const theme=new Compartment();
let dark=matchMedia('(prefers-color-scheme:dark)').matches;
let timer,view,dirty=false;
const text=()=>view.state.doc.toString();
const md=new MarkdownIt({linkify:true,highlight:(code,language)=>
  hljs.getLanguage(language)?hljs.highlight(code,{language}).value:''
}).use(tasks).use(footnote);
const preview=$('article');
function render(){
  const tokens=md.parse(text(),{});
  const outline=$('#outline');
  outline.length=1;
  tokens.forEach((token,i)=>{
    if(token.type==='heading_open'){
      outline.add(new Option('　'.repeat(Number(token.tag[1])-1)+tokens[i+1].content,token.map[0]+1));
    }
    if(token.map && token.nesting===1) token.attrSet('data-line',token.map[0]+1);
  });
  const top=preview.scrollTop;
  preview.innerHTML=purify.sanitize(md.renderer.render(tokens,md.options,{}),{USE_PROFILES:{html:true}});
  preview.querySelectorAll('a').forEach(a=>{
    if(!a.hash || !a.getAttribute('href')?.startsWith('#')){
      a.target='_blank'; a.rel='noopener noreferrer';
    }
  });
  preview.scrollTop=top;
  enhance(preview);
}
function persist(){
  if(embedded || !dirty) return;
  try{
    localStorage.setItem(draft,text());
    dirty=false;
    status('已存本机 · '+new Date().toLocaleTimeString());
  }catch{status('本机保存失败，请导出 Markdown')}
}
function changed(){
  $('#count').textContent=view.state.doc.length+' 字符 · '+view.state.doc.lines+' 行';
  clearTimeout(timer);
  timer=setTimeout(()=>{persist();render()},300);
}
function mode(name){
  $('#source').hidden=name==='read';
  preview.hidden=name==='edit';
  document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===name));
  view.requestMeasure();
}
function insert(left,sample='',right=''){
  if($('#source').hidden) mode('edit');
  const {from,to}=view.state.selection.main;
  const body=view.state.sliceDoc(from,to)||sample;
  const anchor=from+left.length;
  view.dispatch({changes:{from,to,insert:left+body+right},selection:{anchor,head:anchor+body.length},scrollIntoView:true});
  view.focus();
}
function button(label,fn){
  const el=document.createElement('button');
  el.textContent=label;
  el.onclick=fn;
  $('nav').append(el);
}
function start(doc){
  if(view)return;
  view=new EditorView({doc,parent:$('#source'),extensions:[
    basicSetup,markdown({codeLanguages:languages}),EditorView.lineWrapping,
    placeholder('从一个想法开始…'),theme.of(dark?oneDark:[]),
    keymap.of([indentWithTab,...[['Mod-b','**'],['Mod-i','*'],['Mod-k','[','](https://)']].map(([key,l,r])=>({
      key,run:()=>{insert(l,'文字',r||l);return true}
    }))]),EditorView.updateListener.of(u=>{if(u.docChanged){dirty=true;changed()}})
  ]});
  document.body.classList.toggle('dark',dark);
  mode(innerWidth<760?'edit':'both');
  changed();
  render();
  view.focus();
}
for(const b of document.querySelectorAll('[data-mode]')) b.onclick=()=>mode(b.dataset.mode);
$('#theme').onclick=()=>{
  dark=document.body.classList.toggle('dark');
  view.dispatch({effects:theme.reconfigure(dark?oneDark:[])});
};
$('#outline').onchange=e=>{
  const n=Number(e.target.value);
  if(!n || n>view.state.doc.lines)return;
  view.dispatch({selection:{anchor:view.state.doc.line(n).from},scrollIntoView:true});
  preview.querySelector('[data-line="'+n+'"]')?.scrollIntoView();
  e.target.selectedIndex=0;
};
button('撤销',()=>undo(view));
button('重做',()=>redo(view));
button('查找替换',()=>openSearchPanel(view));
for(const [label,...args] of [
  ['标题','## ','小节标题'],['粗体','**','文字','**'],['斜体','*','文字','*'],['删除线','~~','文字','~~'],
  ['行内代码','`','code','`'],['代码块','\n\n```python\n','print("Hello")','\n```\n\n'],
  ['公式','\n\n```math\n','E = mc^2','\n```\n\n'],
  ['流程图','\n\n```mermaid\n','flowchart LR\n  A[输入] --> B[处理] --> C[输出]','\n```\n\n'],
  ['表格','\n\n| 参数 | 说明 |\n| --- | --- |\n| ','名称',' | 内容 |\n\n'],
  ['链接','[','文字','](https://)'],['图片','![','说明','](https://)'],
  ['引用','\n> ','引用'],['列表','\n- ','项目'],['编号','\n1. ','项目'],['任务','\n- [ ] ','待办'],
  ['脚注','[^1]\n\n[^1]: ','注释'],['分隔线','\n\n---\n\n']
]) button(label,()=>insert(...args));
button('导入',()=>$('input[type=file]').click());
$('input[type=file]').onchange=async e=>{
  const file=e.target.files[0];
  e.target.value='';
  if(!file)return;
  const content=await file.text();
  if(!text()||confirm('替换当前正文？可撤销。'))view.dispatch({changes:{from:0,to:view.state.doc.length,insert:content}});
};
button('导出 .md',()=>{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([text()],{type:'text/markdown'}));
  a.download='article.md';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
});
$('#reset').hidden=embedded;
$('#reset').onclick=()=>{
  if(confirm('清空本机草稿？')){view.dispatch({changes:{from:0,to:view.state.doc.length}});persist()}
};
if(embedded){
  const send=data=>parent.postMessage(data,location.origin);
  $('#finish').textContent='写回正文';
  $('#finish').onclick=()=>send({action:'apply',body:text()});
  button('取消',()=>{if(confirm('放弃本次编辑？'))send({action:'cancel'})});
  status('写回后请在后台保存文章');
  addEventListener('message',e=>{
    if(e.origin===location.origin && e.source===parent && e.data?.action==='open') start(e.data.body);
  });
  send({action:'ready'});
}else{
  let initial='';
  try{initial=localStorage.getItem(draft)||''}catch{}
  start(initial);
  status(initial?'已恢复本机草稿':'自动保存到本机');
  addEventListener('pagehide',persist);
  $('#finish').onclick=async()=>{
    try{
      await navigator.clipboard.writeText(text());
      persist();
      location.assign('/admin/');
    }catch{status('复制失败，请手动复制或导出')}
  };
}
addEventListener('keydown',e=>{
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){
    e.preventDefault();
    if(embedded)$('#finish').click();else persist();
  }
},true);
