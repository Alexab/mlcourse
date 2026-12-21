"""Exercise all prediction cards from fresh, repeated and manually edited states."""
from pathlib import Path
import json
import platform
import sys
import subprocess
from datetime import datetime
from tools.reading import visit
from mlcourse.experiments import POE


def verify():
    dest=Path("artifacts")/datetime.now().strftime("predictions-%Y%m%d-%H%M%S")
    dest.mkdir(parents=True)
    with visit() as (page,go):
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.set_default_timeout(12000)
        evidence=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                      os=platform.platform(),browser=page.context.browser.version,
                      viewport=page.viewport_size,mode="checkout",theme="default",seed=0,lessons={})
        for key,spec in POE.items():
            go(key)
            rows=evidence['lessons'][key]=[]
            for trial in range(3):
                if trial==2:
                    knob=page.locator('#knobs input[type=range]:visible,#knobs select:visible').first
                    if knob.count():
                        knob.evaluate("""e=>{if(e.tagName==='SELECT'){e.selectedIndex=(e.selectedIndex+1)%e.options.length}
                        else e.value=e.value===e.max?e.min:e.max
                        e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}""")
                        page.wait_for_timeout(450)
                with page.expect_response('**/api/forecast') as request:
                    page.click('#predict')
                result=request.value.json()
                a,b=(result[x] for x in ('before','after'))
                m=spec['metric']
                assert a['state']!=b['state'] and all(isinstance(s['metrics'][m],(float,int)) for s in (a,b)),key
                if spec.get('secondMetric'):page.select_option('#secondPrediction','0')
                page.click('#poeCard [data-v="1"]')
                page.click('#judgement [data-explain="%s"]'%spec['correctExplain'])
                assert 'Верное объяснение' in page.inner_text('#explainOutcome'),key
                row=[a['state'],b['state'],a['metrics'][m],b['metrics'][m],page.inner_text('#poeCard')]
                if rows:assert rows[0]==row,key
                rows.append(row)
            (dest/'checks.json').write_text(json.dumps(evidence,ensure_ascii=False),encoding='utf8')
            print(key,rows[0][2:4],flush=True)
        assert not errors,errors


if __name__=='__main__':verify()
