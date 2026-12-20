"""Local browser smoke test with no network writes."""
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).parent
catalog=dict(revision='initial',topics=[dict(id='quant',title='量化')],locked=['quant'],
             chapters=[],drafts=[],published=[
                 dict(file='one',date='2026-01-01',topic='quant',headline='量化测试',github=False,ready=True),
                 dict(file='two',date='2026-01-02',topic='quant',headline='待上线',github=False,ready=False)])
changes=[]

def respond(route):
    path=route.request.url.split('/write/')[-1]
    if path=='api/catalog':
        return route.fulfill(json=catalog)
    if path=='api/distribution':
        data=route.request.post_data_json
        changes.append(data)
        return route.fulfill(json=dict(github=data['github'],revision='updated'))
    if path in ('','owner.css','owner.js'):
        return route.fulfill(path=root/(path or 'index.html'))
    route.abort()

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page()
        page.set_default_timeout(5000)
        page.route('**/*',respond)
        page.on('dialog',lambda dialog:dialog.accept())
        page.goto('https://nlearn.net/write/')
        page.evaluate('startWriter({text:()=>"",render:()=>{},persist:()=>{}})')
        page.wait_for_function("document.querySelector('#account').textContent==='退出'")
        page.click('#manage')
        rows=page.locator('#distribution section')
        rows.nth(1).wait_for(state='visible')
        assert rows.count()==2 and rows.last.locator('button').is_disabled()
        page.fill('#distribution input','测试')
        assert rows.count()==1
        page.get_by_text('发布到 GitHub',exact=True).click()
        page.get_by_text('从 GitHub 撤下',exact=True).click()
        page.get_by_text('发布到 GitHub',exact=True).wait_for()
        assert [(d['file'],d['revision'],d['github']) for d in changes]==[
            ('one','initial',True),('one','updated',False)]
        browser.close()
