// Keep the native Markdown control as the CMS source of truth.
function openStudio(field) {
  const dialog=document.createElement('dialog');
  dialog.style.cssText='width:100vw;height:100dvh;max-width:none;max-height:none;padding:0;border:0;margin:0';
  const frame=document.createElement('iframe');
  frame.title='Markdown 写作';
  frame.style.cssText='width:100%;height:100%;border:0;display:block';
  frame.src='/write/';
  const initial=field.value;
  function receive(e) {
    if(e.origin!==location.origin || e.source!==frame.contentWindow)return;
    const {action,body}=e.data||{};
    if(action==='ready') e.source.postMessage({action:'open',body:initial},location.origin);
    if(action==='cancel') dialog.close();
    if(action==='apply' && typeof body==='string'){
      if(!editable(field) || field.value!==initial){
        alert('原正文已变化，请先导出 Markdown，再重新打开。');
        return;
      }
      field.value=body;
      field.dispatchEvent(new Event('input',{bubbles:true}));
      dialog.close();
    }
  }
  window.addEventListener('message',receive);
  dialog.oncancel=e=>{if(!confirm('放弃本次编辑？'))e.preventDefault()};
  dialog.onclose=()=>{
    window.removeEventListener('message',receive);
    dialog.remove();
    field.focus();
  };
  dialog.append(frame);
  document.body.append(dialog);
  dialog.showModal();
}
function editable(field){
  return field.isConnected && !field.readOnly && !field.disabled &&
    !field.matches('[aria-hidden=true],[aria-readonly=true],[aria-disabled=true]');
}
function attach(){
  for (const field of document.querySelectorAll('.field[data-key-path="body"] textarea')){
    const existing=field.previousElementSibling;
    if(existing?.classList.contains('studio-launch')){
      existing.hidden=!editable(field);
      continue;
    }
    if(!editable(field)) continue;
    const button=document.createElement('button');
    button.type='button';
    button.className='studio-launch';
    button.textContent='打开高级 Markdown 编辑器 ↗';
    button.style.cssText='padding:9px 16px;border:0;background:#007565;color:white;border-radius:6px;cursor:pointer;margin:8px 0';
    button.onclick=()=>openStudio(field);
    field.before(button);
  }
}
new MutationObserver(attach).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['aria-hidden','aria-readonly','aria-disabled','disabled','readonly']});
attach();
