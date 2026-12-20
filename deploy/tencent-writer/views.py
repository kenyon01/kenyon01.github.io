"""Build an atomic, public-only projection. Never serve the raw mirror over the internet."""
import html
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import quote, unquote

ROOT = Path('/var/lib/blog-views')
CURRENT = ROOT/'current'
SOURCE = Path('/opt/robot-learning/current')
ROUTES = {'robotics':'/robotics/', 'post-training':'/post-training/', 'quant':'/quant/'}


def topic_route(topic):
    return ROUTES.get(topic,'/topics/'+topic+'/')


def gate_page(topic, path=''):
    target='https://nlearn.net/read/#'+quote(topic,safe='')
    if path:
        target+='?post='+quote(path,safe='')
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<meta name="robots" content="noindex,noarchive">'
            '<meta name="referrer" content="no-referrer">'
            '<meta http-equiv="refresh" content="0;url='+target+'">'
            '<title>栏目阅读</title><a href="'+target+'">打开栏目阅读页</a></html>')


def project(source,site,records,inventory=None):
    # Use the same cover and search generator as the verified mirror.
    import magazine
    if any(p.is_symlink() for p in source.rglob('*')):
        raise ValueError('Mirror cannot contain symlinks')
    shutil.copytree(source,site)
    # Existing releases may still contain the previous Pi client. Use the
    # deployed copy without changing the immutable mirror or GitHub Pages.
    client=site/'press/pi.js'
    if client.exists() and 'www.dage.life' in client.read_text(encoding='utf8'):
        client.write_text(client.read_text(encoding='utf8').replace(
            'https://www.dage.life','https://qingyan.cc'),encoding='utf8')
    for name in ('sitemap.xml','robots.txt'):
        document=site/name
        if document.exists():
            document.write_text(document.read_text(encoding='utf8').replace(
                'https://kenyon01.github.io/','https://qingyan.cc/'),encoding='utf8')
    blocked = set(records) | {'quant'}
    routes = {topic_route(k):k for k in blocked}
    blocked_paths = {}
    private_assets = set()
    shared_assets = set()
    for file in site.rglob('*.html'):
        relative=file.relative_to(site)
        if relative.parts[0] in ('article-media','admin','write','press','assets'):
            continue
        page=file.read_text(encoding='utf8')
        match=re.search(r'data-topic-key="([^"]*)"',page)
        if 'data-article>' in page and not match:
            raise ValueError('Missing topic marker')
        topic=html.unescape(match[1]) if match else ''
        assets=set(re.findall(r'''/(?:article-media|assets/uploads)/[^\s<>)\]}"'?#]+''',unquote(page)))
        if topic in blocked:
            private_assets.update(assets)
            path='/'+relative.as_posix().removesuffix('index.html')
            blocked_paths[path]=topic
            file.write_text(gate_page(topic,path if path.startswith('/blog/') else ''),encoding='utf8')
        else:
            shared_assets.update(assets)
    archive=site/'blog/index.html'
    def retain(match):
        return '' if unquote(match[1]) in blocked_paths else match[0]
    archive.write_text(re.sub(r'<a class="archive-item" href="([^"]+)">.*?</a>',retain,
                              archive.read_text(encoding='utf8'),flags=re.S),encoding='utf8')
    original=json.loads((source/'press/index.json').read_text(encoding='utf8'))
    visible=[p for p in original if unquote(p['url']) not in blocked_paths]
    if any(not (site/unquote(p['url']).strip('/')/'index.html').is_file() for p in visible):
        raise ValueError('Unmapped post in public index')
    if records or blocked_paths:
        if any('data-article>' not in (site/unquote(p['url']).strip('/')/'index.html').read_text(encoding='utf8') for p in visible):
            raise ValueError('Unexpected article layout')
        (site/'press/index.json').write_text(json.dumps(visible,ensure_ascii=False),encoding='utf8')
        home=site/'index.html'
        replacement=magazine.cover(visible) if visible else '<div class="shell issue"><h1>阿岩手记</h1><p>请从上方选择栏目。</p></div>'
        home.write_text(re.sub(r'<main id="main">.*?</main>',lambda m:'<main id="main">'+replacement+'</main>',
                               home.read_text(encoding='utf8'),count=1,flags=re.S),encoding='utf8')
        sitemap=site/'sitemap.xml'
        def hide(match):
            path=unquote(re.sub(r'^https?://[^/]+','',html.unescape(match[1])))
            return '' if path in blocked_paths or path in routes else match[0]
        sitemap.write_text(re.sub(r'<url>\s*<loc>([^<]+)</loc>.*?</url>',hide,
                                  sitemap.read_text(encoding='utf8'),flags=re.S),encoding='utf8')
        for file in (site/'article-media').rglob('*'):
            if file.is_file():
                path='/'+file.relative_to(site).as_posix()
                if not {path,path.replace('/index.html','.md'),path.removesuffix('index.html')} & shared_assets:
                    file.unlink()
        for file in (site/'assets/uploads').rglob('*'):
            if file.is_file():
                path='/'+file.relative_to(site).as_posix()
                if path not in shared_assets and (path in private_assets or path.replace('/assets/uploads/','/article-media/') in private_assets):
                    file.unlink()
    # Tencent's upstream mirror omits quant. The new server reader supplies it on demand.
    routes['/quant/']='quant'
    for route,key in routes.items():
        path=site/route.strip('/')/'index.html'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(gate_page(key),encoding='utf8')
    for file in site.rglob('*.html'):
        if file.relative_to(site).parts[0] in ('article-media','admin','write','press','assets'):
            continue
        page=file.read_text(encoding='utf8')
        page=re.sub(r'(<(?:link rel="canonical" href|meta property="og:url" content)=")https://kenyon01\.github\.io/',
                    r'\1https://qingyan.cc/',page)
        if 'data-header' not in page:
            file.write_text(page,encoding='utf8')
            continue
        def nav(match):
            text=match[0]
            if 'href="/quant/"' not in text:
                text=text.replace('<a href="/about/"','<a href="/quant/">量化</a><a href="/about/"')
            for topic in blocked:
                url=re.escape(topic_route(topic))
                text=re.sub('(<a href="'+url+'"[^>]*>)',r'\1'+'<span aria-label="需要密码">🔒</span>',text)
            return text
        page=re.sub(r'<nav id="site-navigation".*?</nav>',nav,page,count=1,flags=re.S)
        page=page.replace('href="/write/"','href="https://nlearn.net/write/"')
        file.write_text(page,encoding='utf8')
    for path in blocked_paths:
        if path.startswith('/blog/') and any(path in p.read_text(encoding='utf8') for p in
                   (site/'press/index.json',home,archive,sitemap)):
            raise ValueError('Locked URL still present in index')


