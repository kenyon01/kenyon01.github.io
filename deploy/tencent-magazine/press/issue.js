(() => {
  const pages = [...document.querySelectorAll('.spread')];
  let current = 0;
  document.querySelectorAll('.turn button').forEach((button, i) => {
    button.onclick = () => {
      current = (current + (i ? 1 : -1) + pages.length) % pages.length;
      pages.forEach((page, n) => page.hidden = n !== current);
      document.querySelector('.turn b').textContent = String(current + 1).padStart(2,'0');
    };
  });
  const dialog = document.querySelector('#search-panel');
  const field = dialog.querySelector('input');
  const results = dialog.querySelector('div');
  let posts;
  function show(){
    if (!posts) return;
    const terms = field.value.toLowerCase().trim().split(/\s+/);
    const matches = posts.filter(({title,deck,tags}) => {
      const line = [title,deck,...tags].join(' ').toLowerCase();
      return terms.every(term => line.includes(term));
    });
    results.replaceChildren();
    if (!matches.length) results.textContent = '没有找到文章，试试其他关键词。';
    for (const post of matches) {
      const link = document.createElement('a');
      link.href = post.url;
      const date = document.createElement('small');
      date.textContent = post.date;
      link.append(date,post.title);
      results.append(link);
    }
    results.scrollTop = 0;
  }
  document.querySelector('#finder').onclick = async () => {
    dialog.showModal();
    field.select();
    try {
      if (!posts) {
        results.textContent = '正在读取目录…';
        const response = await fetch('/press/index.json');
        if (!response.ok) throw Error();
        posts = await response.json();
      }
      show();
    } catch { results.textContent = '目录读取失败，请稍后重试。'; }
  };
  field.oninput = show;
  field.onkeydown = e => {
    if (e.key === 'Enter' && !e.isComposing) {
      e.preventDefault();
      results.querySelector('a')?.click();
    }
  };
  dialog.onclick = e => { if (e.target === dialog) dialog.close(); };
})();
