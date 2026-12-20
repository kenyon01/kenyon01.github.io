document.addEventListener('DOMContentLoaded', () => {
  const shell = document.querySelector('.knowledge-shell');
  if (!shell || !('showPopover' in HTMLElement.prototype)) return;
  const bar = document.createElement('nav');
  bar.className = 'running-head';
  bar.setAttribute('aria-label','阅读导航');
  bar.innerHTML = '<a href="/blog/">QINGYAN <i>✳</i> JOURNAL</a>';
  shell.prepend(bar);
  for (const side of ['directory','outline']) {
    const panel = shell.querySelector('.knowledge-' + side);
    if (panel.hidden) continue;
    panel.id = 'folio-' + side;
    panel.popover = 'auto';
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'dismiss-panel';
    close.textContent = '×';
    close.setAttribute('aria-label','关闭目录');
    close.onclick = () => panel.hidePopover();
    panel.prepend(close);
    panel.addEventListener('keydown', e => {
      if (e.key === 'Escape' && !e.isComposing) panel.hidePopover();
    });
    panel.querySelector('details').addEventListener('toggle', e => {
      if (panel.matches(':popover-open')) e.target.open = true;
    });
    const button = document.createElement('button');
    button.type = 'button';
    button.popoverTargetElement = panel;
    button.textContent = panel.querySelector('summary').textContent;
    button.setAttribute('aria-expanded','false');
    if (side === 'directory') bar.prepend(button);
    else bar.append(button);
    panel.addEventListener('beforetoggle', e => {
      const open = e.newState === 'open';
      button.setAttribute('aria-expanded',String(open));
      if (open) panel.querySelector('details').open = true;
    });
    panel.addEventListener('click', e => {
      if (e.target.closest('a')) panel.hidePopover();
    });
  }
  for (const table of shell.querySelectorAll('.post-content > table')) {
    const wrap = document.createElement('div');
    wrap.className = 'table-scroll';
    table.before(wrap);
    wrap.append(table);
  }
});
