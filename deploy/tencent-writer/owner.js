window.startWriter = ({text,replaceDocument,persist,render}) => {
  const $ = s => document.querySelector(s);
  const form = $('#proof-options form');
  const {headline,deck,topic,chapter,section} = form.elements;
  const login = $('#login');
  const password = login.querySelector('[name=password]');
  const stateKey = 'qingyan.writer.document.v1';
  let meta = {};
  try { meta = JSON.parse(localStorage.getItem(stateKey)) || {}; } catch {}
  let catalog, busy = false;
  const info = (msg, error=false) => {
    $('#cloud').textContent = msg;
    $('#cloud').classList.toggle('error',error);
  };
  const remember = () => {
    Object.assign(meta,{headline:headline.value,deck:deck.value});
    if (catalog) Object.assign(meta,{topic:topic.value,chapter:chapter.value});
    try { localStorage.setItem(stateKey, JSON.stringify(meta)); }
    catch { info('浏览器无法保存文章信息，请导出备份。',true); }
  };
  const expand = open => {
    $('#proof-options').hidden = !open;
    $('#toggle').setAttribute('aria-expanded', String(open));
  };
  $('#toggle').onclick = () => expand($('#proof-options').hidden);
  const loginRequired = () => {
    if (catalog) return false;
    if (!login.open) login.showModal();
    return true;
  };
  function detach() {
    catalog = null;
    $('#account').textContent = '登录';
    topic.replaceChildren(new Option('登录后选择栏目',''));
    chapter.replaceChildren(new Option('章节（可选）',''));
    section.value = '';
  }
  async function request(action, data={}) {
    const res = await fetch('/write/api/'+action,{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),
      redirect:'error',signal:AbortSignal.timeout(46000)
    });
    const result = await res.json();
    if (res.status===401) {
      detach();
      if (!['login','logout','catalog'].includes(action)) loginRequired();
    }
    if (!res.ok) throw Error(result.error || '服务暂不可用');
    return result;
  }
  async function run(fn) {
    if (busy) return;
    busy = true;
    const controls = document.querySelectorAll('#library,#reset,#save,#publish,#account,#drafts button,#login .primary');
    controls.forEach(el=>el.disabled=true);
    try { await fn(); }
    catch(e) {
      const msg = e instanceof TypeError || e.name==='TimeoutError' ?
        '网络异常，请核对云端草稿和发布状态后再试。' : e.message;
      info(msg,true);
      if (login.open) login.querySelector('[role=alert]').textContent = msg;
    } finally { busy=false; controls.forEach(el=>el.disabled=false); }
  }
  const protectedTopic = key => catalog?.locked?.includes(key);
  const target = () => protectedTopic(topic.value) ? '仅腾讯云 · 需阅读密码' : '仅腾讯云';
  function chapters(selected='') {
    section.value = topic.value ? topic.selectedOptions[0].text : '';
    chapter.replaceChildren(new Option('不指定章节',''));
    for (const item of catalog.chapters.filter(c=>c.topic===topic.value)) {
      chapter.add(new Option(item.title,item.id));
    }
    chapter.value = selected;
    if (chapter.selectedIndex<0) {
      chapter.add(new Option('原章节已变更，请重选','!'));
      chapter.value = '!';
    }
    $('#publish').textContent = '发布到腾讯云';
    render();
  }
  function restore() {
    headline.value=meta.headline || '';
    deck.value=meta.deck || '';
    if (catalog) {
      topic.replaceChildren(new Option('选择栏目',''));
      for (const item of catalog.topics) topic.add(new Option(item.title,item.id));
      topic.value=meta.topic || '';
      chapters(meta.chapter);
    }
    render();
  }
  topic.onchange = () => {
    if (!catalog) return;
    chapters();
    remember();
    info(topic.value ? '发布范围 · '+target() : '请先选择栏目');
  };
  form.oninput = () => { remember(); if (catalog) info('本机已修改 · 云端需手动保存'); };
  form.onsubmit = e=>e.preventDefault();
  document.querySelectorAll('dialog .close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
  const distribution=$('#distribution');
  const search=distribution.querySelector('input');
  const filter=distribution.querySelector('select');
  const notice=distribution.querySelector('[role=status]');
  const articles=distribution.querySelector('.articles');
  function renderArticles(){
    const keyword=search.value.trim().toLowerCase();
    const names=new Map(catalog.topics.map(t=>[t.id,t.title]));
    articles.replaceChildren();
    for(const item of catalog.published){
      const name=names.get(item.topic)||item.topic;
      if(filter.value && filter.value!==(item.github?'on':'off'))continue;
      if(!(name+' '+item.headline).toLowerCase().includes(keyword))continue;
      const row=document.createElement('section');
      const label=document.createElement('div');
      label.textContent=item.headline;
      const detail=document.createElement('small');
      detail.textContent=[item.date,name,protectedTopic(item.topic)?'腾讯云已上锁':'腾讯云',
        item.github?'已开启 GitHub 同步':item.ready?'未同步':'等待主站部署'].join(' · ');
      label.append(detail);
      const action=document.createElement('button');
      action.textContent=item.github?'从 GitHub 撤下':'发布到 GitHub';
      action.disabled=!item.github&&!item.ready;
      if(!item.github)action.className='primary';
      action.onclick=()=>{
        const enable=!item.github;
        const prompt=enable?'文章、相关附件和后续更新将在 GitHub 公开，无需栏目密码。确认发布？':
          '文章将从 GitHub Pages 撤下，腾讯云保留。Git 历史和已有副本仍可访问。确认撤下？';
        if(!confirm('《'+item.headline+'》\n'+prompt))return;
        run(async()=>{
          notice.textContent='正在保存同步设置…';
          distribution.querySelectorAll('button,input,select').forEach(el=>el.disabled=true);
          try{
            const result=await request('distribution',{file:item.file,revision:catalog.revision,
              github:enable,confirmPublic:enable});
            catalog.revision=result.revision;
            item.github=result.github;
            notice.textContent='设置已提交，GitHub Pages 构建后生效。';
          }catch(e){
            notice.textContent=e.message;
            if(!catalog)distribution.close();
          }finally{
            distribution.querySelectorAll('button,input,select').forEach(el=>el.disabled=false);
            if(catalog)renderArticles();
          }
        });
      };
      row.append(label,action);
      articles.append(row);
    }
    if(!articles.children.length)articles.textContent='没有匹配的文章。';
  }
  distribution.oncancel=e=>{if(busy)e.preventDefault();};
  distribution.onclose=()=>articles.replaceChildren();
  search.oninput=filter.onchange=renderArticles;
  $('#manage').onclick=()=>{
    if(loginRequired())return;
    run(async()=>{
      info('正在加载发布设置…');
      await refresh();
      search.value=filter.value='';
      notice.textContent='共 '+catalog.published.length+' 篇 · 同步设置在 GitHub Pages 构建后生效';
      renderArticles();
      distribution.showModal();
    });
  };
  const locks=$('#locks');
  const options=locks.querySelector('form');
  const {category,pass,again}=options.elements;
  const feedback=locks.querySelector('[role=alert]');
  function showPolicy(){
    const id=category.value;
    const locked=protectedTopic(id);
    pass.value=again.value='';
    feedback.textContent='';
    $('#protect').textContent=locked?'修改密码':'上锁';
    $('#release').hidden=!locked||id==='quant';
    $('#policy').textContent=locked?'已上锁 · 修改密码会使旧阅读会话失效。':'当前公开 · 上锁对已有文章和后续新文章生效。';
    if(id==='quant')$('#policy').textContent=locked?'量化栏目必须上锁 · 修改密码会使旧阅读会话失效。':'请设置量化阅读密码，设置前禁止访问。';
    $('#visit').hidden=!locked;
    $('#visit').href='/read/#'+encodeURIComponent(id);
  }
  function listPolicies(id){
    category.replaceChildren();
    for (const t of catalog.topics) category.add(new Option((protectedTopic(t.id)?'🔒 ':'')+t.title,t.id));
    if(id) category.value=id;
    showPolicy();
  }
  category.onchange=showPolicy;
  locks.onclose=()=>{pass.value=again.value='';};
  $('#access').onclick=()=>{
    if(loginRequired())return;
    listPolicies(topic.value);
    locks.showModal();
  };
  async function changePolicy(remove){
    const id=category.value;
    if(!remove && pass.value!==again.value){feedback.textContent='两次输入的密码不一致。';return;}
    if(remove && !confirm('取消上锁后，此栏目的已发布文章将允许任何人阅读。确定继续？'))return;
    const controls=options.querySelectorAll('button,select');
    controls.forEach(el=>el.disabled=true);
    feedback.textContent='正在更新腾讯云阅读权限…';
    try{
      const result=await request('access',{topic:id,password:remove?'':pass.value,remove});
      catalog.locked=result.locked;
      listPolicies(id);
      chapters(chapter.value);
      info(topic.value?'发布范围 · '+target():'栏目权限已更新');
      feedback.textContent=remove?'已恢复公开阅读。':'已保存。可打开阅读页验证。';
    }catch(e){feedback.textContent=e.message;}
    finally{controls.forEach(el=>el.disabled=false);}
  }
  options.onsubmit=e=>{e.preventDefault();changePolicy(false);};
  $('#release').onclick=()=>changePolicy(true);
  async function refresh() {
    catalog = await request('catalog');
    $('#account').textContent = '退出';
    restore();
    info(meta.published ? '这篇文章已提交发布。请新建文章，避免重复发布。' :
      '已连接私有原稿库 · '+(meta.file && meta.sha ? '当前为云端草稿的本机副本' : '保存草稿后可跨设备继续写作'));
  }
  login.querySelector('form').onsubmit = e => {
    e.preventDefault();
    run(async()=>{
      login.querySelector('[role=alert]').textContent='正在验证…';
      await request('login',{password:password.value});
      password.value='';
      login.close();
      info('正在加载栏目和章节…');
      await refresh();
    });
  };
  login.onclose = () => { password.value='';login.querySelector('[role=alert]').textContent=''; };
  $('#account').onclick = () => {
    if (loginRequired()) return;
    if (!confirm('退出站主登录？当前正文会保留在本机。如使用共享设备，请先保存草稿并新建空白文章。')) return;
    run(async()=>{ await request('logout'); detach();info('已退出，当前内容仅保存在本机。'); });
  };
  const replaceOK = () => !(text().trim() || headline.value || deck.value) ||
    confirm('将替换本机当前内容，未保存到云端的修改会丢失。继续吗？');
  function load(item) {
    const {body,...fields}=item;
    meta = fields;
    replaceDocument(body);
    restore();
    remember();
    expand(true);
  }
  $('#reset').onclick = () => {
    if (!replaceOK()) return;
    load({body:''});
    info('已新建本机文章。');
  };
  $('#library').onclick = () => {
    if (loginRequired()) return;
    run(async()=>{
      info('正在读取草稿箱…');
      await refresh();
      const list=$('#drafts div');
      list.replaceChildren();
      if (!catalog.drafts.length) list.textContent='暂无云端草稿。';
      for (const item of catalog.drafts) {
        const button=document.createElement('button');
        button.textContent=item.file.slice(0,10)+'　'+item.headline;
        button.onclick=()=>{
          if (!replaceOK()) return;
          run(async()=>{
            const draft=await request('open',{file:item.file});
            load(draft);
            $('#drafts').close();
            info('已载入云端草稿。');
          });
        };
        list.append(button);
      }
      $('#drafts').showModal();
    });
  };
  function save(publish) {
    persist();
    if (loginRequired() || busy) return;
    if (meta.published) return info('该文章已提交发布，请新建文章。',true);
    const first=text().match(/^(\s*#\s+)([^\n]+)(?:\n|$)/);
    if (!headline.value.trim() && first) headline.value=first[2].trim();
    const body=first && first[2].trim()===headline.value.trim() ? text().slice(first[0].length).trimStart() : text();
    const missing = !headline.value.trim() ? headline : !topic.value ? topic :
      chapter.value==='!' ? chapter : publish && !deck.value.trim() ? deck : null;
    if (missing) {
      expand(true);
      missing.focus();
      return info('请检查标题、栏目和章节。发布还需填写摘要。',true);
    }
    if (publish && !body.trim()) return info('请填写正文。',true);
    if (!meta.file) {
      const date=new Date(Date.now()+28800000).toISOString().slice(0,10);
      const id=Array.from(crypto.getRandomValues(new Uint8Array(12)),n=>n.toString(16).padStart(2,'0')).join('');
      meta.file=date+'-note-'+id+'.md';
    }
    remember();
    const payload={...meta,body};
    const scope=target();
    const original=text();
    run(async()=>{
      info(publish?'正在提交到 '+scope+'…':'正在保存到私有原稿库…');
      const result=await request(publish?'publish':'draft',payload);
      Object.assign(meta,{sha:result.sha,published:result.published});
      remember();
      const changed = text()!==original || ['headline','deck','topic','chapter'].some(k=>payload[k]!==meta[k]);
      info((publish?'已提交发布 · '+scope+'，正在等待构建。':'已保存云端私有草稿 · '+new Date().toLocaleTimeString())+
           (changed?' 提交期间的新修改仍在本机。':''),changed);
    });
  }
  $('#save').onclick=()=>save(false);
  $('#publish').onclick=()=>save(true);
  addEventListener('keydown',e=>{
    if ((e.ctrlKey||e.metaKey) && e.key.toLowerCase()==='s') {
      e.preventDefault();
      if (!document.querySelector('dialog[open]')) save(false);
    }
  },true);
  if (window.opener) {
    addEventListener('message',e=>{
      if (!window.opener || e.source!==window.opener ||
          !['http://43.134.239.33','https://qingyan.cc'].includes(e.origin) ||
          e.data?.action!=='import-local' || typeof e.data.body!=='string') return;
      if (confirm('从旧写作页带入本机草稿？请核对正文后再发布。') && replaceOK()) {
        load({body:e.data.body,headline:String(e.data.headline||''),deck:String(e.data.deck||'')});
      }
      window.opener=null;
    });
    window.opener.postMessage('writer-ready','*');
  }
  restore();
  run(refresh);
};
