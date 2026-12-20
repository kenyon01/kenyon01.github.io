"""Upgrade an existing Tencent writer, preserving unrelated Caddy routes."""
from pathlib import Path
import hashlib
import shutil
import subprocess


def run(*args):
    subprocess.run(args,check=True)


def install(src,dst):
    dst=Path(dst)
    dst.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(src,dst)
    dst.chmod(0o644)


if __name__=='__main__':
    conf=Path('/etc/caddy/Caddyfile')
    original=conf.read_text()
    dest=Path('/opt/blog-writer')
    static=dest/'public'
    snippets=conf.parent/'snippets'
    service=Path('/etc/systemd/system')
    backup=Path('before')
    if not backup.exists():
        backup.mkdir(mode=0o700)
        shutil.copytree(dest,backup/'writer')
        for f in (conf,snippets/'blog-writer.caddy',service/'blog-writer.service'):
            shutil.copy2(f,backup/f.name)
    legacy='    import /etc/caddy/snippets/blog-legacy.caddy\n'
    raw='    handle {\n        reverse_proxy 127.0.0.1:8088\n    }'
    new='    encode zstd gzip\n    import /etc/caddy/snippets/blog-public.caddy'
    modified=original.replace(legacy,'').replace(raw,new)
    if modified.count(new)!=2 or '127.0.0.1:8088' in modified:
        raise RuntimeError('Review Caddy routes')
    run('python3','test_access.py')
    run('python3','test_writer.py')
    for name in ('gates.py','views.py','writer.py'):
        install(name,dest/name)
    run('python3','-I','-B',str(dest/'views.py'))
    for name in ('owner.js','owner.css'):
        install(name,static/'write'/name)
    for name in ('reader.min.js','reader.css'):
        install(name,static/'read'/name.replace('.min',''))
    install('reader.html',static/'reader.html')
    install('index.html',static/'studio.html')
    install('writer.caddy',snippets/'blog-writer.caddy')
    install('public.caddy',snippets/'blog-public.caddy')
    install('blog-writer.service',service/'blog-writer.service')
    install('views.conf',service/'blog-mirror.service.d/views.conf')
    Path('Caddyfile.next').write_text(modified)
    run('caddy','validate','--config','Caddyfile.next','--adapter','caddyfile')
    run('systemctl','daemon-reload')
    run('systemctl','restart','blog-writer')
    if conf.read_text()!=original:
        raise RuntimeError('Caddy changed')
    try:
        conf.write_text(modified)
        run('systemctl','reload','caddy')
    except Exception:
        conf.write_text(original)
        raise
    run('systemctl','start','blog-mirror.service')
