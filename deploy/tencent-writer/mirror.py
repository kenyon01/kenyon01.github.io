"""Server-only pull deployment. Never write to GitHub or execute artifact files."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
from html import unescape
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from urllib.parse import unquote
import zipfile

ROOT = Path('/opt/robot-learning')
STATE = Path('/var/lib/blog-mirror')
REPO = 'repos/kenyon01/blog-private/'
WORKFLOW = 461491657
REPO_ID = 1385149860
LIMIT = 256 * 1024**2
PINS = {
    '.github/workflows/tencent.yml': '85878477239c8b87fc5200a149fdf9f847aefd61',
    'scripts/export_public.py': 'c0ca1fff62402a702f92e259ea58c14c3cd62bde',
    'scripts/chapters.py': '8ef5f81019608336eb1568dc3c2bd12ab6d24944',
}
REQUIRED = ('index.html', 'blog/index.html', 'sitemap.xml', 'write/index.html',
            'write/dist/editor.js', 'assets/css/main.css', 'admin/index.html')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def github(path, output=subprocess.PIPE):
    return subprocess.run(['/usr/bin/gh', 'api', '--method', 'GET', REPO + path],
                          stdout=output, check=True, timeout=150).stdout


def api(path):
    return json.loads(github(path))


def head():
    sha = api('git/ref/heads/main')['object']['sha']
    check(re.fullmatch('[a-f0-9]{40}', sha), 'invalid branch head')
    return sha


def artifact(sha):
    runs = api(f'actions/workflows/{WORKFLOW}/runs?branch=main&head_sha={sha}&per_page=5')
    run = next((r for r in runs['workflow_runs'] if r['event'] in ('push', 'workflow_dispatch')
                and r['head_sha'] == sha and r['head_branch'] == 'main'
                and r['workflow_id'] == WORKFLOW and r['head_repository']['id'] == REPO_ID), None)
    if not run or run['status'] != 'completed':
        print('Waiting for Tencent mirror', sha)
        return
    check(run['conclusion'] == 'success', 'Tencent mirror build did not succeed')
    tree = api(f'git/trees/{sha}?recursive=1')
    blobs = {item['path']: item['sha'] for item in tree['tree']}
    check(not tree['truncated'] and all(blobs.get(p) == v for p, v in PINS.items()),
          'review changes to the Tencent exclusion policy before deploying')
    items = api(f"actions/runs/{int(run['id'])}/artifacts?name=tencent-mirror")
    matches = [a for a in items['artifacts'] if a['name'] == 'tencent-mirror' and not a['expired']]
    check(len(matches) == 1, 'missing, expired or ambiguous Tencent artifact')
    a = matches[0]
    check(0 < a['size_in_bytes'] <= LIMIT, 'unexpected artifact size')
    return a


def unpack(archive, target):
    total = 0
    with zipfile.ZipFile(archive) as z:
        check(z.namelist() == ['artifact.tar'] and z.getinfo('artifact.tar').file_size <= LIMIT,
              'invalid artifact wrapper')
        with z.open('artifact.tar') as raw, tarfile.open(fileobj=raw, mode='r|') as tar:
            for i, member in enumerate(tar):
                path = PurePosixPath(member.name)
                total += member.size
                check(i < 20000 and 0 <= member.size and total <= LIMIT, 'site exceeds deployment limit')
                check(not path.is_absolute() and '\\' not in member.name
                      and not any(s.startswith('.') or s in {'quant', '_posts', '_chapters',
                          '_topics', 'cms-customization', 'deploy', 'node_modules'} for s in path.parts)
                      and (member.isfile() or member.isdir()), 'unsafe or excluded tar entry')
                if member.isdir():
                    continue
                dest = target / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open('xb') as out:
                    shutil.copyfileobj(tar.extractfile(member), out)


def validate(site):
    for name in REQUIRED:
        check((site/name).is_file() and (site/name).stat().st_size, 'missing ' + name)
    refs = set()
    for path in site.rglob('*'):
        if path.suffix.lower() not in ('.html', '.xml') or not path.is_file():
            continue
        doc = unescape(path.read_text(encoding='utf8'))
        check(not re.search(r'''(?:href\s*=\s*["']|<loc>)(?:https?://[^/]+)?/quant(?:/|["'?#<])''',
                            doc, re.I), 'quant navigation or sitemap entry')
        if 'article-media' not in path.relative_to(site).parts:
            for ref in re.findall(r'''/article-media/([^<>"'?#\r\n]+)''', doc):
                name = unquote(ref)
                refs.add(name)
                if name.endswith('/'):
                    refs.add(name + 'index.html')
                elif name.endswith('.md'):
                    refs.update((name[:-3] + '/index.html', name[:-3] + '.html'))
    # The public exporter includes media from all columns. Keep only rendered references.
    media = site/'article-media'
    for path in media.rglob('*'):
        if path.is_file() and path.relative_to(media).as_posix() not in refs:
            path.unlink()


def manifest(site):
    result = {}
    for path in site.rglob('*'):
        if path.is_file():
            with path.open('rb') as f:
                result[str(path.relative_to(site))] = hashlib.file_digest(f, 'sha256').hexdigest()
    return result


def switch(target, expected):
    link = ROOT/'current'
    temp = ROOT/'.blog-mirror-next'
    temp.unlink(missing_ok=True)
    temp.symlink_to(target)
    check(os.readlink(link) == expected, 'current changed concurrently')
    os.replace(temp, link)


def probe():
    with urllib.request.urlopen('http://127.0.0.1:8088/', timeout=8) as response:
        check(response.status == 200 and response.read() == (ROOT/'current/index.html').read_bytes(),
              'wrong homepage after switch')
    for name in ('blog/index.html', 'write/index.html', 'write/dist/editor.js'):
        with urllib.request.urlopen('http://127.0.0.1:8088/' + name.replace('index.html',''), timeout=8) as response:
            check(response.status == 200 and response.read() == (ROOT/'current'/name).read_bytes(),
                  'failed health check: ' + name)


def publish(site, sha, previous):
    if manifest(site) == manifest(ROOT/previous):
        probe()
        print('Mirror unchanged, no switch', sha)
        return
    site.chmod(0o755)
    target = 'releases/auto-' + sha[:12] + '-' + os.urandom(4).hex()
    site.rename(ROOT/target)
    switch(target, previous)
    try:
        probe()
    except Exception:
        switch(previous, target)
        raise
    print('Deployed', target, 'previous', previous)


def main():
    os.umask(0o022)
    state = STATE/'last-success'
    previous = os.readlink(ROOT/'current')
    sha = head()
    if state.exists() and state.read_text().strip() == sha:
        return
    a = artifact(sha)
    if not a:
        return
    with tempfile.TemporaryDirectory(dir=STATE) as tmp, tempfile.TemporaryDirectory(
            dir=ROOT/'releases', prefix='.stage-') as staging:
        archive = Path(tmp)/'mirror.zip'
        with archive.open('w+b') as f:
            github(f"actions/artifacts/{int(a['id'])}/zip", f)
            f.seek(0)
            check('sha256:' + hashlib.file_digest(f, 'sha256').hexdigest() == a['digest'],
                  'artifact digest mismatch')
        site = Path(staging)
        unpack(archive, site)
        validate(site)
        import sys
        sys.path.insert(0, '/usr/local/lib/blog-mirror/issue')
        import magazine
        magazine.apply(site)
        check(head() == sha, 'newer commit available; retry next cycle')
        publish(site, sha, previous)
        pending = STATE/'pending'
        pending.write_text(sha + '\n')
        pending.replace(state)


if __name__ == '__main__':
    main()
