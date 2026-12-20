"""Capture the student view and the model at its start, midpoint and end."""
import tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from mlcourse.courseware import UNITS
from mlcourse.server import create_server
from contextlib import contextmanager
@contextmanager
def visit():
    with tempfile.TemporaryDirectory() as h,sync_playwright() as pw:
        server=create_server(Path(h))
        server.service.store.profile(name='Проверка интерфейса')  # Skip the first-start form.
        threading.Thread(target=server.serve_forever,daemon=True).start()
        b=pw.chromium.launch()
        p=b.new_page(viewport=dict(width=1366,height=768))
        p.set_default_timeout(45000)
        def go(k):
            p.goto(f'http://127.0.0.1:{server.server_port}/#lesson/'+k)
            p.wait_for_function('k=>document.querySelector(".intro h1")?.textContent.startsWith(k)',arg=k)
            p.wait_for_selector('#formula .katex' if UNITS[k].get('interactive',True) else '#explanation table')
            p.evaluate('document.fonts.ready')
        try:yield p,go
        finally:
            b.close();server.shutdown();server.server_close();server.service.jobs.close()

import sys,json
COURSE_EDITION='dev6'
from PIL import Image,ImageDraw

def audit():
    dest=Path('artifacts')/('reading-'+COURSE_EDITION)
    dest.mkdir(exist_ok=True,parents=True)
    stats={}
    with visit() as (p,go):
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.on('request',lambda r: errors.append(r.url) if not r.url.startswith(('http://127.0.0.1:','blob:','data:')) else None)
        for k in UNITS:
            folder=dest/k
            folder.mkdir(exist_ok=True)
            if (folder/'check.json').exists() and '--fresh' not in sys.argv and k not in sys.argv and '--panels' not in sys.argv:
                stats[k]=json.loads((folder/'check.json').read_text(encoding='utf8'))
                continue
            print(k,flush=True)
            go(k)
            if '--panels' in sys.argv:
                panel=folder/'check.json'
                stats[k]=json.loads(panel.read_text(encoding='utf8'))
                stats[k]['frames']=collect_plots(p,folder)
                panel.write_text(json.dumps(stats[k],ensure_ascii=False),encoding='utf8')
                continue
            p.screenshot(path=folder/'first.jpg',quality=84)
            p.evaluate("""()=>document.querySelectorAll('#explanation details').forEach(e=>e.open=true)""")
            def wide():
                return p.evaluate("""()=>[...document.querySelectorAll('#explanation .katex-display,#formula .katex-display')].filter(k=>k.innerText.trim()&&k.parentElement.scrollWidth>k.parentElement.clientWidth+3).map(e=>e.querySelector('annotation')?.textContent)""")
            data=dict(formulas=wide(), blocks=p.locator('#explanation').inner_text(),diagnostics=[])
            p.screenshot(path=folder/'theory.jpg',full_page=True,quality=84)
            data['width']={}
            if COURSE_EDITION!='dev5':
                for w,h in [(1536,864),(1920,1080),(390,820),(1366,768)]:
                    p.set_viewport_size(dict(width=w,height=h))
                    data['width'][w]=dict(wide=wide(),overflow=p.evaluate('document.documentElement.scrollWidth>innerWidth'))
            data['frames']=collect_plots(p,folder)
            p.click('[data-tab=tasks]')
            if p.locator('details.python summary').count():p.click('details.python summary')
            p.wait_for_selector('#source')
            p.screenshot(path=folder/'tasks.jpg',full_page=True,quality=78)
            data['diagnostics']=errors[:]
            errors.clear()
            (folder/'check.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
            stats[k]=data
            if len(stats)%10==0:print(len(stats),k,flush=True)
    print('Totals',len(stats),'wide',sum(bool(s['formulas']) for s in stats.values()),'errors',[(k,v['diagnostics']) for k,v in stats.items() if v['diagnostics']])
    sheets(dest)
def collect_plots(p,folder):
    if not p.locator('#step').count():return []
    # Exclude floating toolbar overlays from element captures only. Full-page
    # captures retain the student's actual viewport, text and navigation.
    original=p.viewport_size
    p.set_viewport_size(dict(width=original['width'],height=2400))
    frames=[]
    lim=int(p.get_attribute('#step','max'))
    for t in sorted(set([0,lim//2,lim])):
        if t!=int(p.input_value('#step')):
            p.eval_on_selector('#step',"""(s,t)=>{window.oldFrame=document.querySelector('#graphic').firstElementChild;s.value=t;s.dispatchEvent(new Event('input',{bubbles:true}))}""",t)
            p.wait_for_function("t=>window.oldFrame!==document.querySelector('#graphic').firstElementChild && +document.querySelector('#step').value===Math.min(t,+document.querySelector('#step').max)",arg=t)
        t=int(p.input_value('#step'))
        frames.append(p.locator('.frame').inner_text())
        p.locator('#graphic').evaluate("e=>e.scrollIntoView({block:'center'})")
        p.locator('#graphic').screenshot(path=folder/f'plot{t:03}.jpg',quality=87,style='.journey,.timeline{visibility:hidden!important}')
    p.set_viewport_size(original)
    return frames


def sheets(dest):
    for j in range(0,len(UNITS),10):
        sheet=Image.new('RGB',(1260,10*134),'white')
        drawer=ImageDraw.Draw(sheet)
        for i,k in enumerate(list(UNITS)[j:j+10]):
            drawer.text((4,134*i+10),k,fill='black')
            check=json.loads((dest/k/'check.json').read_text(encoding='utf8'))
            plots=sorted((dest/k).glob('plot*.jpg'),key=lambda f:f.stat().st_mtime,reverse=True)
            files=['first.jpg','theory.jpg']+[f.name for f in sorted(plots[:len(check['frames'])])]+['code.jpg','tasks.jpg','notes.jpg']
            for n,name in enumerate(files):
                img=Image.open(dest/k/name)
                img.thumbnail((150,131))
                sheet.paste(img,(42+n*152,i*134))
        sheet.save(dest/f'overview{j//10}.jpg',quality=90)
if __name__=='__main__':audit()
