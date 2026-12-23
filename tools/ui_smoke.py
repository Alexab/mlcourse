"""Run with python -m tools.ui_smoke (needs Playwright Chromium)."""
import argparse
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from mlcourse import choices
from mlcourse.server import create_server
from mlcourse.courseware import DETAILS,UNITS

def check(all_pages):
    output=Path('artifacts')
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as home,sync_playwright() as pw:
        server=create_server(Path(home))
        server.service.store.profile(name='Проверка интерфейса')  # Skip the first-start form.
        server.service.journal.configure('full')
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={'width':1440,'height':940})
        page.set_default_timeout(20000)
        errors=[]
        page.on('console',lambda m:errors.append((page.url,m.text[:180])) if m.type in ['error','warning'] else None)
        page.on('pageerror',lambda e:errors.append((page.url,str(e)[:180])))
        url=f'http://127.0.0.1:{server.server_port}/#'
        try:
            page.goto(url+'home')
            page.wait_for_selector('.hero')
            page.wait_for_selector('#diagCard')
            assert not page.locator('#dagMap').count()
            page.screenshot(path=output/'home.png')
            page.goto(url+'map')
            page.wait_for_selector('#dagMap .dagNode')
            assert page.locator('#dagMap .dagNode').count()==len(UNITS)
            illustrations=[]
            for k in UNITS if all_pages else ['01.08','02.02','03.08','05.06','06.01','07.02','11.03','X.14','P.01']:
                if k.endswith('.01'):print(k,flush=True)
                page.goto(url+'lesson/'+k)
                page.wait_for_function('(k)=>document.querySelector(".intro h1")?.textContent.startsWith(k)',arg=k)
                if not UNITS[k].get('interactive',True):
                    assert not page.locator('.lab,.studyGuide,#predict').count()
                    assert page.locator('#explanation table').last.locator('tbody tr').count()==5
                else:
                    page.wait_for_selector('#formula .katex')
                    assert page.locator('#graphic').inner_html(), k
                    if page.is_enabled('#next'):
                        page.click('#next')
                    else:
                        assert page.get_attribute('#step','max')=='0',k
                    if k in ['02.02','03.08','05.06','11.03']:
                        page.screenshot(path=output/(k+'.png'))
                blocks=page.locator('#explanation .derivation')
                assert blocks.count()==len(DETAILS.get(k,[])),k
                assert blocks.evaluate_all("ds=>ds.every(d=>d.querySelector('h3')?.offsetHeight>0)"),k
                checks=page.locator('#theory .selfcheck .reason')
                assert checks.count()==blocks.count()+int(UNITS[k]['route']!='lab'),k
                assert checks.evaluate_all("ds=>ds.every(d=>!d.open && d.querySelector('p')?.textContent.trim().length>0)"),k
                checks.evaluate_all("ds=>ds.forEach(d=>d.open=true)")
                assert not page.locator('#explanation .katex-error').count(),k
                chart=page.locator('.mathExplore')
                if chart.count():
                    illustrations.append(k)
                    assert chart.is_visible(),k
                    assert chart.locator('svg text').evaluate_all(
                        'labels=>labels.every(l=>l.getBBox().x>=0 && l.getBBox().x+l.getBBox().width<=392)'),k
                    if k in ('07.05','06.09'):
                        chart.screenshot(path=output/('curve-'+k+'.png'))
                    for edge in ('min','max'):
                        old=chart.locator('output,.observation').all_text_contents()
                        chart.locator('input').evaluate("(s,edge)=>{s.value=s[edge];s.dispatchEvent(new Event('input'))}",edge)
                        assert old!=chart.locator('output,.observation').all_text_contents(),k
                        assert chart.locator('svg polyline').count() and not any(v in chart.inner_html() for v in ['NaN','Infinity']),k
                if blocks.count():
                    for w in (390,1366):
                        page.set_viewport_size(dict(width=w,height=820))
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(k,w)
                    page.set_viewport_size(dict(width=1440,height=940))
                page.click('[data-tab=tasks]')
                page.wait_for_selector('#source')
                if k.startswith('00.'):
                    assert page.locator('#tasks [data-exercise]').count()==3,k
                    assert page.locator('#prepCount').is_visible() and page.locator('#assess').is_visible(),k
                if UNITS[k]['route']=='core':
                    assert page.locator('#tasks .warmup').count()==1
                    assert page.locator('#tasks [data-review]').count()==3+len(choices.BANK.get(k,[])),k
                    assert page.locator('#tasks').evaluate('''e=>{
                      const y=s=>e.querySelector(s).getBoundingClientRect().top
                      return y('.warmup')<y('#exercises') && y('#submit')<y('#another')
                    }'''),k
                elif UNITS[k]['route']=='extra' and choices.BANK.get(k):
                    assert page.locator('#extraChoices [data-review]').count()==len(choices.BANK[k]),k
                    assert page.locator('#extraChoices [data-review]').first.is_visible(),k
                page.set_viewport_size(dict(width=390,height=844))
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),k
                page.set_viewport_size(dict(width=1440,height=940))
                page.fill('#note','Сохранение наблюдения')
            if all_pages:
                assert len(illustrations)>=60,illustrations
                print('Opened all',len(UNITS),'lessons and',sum(map(len,DETAILS.values())),'derivations. Charts:',len(illustrations))
            for k,sel in [('history','#html'),('help','#terms'),('labs','.item'),('demo/02.02','#reveal')]:
                page.goto(url+k);page.wait_for_selector(sel)
            assert not errors,errors[:10]
        finally:
            print(errors[:12])
            browser.close()
            server.shutdown()
            server.server_close()
            server.service.jobs.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--all',action='store_true')
    check(parser.parse_args().all)
