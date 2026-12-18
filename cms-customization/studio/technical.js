let diagrams;
let sequence = 0;
function loadDiagrams() {
  return diagrams ??= new Promise((resolve,reject)=>{
    const script=document.createElement('script');
    script.src='/write/dist/mermaid.min.js';
    script.onerror=reject;
    script.onload=()=>{
      window.mermaid.initialize({startOnLoad:false,securityLevel:'strict',suppressErrorRendering:true});
      resolve(window.mermaid);
    };
    document.head.append(script);
  });
}

export async function enhance(root) {
  for (const code of root.querySelectorAll('pre code')) {
    const block=code.closest('div.highlighter-rouge, .code-block') || code.parentElement;
    const format=code.closest('.language-math,.language-mermaid');
    if (!format || !block.isConnected) continue;
    const box=document.createElement('div');
    box.style.overflow='auto';
    try {
      if(format.classList.contains('language-math')) {
        const {default:katex}=await import('katex');
        katex.render(code.textContent,box,{displayMode:true,trust:false,maxSize:20});
      } else {
        const mermaid=await loadDiagrams();
        if(!block.isConnected) continue;
        const {svg}=await mermaid.render('diagram'+(++sequence),code.textContent);
        const {default:purify}=await import('dompurify');
        box.innerHTML=purify.sanitize(svg,{USE_PROFILES:{svg:true,svgFilters:true,html:true},FORBID_TAGS:['script','iframe','object','embed','form']});
        box.style.background='white';
      }
      block.replaceWith(box);
    } catch {
      block.title='请检查图表或公式语法';
    }
  }
}
const post=document.querySelector('[data-post-content]');
if(post) enhance(post);
