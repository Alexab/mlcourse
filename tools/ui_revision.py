"""Exercise the learner's first visit, playback and log recovery in a disposable profile."""
import json
from pathlib import Path
import tempfile
import threading

from playwright.sync_api import sync_playwright
from mlcourse.server import create_server


def check():
    out = Path('artifacts/revision')
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        server = create_server(home)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch()
        p = browser.new_page(viewport=dict(width=1136,height=720))
        p.set_default_timeout(30000)
        url = f'http://127.0.0.1:{server.server_port}/#'
        errors, scenes = [], []
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.on('response', lambda r: errors.append((r.url,r.status)) if r.status>=400 else None)
        p.on('request', lambda r: scenes.append(r.post_data_json['unit']) if r.url.endswith('/api/scene') else None)

        def go(k, mode='lesson'):
            print(mode,k,flush=True)
            p.goto(url+mode+'/'+k)
            p.wait_for_function('k=>document.querySelector(".intro h1")?.textContent.startsWith(k)',arg=k)

        def shot(name, selector):
            p.locator(selector).evaluate("e=>e.scrollIntoView({block:'start'})")
            p.screenshot(path=out/(name+'.png'))

        try:
            p.goto(url+'home')
            assert p.input_value('#journalMode')=='full'
            p.fill('#learnerName','Анна Петрова')
            p.fill('#learnerEmail','anna@example.org')
            p.click('#profileForm button')
            p.wait_for_selector('.hero')
            assert 'Анна' in p.inner_text('#learner')
            go('01.01')
            assert not p.locator('.opening,#theory .lead').count()
            terms=[t.lower() for t in p.locator('#theory .definition').all_text_contents()]
            assert terms.count('модель')==1 and len(terms)==len(set(terms))
            assert p.locator('#graphic .swatch.line').evaluate_all("els=>new Set(els.map(e=>e.style.background)).size")==2
            assert p.locator('#localContents').evaluate("e=>e.getBoundingClientRect().top-e.closest('.panel').getBoundingClientRect().top")>=20
            p.click('#next')
            p.wait_for_function("()=>document.querySelector('#modelTitle').textContent.includes('по данным')")
            p.click('#next')
            p.wait_for_function("()=>document.querySelector('#modelTitle').textContent.includes('Прямая')")
            assert p.locator('#graphic .swatch.line').count()==1
            assert not p.is_visible('[data-key=a]')
            p.select_option('[data-key=sample]','1')
            p.wait_for_function("()=>document.querySelectorAll('#graphic .dot').length===400")
            assert '42 из 400' in p.inner_text('#metrics')
            p.click('#theory>.selfcheck summary')
            assert p.is_visible('#theory>.selfcheck .reason p')
            p.click('.toPractice')
            assert p.locator('#tasks').evaluate("e=>e.getBoundingClientRect().top-e.closest('.panel').getBoundingClientRect().top")>=20
            p.click('#toExercises')
            p.fill('#answer0','9')
            p.click('[data-review="0"]')
            p.wait_for_selector('#result0.bad')
            assert p.get_attribute('#result0','data-reason')=='wrong'
            assert 'подсказку' in p.inner_text('#result0') and not p.inner_text('#result1')
            p.fill('#answer0','8')
            assert not p.inner_text('#result0')
            p.click('#submit')
            p.click('#retry')
            assert p.locator('#answer0').evaluate("e=>e===document.activeElement")
            go('01.03')
            p.select_option('#speed','600')
            p.click('#play')
            p.wait_for_function("()=>document.querySelector('#step').value==='6' && document.querySelector('#frameEnd').textContent.includes('Последний')")
            assert p.input_value('[data-key=theta]')=='3'
            p.select_option('[data-key=kind]','1')
            p.wait_for_selector('.player',state='hidden')
            go('01.05')
            widget=p.locator('[data-figure=noise]')
            assert widget.locator('circle').count()==10
            shot('noise','[data-figure=noise]')
            widget.locator('input').press('Home')
            assert 'шума 0 при' in widget.inner_text()
            widget.locator('input').press('End')
            assert 'шума 0 при' not in widget.inner_text()
            go('01.06')
            assert p.select_option('[data-key=blocks]',index=4)==['4']
            p.wait_for_selector('.ribbon [data-step="11"]')
            for width,height in [(1136,720),(1366,768),(390,844)]:
                p.set_viewport_size(dict(width=width,height=height))
                p.click('#zoom')
                for i in [3,0,9,11]:
                    p.click(f'.ribbon [data-step="{i}"]')
                    p.wait_for_selector(f'.ribbon .warm[data-step="{i}"]')
                    assert p.input_value('#step')==str(i)
                    assert p.locator('#graphic path[stroke-opacity]').count()>=i
                p.hover('.ribbon .warm')
                start=len(scenes)
                p.wait_for_timeout(900)
                assert len(scenes)==start, 'Unexpected recalculation on hover'
                shot('folds-'+str(width),'#modelTitle')
                p.click('#zoom')
            p.set_viewport_size(dict(width=1366,height=768))
            p.select_option('#speed','600')
            p.click('#play')
            p.wait_for_selector('.ribbon .warm[data-step="0"]')
            p.wait_for_selector('.ribbon .warm[data-step="11"]',timeout=20000)
            p.select_option('[data-key=mode]','1')
            p.wait_for_selector('.player',state='hidden')
            assert not p.is_visible('[data-key=blocks]')
            go('01.07')
            assert p.locator('#theory .toPractice').count()==1
            p.click('.toPractice')
            p.click('#another')
            p.wait_for_selector('#dialog #dlgOk')
            with p.expect_response('**/api/new'):
                p.click('#dialog #dlgOk')
            p.wait_for_selector('#another:visible')
            go('01.09')
            assert not p.locator('.lab,#insertLab').count()
            shot('table','#explanation table >> nth=1')
            assert p.locator('#explanation .tablewrap').nth(1).evaluate('el=>el.scrollWidth<=el.clientWidth+1')
            p.click('.toPractice')
            p.fill('#note','PRIVATE-NOTE')
            p.fill('#answer1','12345.6789')
            p.fill('#source','print("PRIVATE-CODE")')
            with p.expect_response('**/api/save'):
                p.click('#save')
            p.wait_for_function("()=>!document.querySelector('#source').disabled")
            go('01.09','demo')
            p.wait_for_selector('main.demo #explanation')
            assert '01.09' not in scenes, scenes
            for key in ['03.01','03.02','03.03','03.04']:
                go(key)
                if key in ['03.03','03.04']:
                    assert p.input_value('#angle')=='64'
                    p.locator('#angle').press('End')
                    with p.expect_response('**/api/scene'):
                        p.click('#reset')
                    assert p.input_value('#angle')=='64'
                else:
                    assert not p.locator('#angle').count()
                p.click('#next')
                p.wait_for_function("()=>document.querySelector('#step').value==='1'")
                p.wait_for_selector('#graphic svg')
                shot(key,'#modelTitle')
            p.goto(url+'history')
            p.wait_for_selector('#preview h1')
            assert 'Анна Петрова' in p.inner_text('#preview') and 'PRIVATE-NOTE' in p.inner_text('#preview')
            # Real browser exception; exclude only this deliberate probe from diagnostics.
            p.evaluate("setTimeout(()=>{throw Error('journal-probe')},0)")
            p.click('#options')
            with p.expect_download() as downloaded:
                p.click('#journalSave')
            text=downloaded.value.path().read_text(encoding='utf8')
            assert all(s not in text for s in ('PRIVATE-NOTE','PRIVATE-CODE','12345.6789','Анна','anna@example.org','journal-probe'))
            rows=[json.loads(line) for line in text.splitlines()]
            assert any(r.get('view')=='tasks' for r in rows)
            assert any(r['kind']=='error' and r.get('code')=='Error' for r in rows)
            assert not [r for r in rows if r['kind'] in ('freeze','burst','api-error','crash')]
            assert len(errors)==1 and 'journal-probe' in errors[0],errors
            print('Profile, report, controls, 12 folds, static lesson, journal OK')
        finally:
            print(p.url,errors,flush=True)
            browser.close()
            server.shutdown()
            server.server_close()
            server.service.jobs.close()


if __name__=='__main__':
    check()
