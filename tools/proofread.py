"""Capture actual student content at CSS resolution for proofreading (no scaling)."""
from io import BytesIO
from pathlib import Path
import sys
import json
from PIL import Image
from tools.reading import visit, UNITS


def capture(page, dest, tag, query, bottom=None):
    box = page.locator(query).first.bounding_box()
    box['x'] -= 30
    box['width'] += 60
    if bottom:
        last = page.locator(bottom).last.bounding_box()
        box["height"] = last["y"] + last["height"] - box["y"] + 4
    box["y"] += page.evaluate("scrollY")
    img = Image.open(BytesIO(page.screenshot(clip=box, full_page=True)))
    count = 0
    start = 0
    while start < img.height:
        stop = min(start + 1430, img.height)
        if stop < img.height:
            for i in range(stop, stop-114, -1):
                if img.crop((7, i-2, img.width-7, i+2)).convert("L").getextrema()[0] > 145:
                    stop = i
                    break
        img.crop((0,start,img.width,stop)).save(dest/f"{tag}{count}.png", compress_level=1)
        count += 1
        if stop == img.height:
            break
        start = stop - 25
    return count


def main():
    out = Path("artifacts")/sys.argv[1]
    out.mkdir(exist_ok=True, parents=True)
    with visit() as (page,go):
        for key in sys.argv[2:] or UNITS:
            dest = out/key
            dest.mkdir(exist_ok=True)
            data = {}
            go(key)
            page.emulate_media(reduced_motion="reduce")
            page.add_style_tag(content="""
                .journey { visibility:hidden!important }
                .timeline { position:static!important }
                * { scroll-behavior:auto!important }
            """)
            page.evaluate("document.querySelectorAll('#theory details:not(#localContents)').forEach(e=>e.open=true)")
            page.evaluate("document.fonts.ready")
            data['body']=capture(page,dest,'body','#theory','.takeaway')
            # Include an early step before fast convergence and the class transition in LDA/QDA.
            lim=int(page.get_attribute('#step','max')) if page.locator('#step').count() else 0
            extra = {1} if lim>2 else set()
            if key in ('06.08','06.07','06.09'): extra.add(22)
            if key=='03.02': extra.add(8)
            if key in ('P.06','P.08','P.02','P.01'): extra.add(2)
            if key in ('P.11','11.03','11.05'): extra.update([2,3,4])
            if key in ('11.05','X.23'): extra.add(4)
            if key=='X.08':
                # Missingness is seed-dependent. Choose a row that actually uses a surrogate.
                missing=page.evaluate("""()=>[...document.querySelectorAll('#computation tr')].filter(r=>r.querySelector('td')).findIndex(r=>r.cells[2]?.innerText.trim()==='1')""")
                if missing>0: extra.add(missing)
            for step in sorted({lim//2,lim}|extra):
                if step:
                    page.eval_on_selector('#step',"""(s,t)=>{window.oldFrame=document.querySelector('#graphic').firstElementChild;s.value=t;s.dispatchEvent(new Event('input',{bubbles:true}))}""",step)
                    page.wait_for_function("t=>window.oldFrame!==document.querySelector('#graphic').firstElementChild && +document.querySelector('#step').value===Math.min(t,+document.querySelector('#step').max)",arg=step)
                    data[f's{step}_']=capture(page,dest,f's{step}_','.frame','#graphic')
            page.click('[data-tab=tasks]')
            if page.locator('details.python summary').count():page.click('details.python summary')
            page.wait_for_function("document.querySelector('#source')?.value?.length")
            page.eval_on_selector('#source','e=>e.style.height=(e.scrollHeight+6)+"px"')
            page.evaluate('scrollTo(0,0)')
            data['code']=capture(page,dest,'code','#pythonBox','#source')
            page.evaluate('scrollTo(0,0)')
            data['tasks']=capture(page,dest,'tasks','#tasks')
            (dest/'index.json').write_text(json.dumps(data))
            print(key,data,flush=True)


def variations():
    """Additional stops for small widgets and scenes without a timer."""
    from mlcourse.courseware import READING
    settings = dict(residual=-3,alarms=.75,votes=1.2,variance=16,bernoulli=-2,
                    soft=2,prior=-2.5,entropy=.5,partition=.05,correlation=-.75,
                    bayes=.1,lda=2,kl=.3,chain=.95,dropout=.75,forget=.5,
                    gru=.25,projection=32,clusters=.64)
    out = Path('artifacts/proof-variations')
    with visit() as (page,go):
        for key in UNITS:
            figures=READING[key].get('figures',[])
            if not figures and key!='05.07':
                continue
            go(key)
            dest=out/key
            dest.mkdir(exist_ok=True,parents=True)
            data={}
            page.add_style_tag(content='.journey { visibility:hidden!important } .timeline {position:static!important}')
            for name in figures:
                selector=f'[data-figure="{name}"]'
                page.eval_on_selector(selector+' input',"""(s,t)=>{s.value=t;s.dispatchEvent(new Event('input',{bubbles:true}))}""",settings[name])
                data[name]=capture(page,dest,name,selector)
            if key in ('05.07','03.09'):
                name,values=('alpha',[.015,.15]) if key=='05.07' else ('mode',[2,1])
                for i,v in enumerate(values):
                    page.evaluate("window.oldFrame=document.querySelector('#graphic').firstElementChild")
                    selector=f'[data-key="{name}"]'
                    if name=='mode':
                        page.select_option(selector,str(v))
                    else:
                        page.eval_on_selector(selector,"(s,t)=>{s.value=t;s.dispatchEvent(new Event('input',{bubbles:true}))}",v)
                    page.wait_for_function("()=>window.oldFrame!==document.querySelector('#graphic').firstElementChild")
                    tag=f'variation{i}_'
                    data[tag]=capture(page,dest,tag,'.frame','#metrics')
            (dest/'index.json').write_text(json.dumps(data))
            print(key,data,flush=True)


def calculations():
    """Isolate a calculation after moving off the starting values."""
    out = Path('artifacts/proof-calculations')
    with visit() as (page,go):
        for key in sys.argv[2:] or UNITS:
            go(key)
            limit = int(page.get_attribute('#step','max')) if page.locator('#step').count() else 0
            if not limit:
                continue
            step = max(1,limit//2)
            if key in ('07.01','07.02','P.07'):
                step = 1
            if key in ('11.03','11.05','P.11'):
                step = min(4,limit)
            dest = out/key
            dest.mkdir(exist_ok=True,parents=True)
            page.add_style_tag(content='.journey { visibility:hidden!important } .timeline {position:static!important}')
            page.eval_on_selector('#step',"""(s,t)=>{window.oldFrame=document.querySelector('#graphic').firstElementChild;s.value=t;s.dispatchEvent(new Event('input',{bubbles:true}))}""",step)
            page.wait_for_function("()=>window.oldFrame!==document.querySelector('#graphic').firstElementChild")
            step=int(page.input_value('#step'))
            tag=f'calc{step}_'
            count=capture(page,dest,tag,'#formula','#explain')
            (dest/'index.json').write_text(json.dumps({tag:count}))
            print(key,step,flush=True)


if __name__ == '__main__':
    if '--variations' in sys.argv:
        variations()
    elif '--math' in sys.argv:
        calculations()
    else:
        main()
