"""Browser acceptance for the optional preparation track, using disposable data."""
from pathlib import Path
import runpy
import tempfile
import threading

from playwright.sync_api import sync_playwright
from mlcourse import prep
from mlcourse.server import create_server


def choose(page,item):
    slot=page.locator(f'[data-exercise="{item}"]')
    slot.click()
    page.wait_for_selector(f'[data-exercise="{item}"][aria-pressed=true]')


def solve_prep(page,key,all_tasks=False):
    example=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tests'/'test_prep.py'))['solution']
    tasks=prep.exercises(key)
    for q in ([tasks[1],tasks[2],tasks[0]] if all_tasks else tasks[:2]):
        choose(page,q.item)
        page.fill('#source',example(q.item))
        page.click('#assess')
        page.wait_for_function('()=>!document.querySelector("#assess").disabled')
        assert 'зачтена' in page.inner_text('#console'),(q.item,page.inner_text('#console'))
        if not q.required:assert '1 из 2' in page.inner_text('#prepCount')
    assert '2 из 2' in page.inner_text('#prepCount')
    assert 'Освоено' in page.inner_text('#phase')


def main():
    with tempfile.TemporaryDirectory() as home,sync_playwright() as pw:
        server=create_server(Path(home))
        server.service.store.profile(name='Проверка Python')
        server.service.journal.configure('full')
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch()
        p=browser.new_page(viewport=dict(width=1366,height=768))
        p.set_default_timeout(20000)
        origin=f'http://127.0.0.1:{server.server_port}/'
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('console',lambda m:errors.append(m.text[:180]) if m.type in ['error','warning'] else None)
        try:
            p.goto(origin+'#home')
            p.click('#openDiagnostic')
            p.check('input[name=diag_py1][value="1"]')
            p.click('#diagSubmit')
            p.wait_for_selector('#diagOutcome a[href="#lesson/00.03"]')
            assert 'Пропущено' in p.inner_text('#diagOutcome')
            p.click('#diagOutcome a[href="#lesson/00.03"]')
            for n in (3,1,2,4):
                key=f'00.0{n}'
                if n!=3:p.goto(origin+'#lesson/'+key)
                p.wait_for_function('k=>document.querySelector(".intro h1")?.textContent.startsWith(k)',arg=key)
                p.wait_for_selector('#formula .katex',state='attached')
                p.click('[data-tab=tasks]')
                p.wait_for_selector('#source:visible')
                assert not p.locator('#reflect').count()
                if n==3:
                    p.click('.prepPractice details summary')
                    p.click('#prepDemo')
                    p.wait_for_selector('#sampleOutput:visible')
                    assert '(3, 2)' in p.inner_text('#sampleOutput')
                    p.fill('#source','# сохранённый черновик')
                    choose(p,'py_center')
                    assert 'solve(X)' in p.input_value('#source')
                    choose(p,'py_means')
                    assert p.input_value('#source')=='# сохранённый черновик'
                    p.click('#prepNew')
                    p.click('#dlgOk')
                    p.wait_for_function('()=>document.querySelector("#prepTask h3").textContent.includes("вариант 2")')
                    p.click('#prepHistory')
                    p.wait_for_selector('#dialog[open] details')
                    assert 'сохранённый черновик' in p.locator('#dialog').text_content()
                    p.click('#closeDialog')
                    p.click('#prepHint')
                    assert p.is_visible('#prepTip')
                    for width in [360,1366]:
                        p.set_viewport_size(dict(width=width,height=768))
                        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                    p.fill('#source','# черновик после перезагрузки')
                    p.wait_for_function('()=>document.querySelector("#draftStatus").textContent.includes("сохранён в профиле")')
                    p.reload()
                    p.click('[data-tab=tasks]')
                    assert p.input_value('#source')=='# черновик после перезагрузки'
                    # Check an optional exercise while another editor is visible.
                    choose(p,'py_pairs')
                    p.fill('#source','import time\ndef solve(a,b):\n    time.sleep(.2)\n    return a - b')
                    p.click('#assess')
                    choose(p,'py_means')
                    p.wait_for_function('()=>!document.querySelector("#assess").disabled')
                    assert '0 из 2' in p.inner_text('#prepCount')
                    assert 'есть попытка' in p.inner_text('#prepCount')
                    assert p.input_value('#source')=='# черновик после перезагрузки'
                    assert 'форма' not in p.inner_text('#console')
                solve_prep(p,key,True)
                print(key,'OK',flush=True)
            assert all(server.service.store.progress()[f'00.0{n}']==3 for n in range(1,5))
            assert not errors,errors
        except Exception:
            print(errors,p.locator('#root').inner_text()[-1050:],flush=True)
            raise
        finally:
            browser.close()
            server.shutdown()
            server.service.jobs.close()
            server.server_close()


if __name__=='__main__':
    main()
