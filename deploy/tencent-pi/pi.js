;(()=>{
const host=document.createElement('aside')
document.body.append(host)
const root=host.attachShadow({mode:'closed'})
const $=s=>root.querySelector(s)
const icon=path=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+path+'"/></svg>'
const cross=icon('M6 6l12 12M18 6L6 18')
const arrow=icon('M12 20V4m-7 7 7-7 7 7')
const star=icon('M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3ZM19 2v6m-3-3h6')
root.innerHTML=`<style>
:host{all:initial;position:fixed;right:min(24px,3vw);bottom:calc(18px + env(safe-area-inset-bottom));z-index:9999;color:#292a26;font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif;--green:#18493f;--line:#e7e5de}
*{box-sizing:border-box}[hidden]{display:none!important}
button,a{display:inline-flex;align-items:center;justify-content:center;gap:6px;cursor:pointer;background:none;color:inherit;border:0;border-radius:10px;font:inherit;padding:7px;text-decoration:none}
button:hover,a:hover{background:#ecefe9}button:disabled{opacity:.45;cursor:default}
svg{width:19px;height:19px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
#open,#send,#commit{background:var(--green);color:white;padding:11px 18px}
#open{border-radius:30px;box-shadow:0 5px 22px #142c2430}
section{display:flex;flex-direction:column;width:min(430px,94vw);height:min(680px,90dvh);background:#fdfcf9;border:1px solid #dcdcd4;border-radius:22px;box-shadow:0 16px 65px #162e2633,0 2px 8px #162e2612;overflow:hidden}
header,.row,footer,.by{display:flex;align-items:center;gap:6px}
header{padding:13px 14px;border-bottom:1px solid var(--line);background:white}
.logo{display:grid;place-items:center;color:#fff;background:var(--green);width:37px;height:37px;border-radius:13px;font:bold italic 24px Georgia}
header div{flex:1;margin-left:5px;line-height:1.35}header small{display:block;color:#547569;font-size:12px}
#login,#out{font-size:13px;color:#57635b}
#log,#edit{overflow:auto;overscroll-behavior:contain;flex:1;min-height:0;padding:20px;overflow-wrap:anywhere;scrollbar-width:thin}
#intro{padding:12px 0}#intro>svg{width:30px;height:30px;color:#b54626}
h2{font-size:21px;letter-spacing:-.5px;margin:6px 0}#topic{font-size:14px;color:#686962;margin-bottom:20px}
#intro button{width:100%;justify-content:space-between;text-align:left;border:1px solid var(--line);margin:5px 0;padding:11px 14px;font-size:14px}
#intro button:after{content:'↗';color:#65786e}
.me{margin:0 0 20px auto;background:#e3eee8;border-radius:17px 17px 4px 17px;padding:10px 15px;width:fit-content;max-width:88%;white-space:pre-wrap}
.by{font-weight:600;color:var(--green);margin-bottom:6px}
.answer,pre{white-space:pre-wrap;line-height:1.78}
code,pre{background:#efece4;border-radius:6px;padding:2px 5px}pre{padding:12px;overflow:auto;font-size:13px}
.actions{display:flex;gap:4px;color:#68756f;font-size:12px;margin:5px 0 17px}
.actions svg{width:15px;height:15px}
#tools{padding:0 15px 10px}
form{background:white;border:1px solid #cccfc6;box-shadow:0 2px 6px #1232;border-radius:17px;padding:10px}
form:focus-within{border-color:#518575;box-shadow:0 0 0 3px #34775b10}
footer{font-size:12px;color:#496258;justify-content:space-between}
#context{max-width:72%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;background:#eef3ee;padding:3px 9px;border-radius:7px}
textarea,input{display:block;width:100%;font:inherit;color:inherit;padding:9px;border:1px solid var(--line);border-radius:9px}
#q{resize:none;border:0;outline:0;max-height:18dvh;min-height:49px;padding:4px 5px}
#send{padding:9px;border-radius:50%;margin-left:auto}
#note,.notice{display:block;text-align:center;font-size:11px;color:#73756f;margin-top:7px}
#note{color:#963c22;font-size:13px}#note:empty{display:none}
#body{height:30dvh}#edit button{margin-top:12px}#edit input{margin-bottom:10px}
@media(max-width:520px){:host{bottom:10px}section{height:calc(100dvh - 26px);max-height:730px}#log{padding:15px}#tools{padding:0 10px 9px}}
@media print{:host{display:none}}
</style>
<button id="open" aria-label="打开 Pi 对话">${star} Pi 助手</button>
<section hidden role="dialog" aria-label="Pi 阅读助手">
<header><span class="logo">π</span><div><b>Pi 阅读助手</b><small>DeepSeek Flash</small></div>
<a id="login" hidden href="/blog-pi/login" target="_blank" rel="noopener noreferrer">站主登录</a><button id="out" hidden>退出</button>
<button id="reset" title="新对话" aria-label="新对话">${icon('M12 5H5v15h15v-7M10 14l1-4 9-9 3 3-9 9z')}</button>
<button id="close" aria-label="关闭">${cross}</button></header>
<div id="log" role="log"></div>
<div id="edit" hidden><b>保存为未发布草稿</b><p>kenyon01/blog-private · main</p>
<div id="fields"><input id="title" maxlength="120" aria-label="标题"><textarea id="body" aria-label="Markdown 正文"></textarea></div>
<pre hidden id="file"></pre><button id="cancel">返回</button><button id="preview">预览文件</button><button id="commit" hidden>确认提交到 GitHub</button></div>
<div id="tools"><form><textarea id="q" rows="1" placeholder="问问这篇文章，或聊点别的…" maxlength="4000" aria-label="问题"></textarea>
<footer><span id="context"></span><button type="button" id="unselect" aria-label="取消选区" hidden>${cross}</button><button type="button" id="save" hidden>存草稿</button><button id="send" aria-label="发送">${arrow}</button></footer></form>
<small class="notice">问题、近期对话和文章内容将发送给 DeepSeek</small></div>
<small id="note" role="status"></small></section>`
const secure=location.origin==='https://qingyan.cc'
const page=document.querySelector('[data-post-content]')||document.querySelector('main')
const title=document.querySelector('h1')?.innerText||document.title
const source=()=>page?.innerText||title
let selected='',history=[],pending=false,token,signed=false,controller
const log=$('#log'),q=$('#q'),send=$('#send')
function node(parent,tag,text='',cls=''){
  const n=document.createElement(tag)
  n.className=cls;n.textContent=text;parent.append(n);return n
}
function label(){
  $('#context').textContent=selected?'选中 '+selected.length+' 字 · '+selected.slice(0,16):'本文 · '+title
  $('#unselect').hidden=!selected
}
function choose(){
  const s=window.getSelection()
  if(s?.anchorNode&&page?.contains(s.anchorNode)&&s.toString().trim()){
    selected=s.toString().trim().slice(0,15000);label()
    if(!log.querySelector('.me'))welcome()
  }
}
document.addEventListener('mouseup',choose)
document.addEventListener('touchend',choose)
$('#unselect').onclick=()=>{selected='';label();if(!log.querySelector('.me'))welcome()}
function welcome(){
  log.replaceChildren()
  const intro=node(log,'div');intro.id='intro';intro.innerHTML=star
  node(intro,'h2',selected?'想深入了解这段话吗？':'你好，想聊点什么？')
  node(intro,'div',selected?'“'+selected.slice(0,70)+'”':'正在阅读《'+title+'》').id='topic'
  const heading=page?.querySelector('h2')?.innerText.trim()
  for(const text of [selected?'举个例子解释选中的内容':'用三句话总结本文',heading&&heading.length<40?heading:'解释文中的核心概念','出一道题，考考我的理解']){
    node(intro,'button',text).onclick=()=>ask(text)
  }
}
function mode(name){
  log.hidden=$('#tools').hidden=name==='edit'
  $('#edit').hidden=!log.hidden
  $('#out').hidden=$('#save').hidden=!signed
  $('#login').hidden=signed||!secure
}
function clear(){
  history=[];selected='';token=null;q.value='';q.style.height=''
  $('#title').value=$('#body').value=$('#file').textContent=$('#note').textContent=''
  label();mode('log');welcome()
}
function message(text,me=false){
  const el=node(log,'div',text,me?'me':'answer')
  log.scrollTop=log.scrollHeight
  return el
}
function render(el,text){
  el.replaceChildren()
  for(const [i,part] of text.split('\x60\x60\x60').entries()){
    if(i%2){node(el,'pre',part.replace(/^[\w+-]*\n/,''));continue}
    for(const piece of part.split(/(\*\*[^*\n]+\*\*|\x60[^\x60\n]+\x60)/g)){
      if(piece.startsWith('**')&&piece.endsWith('**'))node(el,'strong',piece.slice(2,-2))
      else if(piece.startsWith('\x60')&&piece.endsWith('\x60'))node(el,'code',piece.slice(1,-1))
      else el.append(piece.replace(/^#{1,6} /gm,''))
    }
  }
}
async function api(action,data={},onDelta){
  const r=await fetch('/blog-pi/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Pi-Owner':signed?'1':'0'},body:JSON.stringify(data),redirect:'error',
    signal:onDelta?controller.signal:AbortSignal.timeout(20000)})
  if(r.status===401){
    if(!signed&&action==='status')return null
    signed=false;clear();throw Error('登录已过期，请重新登录。')
  }
  if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||'暂时无法连接，请稍后重试。')
  if(!onDelta)return r.json()
  const reader=r.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer=''
  while(true){
    const {value,done}=await reader.read()
    if(done)throw Error('连接中断，请重试。')
    buffer+=value
    const lines=buffer.split('\n');buffer=lines.pop()
    for(const line of lines){
      const obj=JSON.parse(line)
      if(obj.error)throw Error(obj.error)
      if(obj.delta)onDelta(obj.delta)
      if(obj.done)return obj
    }
  }
}
async function run(fn,tip=''){
  if(pending)return
  pending=true
  const buttons=root.querySelectorAll('button:not(#close):not(#open):not(#send)')
  buttons.forEach(b=>b.disabled=true)
  $('#note').textContent=tip
  try{await fn();$('#note').textContent=''}
  catch(e){$('#note').textContent=e.message}
  finally{pending=false;buttons.forEach(b=>b.disabled=false)}
}
async function check(){
  if(!secure||$('section').hidden||pending)return
  await run(async()=>{
    if(await api('status')&&!signed){signed=true;mode('log');label()}
  })
}
$('#open').onclick=()=>{
  $('#open').hidden=true;$('section').hidden=false
  mode($('#edit').hidden?'log':'edit')
  if(!log.childElementCount)welcome()
  label();check();if(!log.hidden)q.focus({preventScroll:true})
}
window.addEventListener('focus',check)
function close(){$('section').hidden=true;$('#open').hidden=false;$('#open').focus()}
$('#close').onclick=close
root.addEventListener('keydown',e=>{if(e.key==='Escape')close()})
$('#out').onclick=()=>run(async()=>{await api('logout');signed=false;clear()})
$('#reset').onclick=()=>{clear();q.focus()}
function edit(t,b){
  mode('edit');$('#title').value=t;$('#body').value=b
  $('#fields').hidden=$('#preview').hidden=false
  $('#file').hidden=$('#commit').hidden=true
  $('#edit').scrollTop=0
}
async function copy(text,btn){
  try{
    if(navigator.clipboard)await navigator.clipboard.writeText(text)
    else{
      const tmp=node(root,'textarea');tmp.value=text;tmp.style.position='fixed';tmp.select()
      try{if(!document.execCommand('copy'))throw Error()}finally{tmp.remove()}
    }
    btn.textContent='已复制'
  }catch{btn.textContent='请手动复制'}
  setTimeout(()=>btn.textContent='复制',1500)
}
function ask(question,retry=false){
  question=question.trim()
  if(!question||pending)return
  run(async()=>{
    $('#intro')?.remove()
    if(!retry){message(question,true);q.value='';q.style.height=''}
    const block=node(log,'div')
    node(block,'div','Pi','by').insertAdjacentHTML('afterbegin',star)
    const el=node(block,'div','正在思考…','answer')
    log.scrollTop=log.scrollHeight
    controller=new AbortController()
    send.innerHTML=icon('M6 6H18V18H6Z');send.setAttribute('aria-label','停止生成')
    let text='',success=false
    try{
      const context=title.slice(0,300)+'\n'+(selected?'选区：'+selected:source().slice(0,signed?30000:15000))
      const result=await api('chat',{question,context,history:history.join('\n').slice(-10000)},delta=>{
        const bottom=log.scrollHeight-log.scrollTop-log.clientHeight<70
        text+=delta;el.textContent=text
        if(bottom)log.scrollTop=log.scrollHeight
      })
      text=result.text;render(el,text)
      history.push('我：'+question,'Pi：'+text);success=true
      if(result.draft)edit(result.draft.title,result.draft.body)
    }catch(e){
      if(!block.isConnected)throw e
      el.textContent=(text?text+'\n':'')+(controller.signal.aborted?'已停止生成。':e instanceof TypeError?'网络连接中断，请重试。':e.message)
    }finally{
      controller=null;send.innerHTML=arrow;send.setAttribute('aria-label','发送')
    }
    const actions=node(block,'div','','actions')
    if(text){
      const btn=node(actions,'button','复制')
      btn.onclick=()=>copy(text,btn)
    }
    const again=node(actions,'button',success?'重新回答':'重试')
    again.onclick=()=>{
      if(pending)return
      if(block!==log.lastChild){ask(question);return}
      if(success)history.splice(-2)
      block.remove();ask(question,true)
    }
    if(log.scrollHeight-log.scrollTop-log.clientHeight<140)log.scrollTop=log.scrollHeight
  })
}
$('form').onsubmit=e=>{e.preventDefault();if(controller)controller.abort();else ask(q.value)}
q.oninput=()=>{q.style.height='auto';q.style.height=q.scrollHeight+'px'}
q.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask(q.value)}}
$('#save').onclick=()=>edit(title.slice(0,120),selected||history.at(-1)?.slice(3)||source())
$('#cancel').onclick=()=>{if(!$('#commit').hidden)edit($('#title').value,$('#body').value);else mode('log')}
$('#preview').onclick=()=>run(async()=>{
  const p=await api('preview',{title:$('#title').value,body:$('#body').value})
  token=p.nonce;$('#file').textContent=p.file+'\n\n'+p.content
  $('#fields').hidden=$('#preview').hidden=true
  $('#file').hidden=$('#commit').hidden=false
  $('#edit').scrollTop=0
})
$('#commit').onclick=()=>run(async()=>{
  const {url}=await api('commit',{nonce:token})
  mode('log')
  const a=node(message('已保存，尚未发布。'),'a','打开 GitHub 私有草稿 ↗')
  a.href=url;a.target='_blank';a.rel='noopener noreferrer'
},'正在提交…')
})()
