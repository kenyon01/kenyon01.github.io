"""Apply the Tencent-only design to a freshly verified, unpublished mirror."""
from pathlib import Path
from html import escape, unescape
import json
import re
import shutil

BASE = Path(__file__).resolve().parent
ICON = '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">'
TOOLS = f'''<div class="press-tools">
<button type="button" aria-label="搜索文章" id="finder">{ICON}<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg></button>
<a href="/write/">{ICON}<path d="M4 20l4-1L21 6l-3-3L5 16zM14 7l3 3M3 22h18"/></svg>写作</a></div>'''
LOGO = '''<span class="press-logo">Qingyan<i>.</i></span><span class="press-name">阿岩手记</span>'''
SEARCH = '''<dialog id="search-panel" aria-label="文章搜索"><form method="dialog"><input type="search" autocomplete="off" placeholder="搜索标题、关键词或标签" aria-label="搜索文章" autofocus><button aria-label="关闭">×</button></form><div aria-live="polite"></div></dialog>'''
FEATURES = [
    ('robotics-trajectory-tracking','arm.webp','具身智能','目标在移动，<br class="pause">机械臂为什么<br>跟不上？'),
    ('llm-model-precision-fp16-int8-int4','bits.svg','大模型','模型精度，<br class="pause">到底是什么？'),
    ('why-pass-at-k','wave.svg','模型后训练','为什么 pass@k<br class="pause"> 的公式里有<br> k 次方？'),
]


def articles(site):
    html = (site/'blog/index.html').read_text(encoding='utf8')
    posts = []
    for url, block in re.findall(r'<a class="archive-item" href="(/blog/[^"]+)">(.*?)</a>',html,re.S):
        def field(tag):
            match = re.search(f'<{tag}>(.*?)</{tag}>',block,re.S)
            return unescape(re.sub('<[^>]+>', '', match[1])).strip() if match else ''
        posts.append(dict(url=url,title=field('h2'),deck=field('p'),date='.'.join(url.split('/')[2:5]),
                          tags=re.findall(r'<span>([^<>]+)</span>',block.partition('tag-row')[2])))
    if not posts:
        raise ValueError('Archive format changed')
    return posts


def cover(posts):
    slides = []
    for slug, image, category, headline in FEATURES:
        post = next((p for p in posts if p['url'].endswith('/'+slug+'/')), None)
        if not post:
            continue
        url = escape(post['url'])
        title = 'h1' if not slides else 'h2'
        slides.append(f'''<div class="spread" {'' if not slides else 'hidden'}>
<a class="plate" href="{url}" aria-label="{escape(post['title'])}"><img src="/press/{image}" alt=""></a>
<div class="caption"><div class="rubric"><b>封面故事</b><span> / </span>{category}</div>
<{title}><a href="{url}">{headline}</a></{title}>
<p>{escape(post['deck'])}</p><a class="read-story" href="{url}">阅读全文 <span>→</span></a></div></div>''')
    controls = '' if len(slides)<2 else f'''<div class="turn"><span aria-live="polite"><b>01</b> / {len(slides):02}</span><button aria-label="上一则封面">←</button><button aria-label="下一则封面">→</button></div>'''
    cards = []
    for i, p in enumerate(posts[:6]):
        art = ('bits','wave','layers','coil','orbit','board')[i]
        label = escape(next(iter(p['tags']), '工程笔记'))
        cards.append(f'''<a class="dispatch" href="{escape(p['url'])}"><div><img src="/press/{art}.svg" loading="lazy" alt=""></div><small>{label} <time>{escape(p['date'])}</time></small><h3>{escape(p['title'])}</h3><p>{escape(p['deck'])}</p></a>''')
    return f'''<div class="shell issue">
<section class="cover" aria-label="封面故事">{''.join(slides)}{controls}</section>
<section class="recent"><header><h2>最新文章</h2><span>LATEST STORIES</span><a href="/blog/">全部文章　↗</a></header>
<div class="stories">{''.join(cards)}</div></section></div>'''