def rebuild(update=None,fetch=None):
    import fcntl
    ROOT.mkdir(mode=0o755,parents=True,exist_ok=True)
    with (ROOT/'render.lock').open('a') as mutex:
        fcntl.flock(mutex,fcntl.LOCK_EX)
        source=SOURCE.resolve(strict=True)
        revision=Path('/var/lib/blog-mirror/last-success').read_text().strip()
        identity=str(source)+'@'+revision
        previous=CURRENT.resolve() if CURRENT.exists() else None
        if previous:
            records=json.loads((previous/'locks.json').read_text())
            if not update and (previous/'source').read_text()==identity:
                return
        else:
            if update or (ROOT/'initialized').exists():
                raise ValueError('Missing access policy')
            records={}
        if update:
            update(records)
        if update:
            inventory=json.loads((previous/'reader.json').read_text(encoding='utf8'))
            identity=(previous/'source').read_text()
        else:
            inventory=fetch() if fetch else {}
        stage=Path(tempfile.mkdtemp(prefix='view-',dir=ROOT))
        try:
            project(source,stage/'site',records,inventory)
            stored=stage/'reader.json'
            stored.write_text(json.dumps(inventory,ensure_ascii=False),encoding='utf8')
            stored.chmod(0o600)
            policy=stage/'locks.json'
            policy.write_text(json.dumps(records))
            policy.chmod(0o600)
            (stage/'source').write_text(identity)
            for path in (stage/'site').rglob('*'):
                path.chmod(0o755 if path.is_dir() else 0o644)
            (stage/'site').chmod(0o755)
            stage.chmod(0o755)
            temp=ROOT/'next'
            temp.unlink(missing_ok=True)
            temp.symlink_to(stage.name)
            (ROOT/'initialized').touch()
            temp.replace(CURRENT)
        except Exception:
            shutil.rmtree(stage)
            raise
        for old in ROOT.glob('view-*'):
            if old not in (stage,previous) and old.is_dir() and not old.is_symlink():
                shutil.rmtree(old,ignore_errors=True)


if __name__=='__main__':
    sys.path.insert(0,'/usr/local/lib/blog-mirror/issue')
    sys.path.insert(1,str(Path(__file__).resolve().parent))
    import writer
    rebuild(fetch=writer.published_snapshot)
