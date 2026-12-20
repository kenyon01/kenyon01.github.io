(() => {
  const source = document.querySelector('main article');
  const frame = document.createElement('iframe');
  const dialog = document.querySelector('#proof-options');
  const form = dialog.querySelector('form');
  const key = 'qingyan.studio.proof';
  const standalone = window === parent;
  let doc;
  frame.title = '杂志排版预览';
  frame.sandbox = 'allow-same-origin allow-popups allow-popups-to-escape-sandbox';
  frame.hidden = true;
  frame.src = '/press/proof.html';

  function header() {
    if (!doc) return;
    const field = name => form.elements.namedItem(name).value.trim();
    const first = source.querySelector(':scope > h1:first-child');
    const title = field('headline') || first?.textContent || '未命名文章';
    const chapter = title.match(/^(第\s*\d+\s*[问课章])\s*[｜| ]\s*(.+)/);
    const heading = chapter ? chapter[2] : title;
    const section = field('section') || '技术随笔';
    doc.querySelector('.section-mark a').textContent = section;
    const label = doc.querySelector('.section-mark span');
    label.hidden = !chapter;
    label.textContent = chapter?.[1] || '';
    const h1 = doc.querySelector('h1');
    h1.textContent = heading;
    const index = heading.indexOf('？为什么');
    if (index >= 0) {
      const sub = doc.createElement('span');
      sub.className = 'subhead';
      sub.textContent = heading.slice(index + 1);
      h1.replaceChildren(heading.slice(0,index+1), sub);
    }
    const deck = doc.querySelector('.post-deck');
    deck.textContent = field('deck');
    deck.hidden = !deck.textContent;
    const art = /llm|pass@|精度|大模型/i.test(title + section) ? 'precision' : 'motion';
    const image = doc.querySelector('.engraving');
    if (!image.src.endsWith(art+'.svg')) image.src = '/press/'+art+'.svg';
    const date = new Date();
    doc.querySelector('time').textContent = date.getFullYear() + ' 年 ' +
      String(date.getMonth()+1).padStart(2,'0') + ' 月 ' + String(date.getDate()).padStart(2,'0') + ' 日';
    const count = parseInt(document.querySelector('#count').textContent,10) || 0;
    doc.querySelector('.post-meta span').textContent = '约 ' + Math.max(1,Math.ceil(count/400)) + ' 分钟阅读';
  }

  // Copy the editor's already sanitized output, including asynchronous KaTeX and Mermaid updates.
  function paint() {
    if (!doc || frame.hidden) return;
    const root = doc.querySelector('.post-content');
    const scroll = doc.scrollingElement.scrollTop;
    const fragment = doc.createDocumentFragment();
    for (const node of source.childNodes) fragment.append(doc.importNode(node,true));
    const first = fragment.firstElementChild;
    if (first?.tagName === 'H1') first.remove();
    for (const table of fragment.querySelectorAll('table')) {
      const wrap = doc.createElement('div');
      wrap.className = 'table-scroll';
      table.before(wrap);
      wrap.append(table);
    }
    root.replaceChildren(fragment);
    header();
    doc.scrollingElement.scrollTop = scroll;
  }

  function syncMode() {
    frame.hidden = source.hidden;
    if (!frame.hidden) paint();
  }
  if (standalone) {
    try {
      const saved = JSON.parse(localStorage.getItem(key) || '{}');
      for (const input of form.querySelectorAll('input')) input.value = saved[input.name] || '';
    } catch {}
  }
  document.querySelector('#proof-toggle').onclick = () => dialog.showModal();
  form.oninput = () => {
    header();
    if (standalone) {
      try { localStorage.setItem(key,JSON.stringify(Object.fromEntries(new FormData(form)))); } catch {}
    }
  };
  function clearFields() {
    form.reset();
    if (standalone) {
      try { localStorage.removeItem(key); } catch {}
    }
    header();
  }
  // Clear the optional fields only after the editor has confirmed an empty draft.
  new MutationObserver(() => {
    if (standalone && source.textContent.trim() === '' && document.querySelector('#count').textContent.startsWith('0 ')) {
      clearFields();
    }
  }).observe(source,{childList:true});
  document.querySelector('#outline').addEventListener('change', event => {
    if (!doc || frame.hidden) return;
    const line = Number(event.target.value);
    const target = doc.querySelector('[data-line="'+line+'"]') || doc.querySelector('h1');
    target.scrollIntoView({block:'start'});
  }, true);
  frame.addEventListener('load', () => {
    doc = frame.contentDocument;
    if (!doc?.querySelector('.post-content')) { doc = null; return; }
    source.parentElement.classList.add('ready');
    syncMode();
    new MutationObserver(syncMode).observe(source,{attributes:true,attributeFilter:['hidden']});
    new MutationObserver(paint).observe(source,{childList:true,subtree:true});
  },{once:true});
  source.after(frame);
})();
