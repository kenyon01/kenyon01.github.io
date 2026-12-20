"""Install from a root-only staging folder on the Tencent host."""
from pathlib import Path
import shutil
import subprocess

def run(*args):
    subprocess.run(args,check=True)

def copy(src,dst):
    p=Path(dst)
    p.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,p)
    p.chmod(0o644)

base=Path('/opt/blog-writer')
static=base/'public'
conf=Path('/etc/caddy/Caddyfile')
source=conf.read_text()
target=source
for old,new in [
    ('nlearn.net {\n    redir https://www.nlearn.net{uri} permanent\n}',
     'nlearn.net {\n    encode zstd gzip\n    import /etc/caddy/snippets/blog-writer.caddy\n}'),
    ('http://43.134.239.33 {\n    reverse_proxy 127.0.0.1:8088',
     'http://43.134.239.33 {\n    import /etc/caddy/snippets/blog-legacy.caddy\n    handle {\n        reverse_proxy 127.0.0.1:8088\n    }'),
    ('qingyan.cc {\n    handle /blog-pi/*','qingyan.cc {\n    import /etc/caddy/snippets/blog-legacy.caddy\n    handle /blog-pi/*')]:
    if new not in target:
        if target.count(old)!=1: raise RuntimeError('Caddy config changed')
        target=target.replace(old,new)
if not Path('Caddyfile.before').exists():
    shutil.copy2(conf,'Caddyfile.before')
for src,dst in [('writer.py',base/'writer.py'),('index.html',static/'studio.html'),('legacy.html',static/'legacy.html'),
    ('owner.js',static/'write/owner.js'),('owner.css',static/'write/owner.css'),
    ('preview.js',static/'write/preview.js'),('editor.js',static/'write/dist/editor.js'),
    ('blog-writer.service','/etc/systemd/system/blog-writer.service'),
    ('writer.caddy','/etc/caddy/snippets/blog-writer.caddy'),
    ('legacy.caddy','/etc/caddy/snippets/blog-legacy.caddy')]:
    copy(src,dst)
key=Path('/etc/blog-writer/owner.sha256')
if key.exists() and key.read_bytes()!=Path('owner.sha256').read_bytes():
    raise RuntimeError('owner hash mismatch')
copy('owner.sha256',key)
key.chmod(0o600)
run('systemctl','daemon-reload')
run('systemctl','enable','blog-writer')
run('systemctl','restart','blog-writer')
Path('Caddyfile.next').write_text(target)
run('caddy','validate','--config','Caddyfile.next','--adapter','caddyfile')
if conf.read_text()!=source: raise RuntimeError('Concurrent config edit')
try:
    conf.write_text(target)
    run('systemctl','reload','caddy')
except Exception:
    conf.write_text(source)
    raise
