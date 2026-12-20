"""HTTPS-only owner API for the private blog. No public repository writes."""
import base64
import datetime as dt
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,'/usr/local/lib/blog-mirror/issue')
import gates
import views

ORIGIN = 'https://nlearn.net'
COOKIE = '__Host-QingyanWriter'
TTL = 7 * 86400
REPO = 'kenyon01/blog-private'
POST = re.compile(r'\d{4}-\d{2}-\d{2}-[^/\\\x00-\x1f]+\.md')
LIMIT = 1024 * 1024
sessions = {}
attempts = []
lock = threading.Lock()
slots = threading.BoundedSemaphore(3)
mutation = """
mutation($input:CreateCommitOnBranchInput!){
 createCommitOnBranch(input:$input){commit{oid}}
}"""
# Fetch a single consistent snapshot. Neither credentials nor public article bodies
# are forwarded to the browser.
query = """
query {
 repository(owner:"kenyon01", name:"blog-private"){
  databaseId isPrivate viewerPermission
  ref(qualifiedName:"refs/heads/main"){
   target{... on Commit{oid tree{entries{name object{... on Blob{text isTruncated} ... on Tree{
    entries{name oid object{... on Blob{text isTruncated}}}
   }}}}}}
  }
 }
}"""


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def require(condition, message, status=400):
    if not condition:
        raise Problem(status, message)


def graphql(document, variables=None):
    data = json.dumps(dict(query=document, variables=variables or {})).encode()
    result = subprocess.run(['/usr/bin/gh','api','graphql','--input','-'],
                            input=data, capture_output=True, timeout=35)
    if result.returncode:
        if document == mutation:
            raise Problem(409,'提交未确认，请刷新草稿列表核对版本，避免重复发布。')
        raise Problem(502,'暂时无法读取原稿，请稍后重试。')
    response = json.loads(result.stdout)
    require(not response.get('errors'), '原稿库返回错误，请刷新重试。', 502)
    return response['data']


def parse(blob):
    require(not blob['isTruncated'] and isinstance(blob['text'], str),'原稿过大，请在原后台处理。')
    parts = re.split(r'^---[ \t]*\r?$', blob['text'], maxsplit=2, flags=re.M)
    require(len(parts)==3 and not parts[0].strip(), '无法解析文件头。')
    meta = yaml.safe_load(parts[1])
    require(isinstance(meta,dict),'原稿元数据无效。')
    return meta, parts[2].removeprefix('\n')


def snapshot():
    repo = graphql(query)['repository']
    require(repo['databaseId']==1385149860 and repo['isPrivate'] and
            repo['viewerPermission'] in ('ADMIN','MAINTAIN','WRITE'), '请检查私有原稿库和写入权限。',503)
    head = repo['ref']['target']
    folders = {e['name']:e['object'] for e in head['tree']['entries']}
    policy=folders.get('github-pages.json')
    require(policy and not policy.get('isTruncated') and policy.get('text'),
            '发布清单不可用，已停止写入。',503)
    selected=json.loads(policy['text'])
    require(isinstance(selected,list) and all(isinstance(p,str) for p in selected),
            '发布清单格式错误。',503)
    def files(folder):
        return {e['name']:e for e in folders[folder]['entries'] if e['name'].endswith('.md')}
    def records(folder):
        return {k[:-3]:parse(e['object'])[0] for k,e in files(folder).items()}
    topics, chapters = records('_topics'), records('_chapters')
    def label(key):
        names = []
        topic = chapters[key]['topic']
        while key:
            c = chapters[key]
            require(c['topic']==topic and len(names)<8,'章节层级异常。')
            names.insert(0,c['title'])
            key = c.get('parent')
        return ' / '.join(names)
    def options(collection):
        return [dict(id=k,title=v['title'] if collection is topics else label(k), topic=v.get('topic'))
                for k,v in sorted(collection.items(),key=lambda item:item[1].get('order',50))]
    posts = files('_posts')
    drafts = {}
    published = []
    for name,post in posts.items():
        if not POST.fullmatch(name):
            continue
        try:
            meta, body = parse(post['object'])
        except (Problem,yaml.YAMLError):
            continue
        if meta.get('published') is True and meta.get('visibility')=='public':
            published.append(dict(file=name,sha=post['oid'],headline=str(meta.get('title','')),
                topic=meta.get('topic') or 'general',github=name in selected,
                date=str(meta.get('date') or name[:10])[:10]))
        if meta.get('published') is False:
            drafts[name] = dict(file=name,sha=post['oid'],headline=str(meta.get('title','')),
                                deck=str(meta.get('description','')),topic=meta.get('topic') or 'general',
                                chapter=meta.get('chapter') or '',body=body)
    return head['oid'],posts,dict(topics=options(topics), chapters=options(chapters), drafts=drafts,
        published=sorted(published,key=lambda item:item['date'],reverse=True),
        revision=head['oid'],selection=selected)


