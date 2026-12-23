"""Black-box tour of all credit screens, using the installed Windows Python.

The oracle reads only the temporary test profile to identify generated variants.
It enters answers exclusively through the browser. No real student profile is used.
"""
from pathlib import Path
import tempfile
import sqlite3
import time
import sys
import subprocess
import ast
from contextlib import closing
from playwright.sync_api import sync_playwright
from mlcourse import problems, choices
from mlcourse.courseware import UNITS
from mlcourse.journal import Journal


def check():
    out=Path('artifacts')
    latest=out/'MLCourse Класс № 3 Offline'/'MLCourse-current.txt'
    from_source='--source' in sys.argv
    folder=Path(__file__).resolve().parents[1] if from_source else Path(latest.read_text(encoding='utf-8-sig'))
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        # A ready profile skips the first-start form.
        (Path(home)/'progress').mkdir(parents=True)
        (Path(home)/'progress'/'profile.json').write_text('{"name": "Проверка маршрута", "email": ""}',encoding='utf8')
        Journal(home).configure('full')
        browser=pw.chromium.launch()
        page=browser.new_page(viewport=dict(width=1440,height=900))
        page.set_default_timeout(30000)
        failures=[]
        page.on('pageerror',lambda e:failures.append(str(e)))
        page.on('console',lambda msg:failures.append(msg.text) if msg.type in ('warning','error') else None)
        page.route('https://**',lambda route:route.abort())
        cmd=([sys.executable] if from_source else [folder/'python'/'python.exe','-I'])+['-X','utf8','-m','mlcourse','--home',home,'--no-browser']
        with subprocess.Popen(cmd,cwd=folder,encoding='utf8',stdout=subprocess.PIPE) as p:
            try:
                url=p.stdout.readline().strip().split('#')[0]+'#'
                print('Testing',folder,flush=True)
                def tab(name):
                    page.wait_for_selector('#source',state='attached')
                    page.locator(f'[data-tab="{name}"]').click()
                    page.wait_for_selector(f'[data-page][id="{name}"]:visible')
                times=[]
                for k,unit in UNITS.items():
                    if unit['route']!='core':continue
                    page.goto(url+'lesson/'+k)
                    page.wait_for_function('(k)=>document.querySelector(".intro h1")?.textContent.startsWith(k)',arg=k)
                    with closing(sqlite3.connect(Path(home)/'progress'/'learn-v6.sqlite')) as db:
                        seed=db.execute('SELECT seed FROM attempts WHERE unit=? AND active=1',(k,)).fetchone()[0]
                    if k in problems.CODE:
                        tab('tasks')
                        src=page.input_value('#source')
                        page.fill('#source',src.replace('result = None','result = '+problems.BANK[k][1][2][1]))
                        start=time.perf_counter()
                        page.click('#run')
                        page.wait_for_function('()=>document.querySelector("#console").textContent.includes("Готово")')
                        times.append(time.perf_counter()-start)
                    tab('tasks')
                    for i in range(2 if k in problems.CODE else 3):
                        answer=problems.problem(k,seed,i)[1]
                        page.fill('#answer'+str(i),f'{answer:.5f}')
                    for i,j in choices.correct(k,seed).items():
                        page.check(f'input[name=choice{i}][value="{j}"]')
                    page.click('#submit')
                    page.wait_for_function('()=>document.querySelector("#phase").textContent.includes("Освоено")')
                    if k.endswith('.01'):print('Passed',k,flush=True)
                page.goto(url+'home')
                page.get_by_text(f'{len(problems.BANK)} из {len(problems.BANK)}',exact=False).wait_for()
                page.screenshot(path=out/'complete.png')
                print(f'{len(problems.BANK)}/{len(problems.BANK)}, slowest core code in seconds',round(max(times),3),flush=True)
                for k,item in UNITS.items():
                    if item['route']!='extra':continue
                    page.goto(url+'lesson/'+k)
                    page.wait_for_function('(k)=>document.querySelector(".intro h1")?.textContent.startsWith(k)',arg=k)
                    with closing(sqlite3.connect(Path(home)/'progress'/'learn-v6.sqlite')) as db:
                        seed=db.execute('SELECT seed FROM attempts WHERE unit=? AND active=1',(k,)).fetchone()[0]
                    print('Extra',k,flush=True)
                    tab('tasks')
                    if k.startswith('00.'):
                        from tools.ui_prep import solve_prep
                        solve_prep(page,k)
                        continue
                    if choices.BANK.get(k):
                        for i,j in choices.correct(k,seed).items():
                            page.check(f'input[name=choice{i}][value="{j}"]')
                    page.fill('#note','Синтетическая запись для проверки сохранения курса '+k)
                    page.click('#reflect')
                    page.wait_for_function('()=>document.querySelector("#phase").textContent.includes("Освоено")')
                # Load reference bodies outside the distributed wheel. Do not copy
                # reference programs into the student's profile or the product.
                testcode=ast.parse(Path('tests/test_learning.py').read_text(encoding='utf-8'))
                examples=next(ast.literal_eval(stmt.value) for stmt in testcode.body
                              if isinstance(stmt,ast.Assign) and stmt.targets[0].id=='BODIES')
                for i,body in enumerate(examples,1):
                    k=f'P.{i:02d}'
                    page.goto(url+'lesson/'+k)
                    page.wait_for_function('(k)=>document.querySelector(".intro h1")?.textContent.startsWith(k)',arg=k)
                    tab('tasks')
                    src=page.input_value('#source')
                    if k=='P.12':
                        bad='from scipy.signal import correlate2d; return correlate2d(image,kernel[:,:2],"valid")'
                        page.fill('#source',src.replace('return None',bad))
                        page.click('#assess')
                        page.wait_for_selector('#outputFolder',state='visible',timeout=65000)
                        page.click('#labSubmit')
                        assert 'Сначала' in page.inner_text('#labOutcome')
                        assert 'Освоено' not in page.inner_text('#phase')
                    page.fill('#source',src.replace('return None',body))
                    page.click('#assess')
                    page.wait_for_function('()=>document.querySelector("#phase").textContent.includes("Практика выполнена")',timeout=65000)
                    from tools.lab_examples import EXAMPLES
                    for field, value in EXAMPLES[k].items():
                        page.fill('#lab-'+field,str(value))
                    page.fill('#note',f'Лабораторная работа {k}: проведена проверка функции solve и сравнение с библиотечным ориентиром.')
                    page.click('#labSubmit')
                    page.wait_for_function('()=>document.querySelector("#phase").textContent.includes("Освоено")')
                print('12/12 lab functions',flush=True)
                page.goto(url+'history')
                page.get_by_text(f'Попытки · {len(UNITS)}',exact=True).wait_for()
                page.click('#options')
                page.click('#exit')
                p.wait(timeout=12)
                assert p.returncode==0
                print(sum(u['route']=='extra' for u in UNITS.values()),'extra, browser diagnostics',failures)
                assert not failures
            except Exception:
                print(page.url,failures,flush=True)
                page.screenshot(path=out/'route-error.png')
                raise
            finally:
                browser.close()
                if p.poll() is None:p.terminate()


if __name__=='__main__':check()
