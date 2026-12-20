import MarkdownIt from 'markdown-it';
import purify from 'dompurify';

const md = new MarkdownIt({html:false});
const $ = selector => document.querySelector(selector);
const topic = () => decodeURIComponent(location.hash.slice(1).split('?')[0]);
const status = msg => $('[role=status]').textContent=msg;
let generation=0,timeout;
const urls=[];
function clear(){
  generation++;
  for(const url of urls) URL.revokeObjectURL(url);
  urls.length=0;
  $('#list').replaceChildren();
  for(const selector of ['.section-mark','.post h1','.post-deck','.post-content']) $(selector).replaceChildren();
  for(const selector of ['#list','.post','#back','#exit']) $(selector).hidden=true;
  $('#unlock').hidden=false;
  $('#unlock').reset();
  clearTimeout(timeout);
  status('');
}
async function api(action,data={}){
  const response=await fetch('/read/api/'+action,{
    method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({topic:topic(),...data}),redirect:'error',cache:'no-store'
  });
  const json=await response.json();
  if(!response.ok) {
    if (response.status===401) clear();
    throw Error(json.error||'读取失败，请稍后重试。');
  }
  return json;
}
async function openPost(file){
  const current=++generation;
  status('正在读取…');
  try{
    const data=await api('article',{file});
    if(current!==generation)return;
    const body=$('.post-content');
    body.replaceChildren(purify.sanitize(md.render(data.body),{
      RETURN_DOM_FRAGMENT:true,USE_PROFILES:{html:true},FORBID_TAGS:['style','iframe','form','object','embed'],
      FORBID_ATTR:['style','srcset','id','name']
    }));
    for(const a of body.querySelectorAll('a')){
      a.rel='noopener noreferrer';a.target='_blank';
    }
    for(const table of body.querySelectorAll('table')){
      const div=document.createElement('div');
      div.className='table-scroll';table.before(div);div.append(table);
    }
    for(const img of body.querySelectorAll('img')){
      const src=img.getAttribute('src')||'';
      img.removeAttribute('src');
      if(src.startsWith('/article-media/')){
        api('image',{file,src}).then(({content,mime})=>{
          if(current!==generation)return;
          const url=URL.createObjectURL(new Blob([Uint8Array.from(atob(content),c=>c.charCodeAt(0))],{type:mime}));
          urls.push(url);
          img.src=url;
        }).catch(()=>{img.alt='图片不可用';});
      }else img.alt=img.alt||'外部图片已禁用';
    }
    $('.section-mark').textContent=data.section;
    $('.post h1').textContent=data.title;
    $('.post-deck').textContent=data.deck;
    $('#list').hidden=true;
    $('.post').hidden=false;
    $('#back').hidden=false;
    status('');window.scrollTo(0,0);
  }catch(e){status(e.message);}
}
async function showList(){
  const current=++generation;
  status('正在读取…');
  try{
    const data=await api('list');
    if(current!==generation)return;
    const list=$('#list');
    list.replaceChildren();
    const title=document.createElement('h1');
    title.textContent=data.title;list.append(title);
    for(const post of data.posts){
      const button=document.createElement('button');
      const subtitle=document.createElement('small');
      subtitle.textContent=post.section;
      button.append(subtitle,post.title);
      button.onclick=()=>openPost(post.file);
      list.append(button);
    }
    $('#unlock').hidden=true;
    $('#exit').hidden=!data.locked;
    list.hidden=false;
    status(data.posts.length?'':'本栏目暂时没有可阅读的文章。');
    clearTimeout(timeout);
    timeout=setTimeout(clear,Math.max(1,data.remaining)*1000);
    const path=new URLSearchParams(location.hash.split('?')[1]||'').get('post');
    const entry=data.posts.find(post=>post.path===path);
    if (entry) await openPost(entry.file);
  }catch(e){status(e.message);}
}
$('#unlock').onsubmit=async e=>{
  e.preventDefault();
  const input=$('input');
  const password=input.value;
  input.value='';
  $('form button').disabled=true;
  status('正在验证…');
  try{await api('unlock',{password});await showList();}
  catch(e){status(e.message);}
  finally{$('form button').disabled=false;}
};
$('#back').onclick=()=>{
  generation++;$('.post').hidden=true;$('#back').hidden=true;$('#list').hidden=false;
  $('.post-content').replaceChildren();
  for(const url of urls) URL.revokeObjectURL(url);
  urls.length=0;
};
$('#exit').onclick=()=>{clear();api('exit').catch(()=>status('退出未确认，请关闭浏览器。'));};
addEventListener('pagehide',clear);
function begin(){
  clear();
  if (topic()) showList();
  else status('请从博客的栏目入口打开。');
}
addEventListener('hashchange',begin);
begin();