def listing(catalog):
    catalog={k:v for k,v in catalog.items() if k!='selection'}
    live=reader_snapshot()
    for item in catalog['published']:
        post=live.get(item['topic'],{}).get('posts',{}).get(item['file'])
        item['ready']=bool(post and post.get('sha')==item['sha'])
    return {**catalog, 'locked':list(gates.read()), 'drafts':[dict(file=d['file'], headline=d['headline'])
                                for d in reversed(list(catalog['drafts'].values()))]}


def distribute(data):
    head,posts,catalog=snapshot()
    require(data.get('revision')==head,'文章或发布设置已更新，请重新打开发布管理。',409)
    name=data.get('file')
    enabled=data.get('github')
    item=next((p for p in catalog['published'] if p['file']==name),None)
    require(item and type(enabled) is bool and enabled!=item['github'],'请选择已发布的文章和新的发布范围。')
    if enabled:
        live=reader_snapshot().get(item['topic'],{}).get('posts',{}).get(name)
        require(live and live.get('sha')==posts[name]['oid'],'请等待腾讯云部署当前版本。',409)
        require(data.get('confirmPublic') is True,'请确认 GitHub 公开访问。')
    selected=set(catalog['selection'])
    if enabled:
        selected.add(name)
    else:
        selected.discard(name)
    raw=(json.dumps(sorted(selected),ensure_ascii=False,indent=2)+'\n').encode()
    change={'branch':{'repositoryNameWithOwner':REPO,'branchName':'main'},
            'expectedHeadOid':head,'message':{'headline':'Update Pages distribution'},
            'fileChanges':{'additions':[{'path':'github-pages.json','contents':base64.b64encode(raw).decode()}]}}
    commit=graphql(mutation,{'input':change})['createCommitOnBranch']['commit']['oid']
    return dict(revision=commit,github=enabled)