def typeset(html, slug):
    """Keep article markup intact below the title and use the original TOC."""
    html = html.replace('<body>', '<body class="folio">', 1)
    html = html.replace('</head>', '''<link rel="stylesheet" href="/press/serif/index.css">
<link rel="stylesheet" href="/press/folio.css?v=compact1">
<script defer src="/press/folio.js"></script></head>''', 1)
    match = re.search(r'<header class="post-header">(.*?)</header>',html,re.S)
    if not match:
        return html
    header = match[1]
    links = re.findall(r'<a class="back-link" href="([^"]+)">([^<]*)</a>',header)
    section = links[-1] if len(links)>1 else ('/blog/','技术随笔')
    title = re.search(r'<h1>(.*?)</h1>',header,re.S)[1]
    chapter = re.match(r'(第\s*\d+\s*[问课章])\s*[｜| ]\s*(.+)',title)
    heading = chapter[2] if chapter else title
    label = f'<span>{chapter[1]}</span>' if chapter else ''
    if '？为什么' in heading:
        start, end = heading.split('？为什么',1)
        heading = f'{start}？<span class="subhead">为什么{end}</span>'
    art = 'precision' if 'llm' in slug or 'pass-at' in slug else 'motion'
    deck = re.search(r'<p class="post-deck">.*?</p>',header,re.S)
    meta = re.search(r'<div class="post-meta">.*?</div>',header,re.S)
    tags = re.search(r'<div class="tag-row">.*?</div>',header,re.S)
    lead = f'''<header class="post-header">
      <div class="lead-copy">
        <div class="section-mark"><a href="{section[0]}">{section[1].strip(' /→')}</a>{label}</div>
        <h1>{heading}</h1>
        {deck[0] if deck else ''}
        {meta[0] if meta else ''}
      </div>
      <img class="engraving" src="/press/{art}.svg" alt="">
    </header>'''
    html = html[:match.start()]+lead+html[match.end():]
    if tags:
        html = html.replace('<footer class="post-footer">',tags[0]+'<footer class="post-footer">',1)
    return html


def studio(site):
    path = site/'write/index.html'
    html = path.read_text(encoding='utf8')
    if '<article></article>' not in html:
        raise ValueError('Review studio preview integration')
    html = html.replace('</head>', '''<style>
      main iframe {flex:1;width:100%;min-width:0;min-height:0;border:0}
      main.ready article {display:none}
      .cm-editor {font-size:14px}
      .cm-editor .cm-scroller {line-height:1.6}
      #proof-options {color:var(--ink);background:var(--bg);border:1px solid var(--line);
        width:min(440px,92vw);padding:22px;border-radius:10px}
      #proof-options::backdrop {background:#16130e66}
      #proof-options label {display:block;margin:14px 0}
      #proof-options input {display:block;width:100%;font:inherit;color:inherit;background:var(--panel);
        border:1px solid var(--line);border-radius:4px;margin-top:6px;padding:9px}
      #proof-options button {background:var(--accent);color:var(--bg)}
    </style></head>''')
    html = html.replace('<div id="modes">','<button id="proof-toggle">题头</button><div id="modes">')
    html = html.replace('</body>', '''<dialog id="proof-options"><form method="dialog">
      <strong>杂志题头预览</strong>
      <p>只用于预览，不改动 Markdown。发布时请在后台填写对应字段。</p>
      <label>标题<input name="headline" placeholder="默认使用开头的一级标题"></label>
      <label>栏目<input name="section" placeholder="技术随笔"></label>
      <label>摘要<input name="deck" placeholder="选填"></label>
      <button>完成</button>
    </form></dialog>
    <script src="/press/proof.js"></script></body>''')
    path.write_text(html,encoding='utf8')


def apply(site):
    posts = articles(site)
    out = site/'press'
    if out.exists():
        raise ValueError('Reserved press path already exists')
    shutil.copytree(BASE/'press',out)
    studio(site)
    (out/'index.json').write_text(json.dumps(posts,ensure_ascii=False),encoding='utf8')
    for file in site.rglob('*.html'):
        if file.relative_to(site).parts[0] in ('article-media','write','admin','press'):
            continue
        html = file.read_text(encoding='utf8')
        if 'data-header' not in html:
            continue
        html = html.replace('</head>', '<link rel="stylesheet" href="/press/issue.css"><script defer src="/press/issue.js"></script></head>',1)
        html = re.sub(r'(<a class="brand" [^>]+>).*?</a>',lambda m:m[1]+LOGO+'</a>',html,count=1,flags=re.S)
        html = html.replace('</nav>', '</nav>'+TOOLS,1)
        html = html.replace('</body>',SEARCH+'</body>')
        if '<article class="post" data-article>' in html:
            html = typeset(html, file.parent.name)
        if file == site/'index.html':
            html = re.sub(r'<main id="main">.*?</main>',lambda m:'<main id="main">'+cover(posts)+'</main>',html,count=1,flags=re.S)
            if 'class="stories"' not in html:
                raise ValueError('Home template changed')
        file.write_text(html,encoding='utf8')
