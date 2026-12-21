"""Exercise an installed tray in a local-links deployment, without touching the Start menu."""
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
import time

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mlcourse import __version__


def verify(source, variant, scenario, app=None):
    if scenario not in ('idle','legacy','tabs','conflict','sleeping','external'):
        raise ValueError(scenario)
    app=app or ROOT/'artifacts'/('MLCourse Класс № 3 '+source)
    assert app.resolve().is_relative_to((ROOT/'artifacts').resolve())
    old=json.loads((app/'install.json').read_text(encoding='utf-8-sig'))
    assert not old['registered_arp'] and Path(old['program_dir'])==app
    assert all(Path(p).is_relative_to(app) for p in old['shortcuts'])
    launcher=app/'launcher.exe'
    kit=ROOT/'dist'/f'MLCourse-{__version__}-{variant}-x64.exe'
    with tempfile.TemporaryDirectory(dir=ROOT/'artifacts') as tmp,sync_playwright() as pw:
        home=Path(tmp)/'Другой профиль'
        log=home/'logs/learn-launcher.log'
        proc=sp.Popen([launcher,'background',home],creationflags=sp.CREATE_NO_WINDOW)
        br=pw.chromium.launch()
        try:
            for _ in range(500):
                if log.exists() and (m:=re.search(r'http://127\.0\.0\.1:\d+/',log.read_text(encoding='utf-8-sig'))):break
                assert proc.poll() is None
                time.sleep(.1)
            else:raise TimeoutError('No tray session')
            print(scenario,m[0],flush=True)
            if scenario not in ('idle','legacy'):
                pages=[]
                for idx in range(2):
                    p=br.new_page()
                    p.goto(m[0]+'#lesson/01.01')
                    if not idx:
                        p.fill('#learnerName','Test user')
                        p.click('#profileForm button')
                    p.click('[data-tab=tasks]')
                    pages.append(p)
                pages[0].fill('#answer0','78452')
                pages[0].wait_for_function("()=>document.querySelector('#draftStatus').textContent.includes('сохранён')")
                if scenario in ('tabs','external'):
                    pages[0].fill('#note','Проверка заметки и кода')
                    pages[0].locator('#source').evaluate('''el=>{
                        el.value="print(137)"
                        el.dispatchEvent(new Event('input',{bubbles:true}))
                    }''')
                    pages[0].wait_for_function("()=>document.querySelector('#draftStatus').textContent.includes('сохранён')")
                    if scenario=='external':
                        project,=list((home/'projects'/'01.01').rglob('main.py'))
                        project.write_text('print(138)',encoding='utf8')
                if scenario=='sleeping':
                    pages[1].route('**/api/update-page',lambda route:route.abort())
                if scenario=='conflict':
                    pages[1].fill('#answer0','94')
                    pages[1].wait_for_function("()=>document.querySelector('#draftStatus button')")
            setup_log=Path(tmp)/'setup.log'
            rc=sp.run([kit,'/quiet','/local-links',f'/dir={app}',f'/log={setup_log}'],
                      creationflags=sp.CREATE_NO_WINDOW,timeout=500).returncode
            print('exit',rc,'tray',proc.poll(),setup_log.read_text(encoding='utf-8-sig')[-640:],flush=True)
            new=json.loads((app/'install.json').read_text(encoding='utf-8-sig'))
            if scenario in ('conflict','legacy','sleeping','external'):
                if scenario=='external':assert project.read_text(encoding='utf8')=='print(138)'
                assert rc==10 and proc.poll() is None and old==new
            else:
                assert rc==0 and proc.wait(timeout=10)==0 and new['runtime_dir']!=old['runtime_dir']
                assert new['product_version']==__version__
                assert len(new['shortcuts'])==6 and all(Path(link).name.startswith('ML Course — ') for link in new['shortcuts'])
                if scenario!='idle':
                    import sqlite3
                    db=sqlite3.connect(home/'progress/learn-v6.sqlite')
                    try:
                        draft=json.loads(db.execute('select body from drafts').fetchone()[0])
                        assert draft['answers']['answer0']=='78452'
                        assert draft['note']=='Проверка заметки и кода'
                        assert draft['editor']['text']=='print(137)'
                    finally:db.close()
                    assert not pages[0].is_closed()
        finally:
            br.close()
            if proc.poll() is None:
                sp.run([launcher,'exit',home],creationflags=sp.CREATE_NO_WINDOW,timeout=10)
                proc.wait(timeout=25)


if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[3]=='legacy':
        previous=Path(sys.argv[1]).resolve(strict=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'artifacts') as tmp:
            app=Path(tmp)/'Прежняя версия'
            sp.run([previous,'/quiet','/local-links',f'/dir={app}'],
                   creationflags=sp.CREATE_NO_WINDOW,timeout=500,check=True)
            assert not json.loads((app/'install.json').read_text(encoding='utf-8-sig')).get('update_protocol')
            verify('',sys.argv[2],'legacy',app)
    else:
        verify(*sys.argv[1:])