def write(data, publish):
    head, posts, catalog = snapshot()
    name = data.get('file')
    version = data.get('sha')
    def field(key, size, required=False):
        value = data.get(key,'')
        require(isinstance(value,str) and len(value)<=size and (not required or value.strip()),
                '请检查标题、摘要和正文的内容或长度。')
        return value.strip()
    title = field('headline',180,True)
    deck = field('deck',1000,publish)
    require(not re.search(r'[<>\x00-\x1f]',title+deck),'标题和摘要请使用单行纯文本。')
    topic, chapter = field('topic',200,True), field('chapter',240)
    require(any(t['id']==topic for t in catalog['topics']),'栏目已变化，请刷新。')
    require(not chapter or any(c['id']==chapter and c['topic']==topic
                               for c in catalog['chapters']),'章节与栏目不匹配，请重新选择。')
    body = data.get('body')
    require(isinstance(body,str) and (not publish or body.strip()) and len(body.encode())<=700000
            and '\x00' not in body,'发布需要正文，且不能超过 700 KB。')
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()
    require(isinstance(name,str) and POST.fullmatch(name),'原稿路径无效。')
    if version:
        draft = catalog['drafts'].get(name)
        require(draft and draft['sha']==version,'原稿已更新或已发布，请重新打开云端草稿。',409)
        meta,_ = parse(posts[name]['object'])
    else:
        require(re.fullmatch(r'\d{4}-\d{2}-\d{2}-note-[a-f0-9]{24}\.md', name) and
                name[:10]<=today and name not in posts,'文章已存在或日期无效，请查看草稿列表。',409)
        meta = {'layout':'post','date':name[:10],'chapter_order':50,'tags':[]}
    meta.pop('chapter_path',None)
    meta.pop('topic_key',None)
    if chapter:
        meta['chapter'] = chapter
    else:
        meta.pop('chapter',None)
    if publish:
        require(name not in catalog['selection'],'原稿存在旧的 GitHub 发布授权，请先清理。',409)
        meta['date'] = today
    meta.update(title=title,description=deck,topic=topic,visibility='public' if publish else 'private',
                published=publish,reading_time=max(1, (len(body)+399)//400))
    raw = ('---\n'+yaml.safe_dump(meta,allow_unicode=True,sort_keys=False,width=10000)+'---\n'+body).encode()
    change = {'branch':{'repositoryNameWithOwner':REPO,'branchName':'main'},
              'expectedHeadOid':head, 'message':{'headline':'Publish blog article' if publish else 'Save blog draft'},
              'fileChanges':{'additions':[{'path':'_posts/'+name,'contents':base64.b64encode(raw).decode()}]}}
    commit = graphql(mutation,{'input':change})['createCommitOnBranch']['commit']['oid']
    sha = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    return dict(file=name,sha=sha,commit=commit,published=publish,topic=topic)


def check_password(password):
    require(isinstance(password,str) and 6<=len(password)<=128 and password.strip()==password,
            '请使用 6 到 128 位密码，首尾不要留空格。')
    return password


def route(path, data):
    if path=='distribution':
        return distribute(data)
    if path=='access':
        topic=data.get('topic')
        password=data.get('password')
        require(isinstance(topic,str) and re.fullmatch(r'[^\W_][\w-]{0,159}',topic) and
                any(t['id']==topic for t in snapshot()[2]['topics']),'栏目不存在。')
        remove=data.get('remove') is True
        require(not (remove and topic=='quant'),'量化栏目必须设置阅读密码，只能修改密码。')
        if not remove:
            check_password(password)
            require(not hmac.compare_digest(hashlib.sha256(password.encode()).hexdigest(),owner),
                    '阅读密码不能与站主口令相同。')
            entry=gates.record(password)
        def change(records):
            if remove:
                require(topic in records,'栏目尚未上锁。')
                del records[topic]
            else:
                records[topic]=entry
        views.rebuild(change)
        return {'locked':list(gates.read())}
    if path in ('draft','publish'):
        return write(data,path=='publish')
    if path in ('catalog','open'):
        catalog = snapshot()[2]
        if path=='catalog':
            return listing(catalog)
        item = catalog['drafts'].get(data.get('file'))
        require(item,'草稿已发布或不存在。',404)
        return item
    raise Problem(404,'操作不存在。')


def reader_snapshot():
    return json.loads((views.CURRENT/'reader.json').read_text(encoding='utf8'))


def published_snapshot():
    head,posts,catalog=snapshot()
    require(head==Path('/var/lib/blog-mirror/last-success').read_text().strip(),
            '等待腾讯云构建匹配的原稿版本。',409)
    sections={c['id']:c['title'] for c in catalog['chapters']}
    topics={t['id']:{'title':t['title'],'posts':{},'revision':head} for t in catalog['topics']}
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()
    for name,item in posts.items():
        if not POST.fullmatch(name):
            continue
        meta,body=parse(item['object'])
        if meta.get('published') is not True or meta.get('visibility')!='public':
            continue
        key=meta.get('topic') or 'general'
        date=str(meta.get('date') or name[:10])[:10]
        if key not in topics or date>today:
            continue
        section=sections.get(meta.get('chapter')) or topics[key]['title']
        path='/blog/'+date.replace('-','/')+'/'+name[11:-3]+'/'
        topics[key]['posts'][name]=dict(title=str(meta.get('title','')),file=name,path=path,date=date,sha=item['oid'],
            body=body,deck=str(meta.get('description') or ''),section=section)
    return topics


def reader(action,data,sid):
    from urllib.parse import unquote,quote
    from pathlib import PurePosixPath
    topic=data.get('topic')
    require(isinstance(topic,str) and 0<len(topic)<=160,'无效的栏目地址。')
    if action=='exit':
        gates.revoke(sid)
        return {},''
    if action=='unlock':
        password=data.get('password')
        check_password(password)
        new=gates.issue(topic,password,require)
        gates.revoke(sid)
        return {},new
    def authorize():
        return gates.verify(sid,topic,require)
    authorize()
    section=reader_snapshot().get(topic)
    require(section,'栏目不存在。',404)
    posts=section['posts']
    if action=='list':
        result=dict(title=section['title'],remaining=authorize(),locked=topic in gates.read(),
            posts=[{k:v for k,v in item.items() if k not in ('body','deck','sha')}
                   for item in reversed(list(posts.values()))])
    else:
        file=data.get('file')
        require(isinstance(file,str) and file in posts,'文章不可用。',404)
        result={k:v for k,v in posts[file].items() if k!='sha'}
        if action=='image':
            src=data.get('src')
            require(isinstance(src,str) and src.startswith('/article-media/') and
                    src in result['body'] and len(src)<512,'图片不可用。',404)
            path=PurePosixPath(unquote(src))
            mime={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg',
                  '.webp':'image/webp','.gif':'image/gif','.svg':'image/svg+xml'}.get(path.suffix.lower())
            require(mime and '..' not in path.parts and '\\' not in str(path),'图片不可用。',404)
            local=views.SOURCE/str(path).lstrip('/')
            if local.is_file():
                raw=local.read_bytes()
            else:
                # Protected articles can reference media absent from Pages.
                revision=section.get('revision','')
                require(re.fullmatch('[a-f0-9]{40}',revision) and path.parts[:2]==('/','article-media'),
                        '图片不可用。',404)
                raw=subprocess.run(['/usr/bin/gh','api','-H','Accept: application/vnd.github.raw+json',
                    'repos/'+REPO+'/contents'+quote(str(path))+'?ref='+revision],
                    capture_output=True,check=True,timeout=20).stdout
            result=dict(content=base64.b64encode(raw).decode(),mime=mime)
        else:
            require(action=='article','操作不存在。',404)
    authorize()
    return result,None


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send(self, status, payload, cookie=None, reader_cookie=False):
        body = json.dumps(payload,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        if cookie is not None:
            name,ttl=(gates.READER_COOKIE,gates.LIFETIME) if reader_cookie else (COOKIE,TTL)
            self.send_header('Set-Cookie',f'{name}={cookie}; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age={ttl if cookie else 0}')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            self.process()
        except Problem as e:
            self.send(e.status,{'error':str(e)})
        except Exception as e:
            print(type(e).__name__,flush=True)
            self.send(502,{'error':'操作未确认，请先检查云端版本。本机正文已保留。'})

    def process(self):
        require(self.headers.get('Origin')==ORIGIN and self.headers.get('Content-Type')=='application/json',
                '请通过安全写作页操作。',403)
        size = int(self.headers.get('Content-Length',0))
        require(0<size<=LIMIT,'请求过大。',413)
        data = json.loads(self.rfile.read(size))
        require(isinstance(data,dict),'请求格式错误。')
        if self.path.startswith('/read/api/'):
            cookie=SimpleCookie(self.headers.get('Cookie','')).get(gates.READER_COOKIE)
            require(slots.acquire(False),'请求较多，请稍后重试。',429)
            try:
                response,key=reader(self.path[10:],data,cookie.value if cookie else '')
                return self.send(200,response,key,True)
            finally:
                slots.release()
        action = self.path.removeprefix('/write/api/')
        cookie = SimpleCookie(self.headers.get('Cookie','')).get(COOKIE)
        sid = cookie.value if cookie else ''
        now = time.monotonic()
        with lock:
            for old in list(sessions):
                if sessions[old]<=now:
                    del sessions[old]
            if action=='login':
                attempts[:] = [t for t in attempts if now-t<60]
                require(len(attempts)<12,'尝试次数过多，请一分钟后重试。',429)
                attempts.append(now)
                value = hashlib.sha256(check_password(data.get('password')).encode()).hexdigest()
                require(hmac.compare_digest(value,owner),'站主口令不正确。',401)
                sessions.pop(sid,None)
                sid = secrets.token_urlsafe(32)
                sessions[sid] = now+TTL
                return self.send(200,{},sid)
            if action=='logout':
                sessions.pop(sid,None)
                return self.send(200,{},'')
            require(sid in sessions,'请先登录站主账号。',401)
        require(slots.acquire(False),'请求较多，请稍后重试。',429)
        try:
            result = route(action,data)
        finally:
            slots.release()
        self.send(200,result)


if __name__=='__main__':
    owner = Path('/etc/blog-writer/owner.sha256').read_text().strip()
    ThreadingHTTPServer(('127.0.0.1',18139),Handler).serve_forever()
