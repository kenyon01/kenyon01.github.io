"""Topic passwords live only on the reading server. Reader grants are not owner sessions."""
from pathlib import Path
import hashlib
import hmac
import json
import secrets
import threading
import time

STATE = Path('/var/lib/blog-views/current/locks.json')
READER_COOKIE = '__Host-QingyanReader'
LIFETIME = 3600
guard = threading.RLock()
grants = {}
attempts = []


def read():
    with guard:
        return json.loads(STATE.read_text(encoding='utf8'))


def digest(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),
                          n=32768,r=8,p=3,maxmem=64*1024*1024).hex()


def record(password):
    salt=secrets.token_hex(16)
    return dict(salt=salt,hash=digest(password,salt),generation=secrets.token_hex(16))


def issue(topic,password,require):
    now=time.monotonic()
    with guard:
        attempts[:]=[t for t in attempts if now-t<60]
        require(len(attempts)<16,'验证过于频繁，请稍后再试。',429)
        attempts.append(now)
        entry=read().get(topic)
    candidate=digest(password,entry['salt'] if entry else '00'*16)
    require(entry and hmac.compare_digest(candidate,entry['hash']),'栏目或阅读密码不正确。',403)
    with guard:
        for key in list(grants):
            if grants[key][2]<=now:
                del grants[key]
        sid=secrets.token_urlsafe(32)
        grants[sid]=(topic,entry['generation'],now+LIFETIME)
        return sid


def verify(sid,topic,require):
    with guard:
        match,generation,until=grants.get(sid,(None,None,0))
        require(topic==match and time.monotonic()<until and
                read().get(topic,{}).get('generation')==generation,
                '请重新输入这个栏目的阅读密码。',401)
        return int(until-time.monotonic())


def revoke(sid):
    with guard:
        grants.pop(sid,None)
