from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
import tempfile, tarfile, sys
from playwright.sync_api import sync_playwright
import magazine

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    if len(sys.argv)>1:
        base=sys.argv[1]
    else:
        with tarfile.open('.cms-build/studio-50247820357/artifact.tar') as tar:
            tar.extractall(folder,filter='data')
        magazine.apply(Path(folder))
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=folder))
        Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}'
    browser=pw.chromium.launch(args=['--disable-gpu'])
    page=browser.new_page(viewport={'width':1440,'height':1040},device_scale_factor=0.8)
    page.on('pageerror', lambda e:print('ERROR',e))
    page.set_default_timeout(16000)
    page.goto(base+'/',wait_until='domcontentloaded')
    page.wait_for_function('document.querySelector(".plate img")?.naturalWidth>0',timeout=60000)
    page.wait_for_timeout(650)
    page.screenshot(path='.cms-build/cover.jpg',quality=91)
    page.locator('.turn button').last.click()
    assert page.locator('.spread:visible').inner_text().find('模型精度')>=0
    page.locator('#finder').click()
    page.locator('dialog input').fill('机械臂')
    page.locator('dialog a').first.wait_for()
    page.keyboard.press('Escape')
    for url,name in [('/blog/','archive'),('/blog/2026/10/27/robotics-trajectory-tracking/','reader'),('/','mobile')]:
        page.goto(base+url,wait_until='domcontentloaded')
        if name=='mobile':page.set_viewport_size({'width':390,'height':940})
        page.wait_for_timeout(600)
        page.screenshot(path='.cms-build/'+name+'.jpg',quality=90)
        for width in [360,390,768,820,1024,1280]:
            page.set_viewport_size({'width':width,'height':900})
            print(name,width,page.evaluate('document.documentElement.scrollWidth'))
    page.set_viewport_size({'width':390,'height':850})
    page.locator('.nav-toggle').click()
    page.locator('.site-nav a[href="/blog/"]').wait_for()
    print('OK')
    browser.close()
