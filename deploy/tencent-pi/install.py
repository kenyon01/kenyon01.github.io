"""Run from /opt/blog-pi after provisioning the credential and dependencies."""
from pathlib import Path
import shutil
import subprocess

caddy = Path('/etc/caddy/Caddyfile')
config = caddy.read_text()
for host, route in [('http://43.134.239.33', '/blog-pi/chat'), ('qingyan.cc', '/blog-pi/*')]:
    start = config.index(host+' {')
    end = config.index('\n}', start)
    site = config[start:end]
    block = '''    handle ROUTE {
        request_body {
            max_size 512KB
        }
        reverse_proxy 127.0.0.1:8097 {
            header_up X-Pi-Address {remote_host}
            flush_interval -1
        }
    }'''.replace('ROUTE',route)
    if block in site:
        continue
    if 'handle /blog-pi/' in site:
        a = site.index('    handle /blog-pi/')
        b = site.index('\n    }',a)+6
        site = site[:a]+block+site[b:]
    else:
        site = site.replace(host+' {',host+' {\n'+block)
    config = config[:start]+site+config[end:]
candidate = caddy.with_name('Caddyfile.pi-next')
shutil.copy2(caddy,candidate)
candidate.write_text(config)
subprocess.run(['caddy','validate','--adapter','caddyfile','--config',str(candidate)],check=True)
shutil.copy2('blog-pi.service','/etc/systemd/system/blog-pi.service')
subprocess.run(['systemctl','daemon-reload'],check=True)
subprocess.run(['systemctl','restart','blog-pi'],check=True)
subprocess.run(['curl','--retry','4','--retry-connrefused','-fsS','http://127.0.0.1:8097/blog-pi/login','-o','/dev/null'],check=True)
candidate.replace(caddy)
subprocess.run(['systemctl','reload','caddy'],check=True)
for base in ['/usr/local/lib/blog-mirror/issue','/opt/robot-learning/current','/var/lib/blog-views/current/site']:
    target = Path(base)/'press/pi.js'
    if not target.exists():
        raise RuntimeError(str(target))
    tmp = target.with_suffix('.js.next')
    shutil.copyfile('pi.js',tmp)
    tmp.chmod(0o644)
    tmp.replace(target)
