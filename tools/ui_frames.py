"""Exercise every playback sequence through Chromium in an isolated profile."""
import json
import tempfile
import threading
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

from mlcourse.courseware import UNITS
from mlcourse.server import create_server


def check():
    out=Path('artifacts')
    out.mkdir(exist_ok=True)
    run=out/'playback'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    run.mkdir(parents=True)
    print('Playback log',run,flush=True)
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        server=create_server(Path(home))
        server.service.store.profile(name='Проверка интерфейса')  # Skip the first-start form.
        server.service.journal.configure('full')
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch()
        p=browser.new_page(viewport={'width':1366,'height':825})
        p.set_default_timeout(12000)
        origin=f'http://127.0.0.1:{server.server_port}/'
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('console',lambda m:errors.append(m.text[:180]) if m.type in ['error','warning'] else None)
        p.on('request',lambda r:errors.append(r.url[:100]) if not r.url.startswith((origin,'blob:','data:')) else None)

        p.evaluate('performance.setResourceTimingBufferSize(20000)')

        def open_page(key,demo=True):
            nonlocal k
            k=key
            p.evaluate('performance.clearResourceTimings()')
            p.goto(origin+('#demo/' if demo else '#lesson/')+key)
            # A cold start can train several comparison models (notably 08.10).
            # Keep the independent playback deadline below for subsequent steps.
            p.locator('.intro h1').filter(has_text=key).wait_for(timeout=60000)
            p.wait_for_selector('#formula .katex' if UNITS[key].get('interactive',True) else '#explanation table')

        report={}
        k='01.04'
        try:
            open_page('01.04',False)
            assert not p.locator('#root a[href^="#demo/"]').count()
            assert 'Ваш прогноз' not in p.inner_text('#root')
            assert 'Средняя абсолютная ошибка' in p.inner_text('#explanation')
            p.locator('#explanation .definition').filter(has_text='MAE').first.click()
            assert 'Среднее абсолютное' in p.inner_text('dialog')
            p.click('#closeDialog')
            p.click('header a[href="#demo"]')
            p.click('main a[href="#demo/01.07"]')
            p.wait_for_selector('#leaveDemo')
            before=p.inner_text('.matrix')
            p.click('#play')
            p.wait_for_function("a=>document.querySelector('.matrix').innerText!==a",arg=before)
            p.click('#play')
            assert p.locator('.observations>div').count()==12
            p.click('#leaveDemo')
            p.wait_for_selector('#another',state='attached')
            assert p.url.endswith('#lesson/01.04')
            for k in UNITS:
                if k.endswith('.01'):
                    print('Playback chapter', k, flush=True)
                open_page(k)
                if not UNITS[k].get('interactive',True):
                    assert not p.locator('.lab').count()
                    continue
                # Exercise the real playback timer, then advance manually.
                if p.is_visible('#play'):
                    p.select_option('#speed','600')
                result=p.evaluate(r"""async ()=>{
                  const el=q=>document.querySelector(q),step=el('#step')
                  const output={frames:0,played:false,same:[],noGraphChange:[],invalid:[]}
                  let graphic,description
                  output.elapsed=[]
                  output.timings=[]
                  const record=step=>{
                    const resources=performance.getEntriesByType('resource')
                    const request=resources.filter(e=>/\/api\/(open|scene|demo)$/.test(e.name)).at(-1)
                    const now=performance.now()
                    output.timings.push({
                      step,
                      kind:step===0?'initial':step===1?'timer':'manual',
                      api:request?.duration??null,
                      // Includes scheduling and DOM work, not GPU paint time.
                      toDOM:request?now-request.responseEnd:null
                    })
                    performance.clearResourceTimings()
                  }
                  for(let i=0;i<130;i++){
                    if(i){
                      const oldSeq=el('#graphic').getAttribute('data-render-seq')
                      if(i===1){
                        if(!el('#play').innerText.includes('Пуск'))throw Error('Missing start')
                        el('#play').click()
                      }else el('#next').click()
                      const start=performance.now(),end=start+8000
                      while(oldSeq===el('#graphic').getAttribute('data-render-seq')){
                        if(performance.now()>end)throw new Error('No step '+i)
                        await new Promise(r=>setTimeout(r,5))
                      }
                      output.elapsed.push(Math.round(performance.now()-start))
                      if(i===1){
                        if(el('#play').innerText.includes('Пауза'))el('#play').click()
                        if(step.value!=='1'||el('#play').innerText.includes('Пауза'))throw Error('Playback')
                        output.played=true
                      }
                    }
                    record(i)
                    const html=el('#graphic').innerHTML.replace(/clip-[a-z0-9]+/g,'clip')
                    const msg=el('.frame').innerText
                    if(/undefined|NaN|Infinity/.test(msg+html)||!msg||!html)output.invalid.push(i)
                    if(html===graphic)output.noGraphChange.push(i)
                    if(html===graphic&&msg===description)output.same.push(i)
                    description=msg;graphic=html
                    output.frames++
                    if(el('#next').disabled)break
                  }
                  output.end=step.value
                  if(output.frames===1&&el('.player').offsetHeight)throw Error('static player')
                  return output
                }""")
                report[k]=result
                (run/(k+'.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
                if result['same'] or result['invalid'] or result['noGraphChange']:
                    raise AssertionError((k,result))
                if k in ['01.05','01.07','03.01','03.02','02.06','07.02','08.03','04.09','11.04']:
                    p.locator('.lab').scroll_into_view_if_needed()
                    p.screenshot(path=out/('end-'+k+'.png'))
                if k=='03.09':
                    p.wait_for_selector('.player',state='hidden')
                    assert p.locator('[data-key=mode] option').all_text_contents()==['Softmax','Независимые сигмоиды']
                    p.select_option('[data-key=mode]','1')
                    p.wait_for_function("()=>document.querySelector('#metrics')?.textContent.includes('1,707')")
                    p.wait_for_selector('.player',state='hidden')
                if k=='03.10':
                    assert not p.locator('[data-key=mode]').count()
                    p.wait_for_selector('.player')
            for key,step in [('01.04',1),('01.05',9),('01.07',11),('03.01',6),('03.02',8),('11.03',3)]:
                open_page(key,False)
                p.locator('#step').evaluate("(el,n)=>{el.value=n;el.dispatchEvent(new Event('input'))}",step)
                p.wait_for_function("n=>document.querySelector('#stepNumber').textContent.startsWith(n+' /')&&document.querySelector('#computation .active')",arg=step)
                p.wait_for_timeout(300)
                p.locator('.lab').scroll_into_view_if_needed()
                p.wait_for_timeout(1300)
                p.screenshot(path=out/('read-'+key+'.png'))
            print('Playback:',len(report),'pages,',sum(r['played'] for r in report.values()),'timers,',sum(r['frames'] for r in report.values()),'frames. Errors:',errors[:8])
            assert not errors
            assert set(report)=={key for key,unit in UNITS.items() if unit.get('interactive',True)}
            assert not any(v['invalid'] or v['same'] or v['noGraphChange'] for v in report.values())
        except Exception as exc:
            failure=run/('frames-error-'+k)
            info=p.evaluate("""()=>({url:location.hash,step:document.querySelector('#step')?.value,
              timings:performance.getEntriesByType('resource').slice(-8).map(e=>[e.name,e.startTime,e.responseStart,e.responseEnd]),
              now:performance.now()})""")
            info.update(lesson=k,exception=repr(exc),browserErrors=errors)
            print(k,info,errors,flush=True)
            Path(str(failure)+'.json').write_text(json.dumps(info),encoding='utf8')
            p.screenshot(path=str(failure)+'.png')
            raise
        finally:
            (out/'frames.json').write_text(json.dumps(report,indent=2),encoding='utf8')
            browser.close()
            server.shutdown()
            server.server_close()
            server.service.jobs.close()


if __name__=='__main__':
    check()
