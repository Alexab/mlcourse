"""Acceptance checks that use real controls of the local course, with temporary data."""
from pathlib import Path
import tempfile
import threading
import json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
from mllab.server import create_server
from mllab.problems import problem


def check():
    out=Path('artifacts')
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as home,sync_playwright() as pw:
        server=create_server(Path(home))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        store=server.service.store
        url=f'http://127.0.0.1:{server.server_port}/#'
        browser=pw.chromium.launch()
        errors=[]
        page=browser.new_page(viewport={'width':1366,'height':768})
        page.set_default_timeout(10000)
        page.on('console',lambda msg:errors.append(msg.text) if msg.type in ('warning','error') else None)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:errors.append(r.url[:100]) if urlparse(r.url).scheme in ('http','https') and urlparse(r.url).hostname!='127.0.0.1' else None)
        def download(button,path):
            with page.expect_download() as pending:page.click(button)
            pending.value.save_as(out/path)
        def tab(name):page.click('[data-tab='+name+']')
        try:
            page.goto(url+'demo/02.02')
            page.click('#reveal');page.click('#conceal')
            assert page.locator('#metrics').is_hidden()
            page.click('#reset')
            page.click('#conceal')
            page.select_option('select[data-key=mode]','1')
            page.locator('#metrics').get_by_text('A',exact=True).wait_for()
            download('#exportData','scene.json')
            page.click('#reset')
            page.locator('#metrics').get_by_text('B',exact=True).wait_for()
            page.set_input_files('#importFile',out/'scene.json')
            page.locator('#metrics').get_by_text('A',exact=True).wait_for()
            assert store.progress()=={}
            page.goto(url+'lesson/02.02')
            page.wait_for_selector('#another')
            page.select_option('#editMode','A')
            page.locator('svg.edit').click(position={'x':220,'y':210})
            page.wait_for_function('()=>document.querySelectorAll(".dot").length===4')
            page.click('#undo')
            page.wait_for_function('()=>document.querySelectorAll(".dot").length===3')
            page.click('#predict')
            page.click('[data-v="0"]')
            page.click('#compareNow')
            page.wait_for_selector('#differences tr')
            page.once("dialog",lambda d:d.accept('Мой опыт'))
            page.click('#pin')
            page.wait_for_function('()=>document.querySelector("#pinA")?.textContent.includes("Мой опыт")')
            tab('tasks')
            page.click('[data-hint="0"]')
            page.wait_for_selector('#hint0 .note')
            a=store.attempt('02.02')
            for i in [0,1]:
                val=problem('02.02',a['seed'],i)[1]
                page.fill('#answer'+str(i),f'{val:.5f}'.replace('.',','))
            tab('code')
            src=page.input_value('#source')
            page.fill('#source',src.replace('result = None','result = b*c/(b+c)'))
            page.click('#run')
            page.wait_for_function('()=>document.querySelector("#console").textContent.includes("Готово")')
            tab('tasks')
            page.click('#submit')
            page.wait_for_selector('#result2.feedback:not(.bad)')
            assert store.progress()['02.02']==3
            tab('notes')
            page.fill('#note','Сохранение при повторном входе <примечание>')
            page.click('#writeNote')
            page.goto(url+'history')
            page.wait_for_selector('#preview .shot svg')
            page.check('#codeOpt')
            page.wait_for_selector('#preview .script')
            download('#html','report.html')
            download('#json','report.json')
            page.pdf(path=out/'report.pdf',format='A4')
            a=json.loads((out/'report.json').read_text(encoding='utf8'))
            assert a['attempts'][0]['code'] and a['pins'] and not a.get('events')
            assert '&lt;примечание&gt;' in (out/'report.html').read_text(encoding='utf8')
            page.uncheck('#codeOpt');page.uncheck('#notesOpt')
            page.wait_for_selector('#preview .script',state='detached')
            download('#json','filtered.json')
            a=json.loads((out/'filtered.json').read_text(encoding='utf8'))
            assert 'code' not in a['attempts'][0] and 'note' not in a['attempts'][0]
            page.goto(url+'lesson/02.02')
            page.wait_for_selector('#another')
            tab('notes')
            assert 'Сохранение' in page.input_value('#note')
            page.goto(url+'lesson/09.01')
            page.wait_for_selector('#reflect',state='attached')
            tab('notes')
            page.fill('#note','Ошибка после переноса прямой заметно увеличилась')
            page.click('#reflect')
            page.wait_for_function('()=>document.querySelector("#phase").textContent.includes("Освоено")')
            for w,h in [(1920,1080),(1366,768),(960,740),(390,844)]:
                page.set_viewport_size(dict(width=w,height=h))
                for k,sel in [('home','.hero'),('lesson/03.05','#another'),('lesson/11.05','.matrix'),('demo/11.03','#reveal')]:
                    page.goto(url+k);page.wait_for_selector(sel)
                    width=page.evaluate('document.documentElement.scrollWidth')
                    if width>w+1:errors.append(('overflow',k,w,width))
                    if w==390:page.screenshot(path=out/('mobile-'+k.replace('/','-')+'.png'))
            print('External requests / browser errors / overflow',errors)
            assert not errors
        finally:
            print('Finished',page.url,page.locator('#toast').text_content())
            browser.close()
            server.shutdown()
            server.server_close()
            server.service.jobs.close()


if __name__=='__main__':check()
