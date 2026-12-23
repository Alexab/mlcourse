"""Replay local diagnostic scenarios. No user files or network are needed."""
import json
import tempfile
import threading

from playwright.sync_api import sync_playwright

from mlcourse.server import create_server


def check():
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        server=create_server(home)
        store,j=server.service.store,server.service.journal
        store.profile(name='PRIVATE-NAME',email='private@example.org')
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch()
        context=browser.new_context(viewport=dict(width=1366,height=768))
        url=f'http://127.0.0.1:{server.server_port}/#'
        p=context.new_page()
        p.set_default_timeout(12000)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        rows=lambda:list(map(json.loads,j.export().splitlines()))
        flush="async()=>await (await import('/journal.js')).flush()"
        try:
            print('Chromium',browser.version,flush=True)
            p.goto(url+'lesson/01.01')
            assert p.input_value('#journalMode')=='full' and p.input_value('#learnerName')=='PRIVATE-NAME'
            assert 'апробац' not in p.locator('#dialog').text_content().lower()
            assert not rows()
            p.click('#profileForm button')
            p.wait_for_selector('#localContents')
            p.click('#predict')
            p.wait_for_selector('#poeCard')
            if p.locator('#secondPrediction').count():
                p.select_option('#secondPrediction','1')
            p.click('[data-v="0"]')
            p.click('[data-explain="0"]')
            p.click('#options')
            p.wait_for_function("()=>document.querySelector('#journalPreview')?.textContent.includes('Время работы по разделам')")
            assert 'апробац' not in p.locator('#dialog').text_content().lower()
            with p.expect_download() as downloaded:
                p.click('#journalSave')
            text=downloaded.value.path().read_text(encoding='utf8')
            assert not any(v in text for v in ('PRIVATE-NAME','private@','Уменьшится',str(home)))
            exported=list(map(json.loads,text.splitlines()))
            assert [r['step_type'] for r in exported if r['kind']=='poe']==['predict','explain']
            assert any(r['kind']=='study' and r['unit']=='01.01' and r['view']=='theory' and r['ms']>0 for r in exported)
            assert exported[-1]['kind']=='export' and not exported[-1]['delivery']['pending']
            p.keyboard.press('Escape')

            # Real key repeat and rapid clicks must reflect final DOM state and counts.
            toc=p.locator('#localContents summary').first
            toc.focus()
            for _ in range(10):
                p.keyboard.down('Enter')
                p.wait_for_timeout(30)
            p.keyboard.up('Enter')
            for _ in range(4):
                toc.click()
            p.evaluate(flush)
            groups=[r for r in rows() if r['kind']=='toggle' and r.get('control')=='contents']
            print('toggles',len(groups),'changes',sum(r['count'] for r in groups),flush=True)
            assert any(r.get('repeat') for r in groups)
            assert groups[-1]['opened']==p.locator('#localContents').evaluate('e=>e.open')

            p.goto(url+'labs')
            p.locator('a[href="#lesson/P.01"]').first.click()
            p.wait_for_selector('.intro h1')
            p.click('[data-tab=tasks]')
            assert p.locator('header nav a[aria-current]').get_attribute('href')=='#labs'
            p.wait_for_timeout(40)
            p.evaluate(flush)
            assert set(j.summary()['study_ms']['P.01'])=={'theory','tasks'}
            p.goto(url+'cases')
            p.select_option('#dataset','robot4')
            p.evaluate(flush)
            assert any(r.get('menu')=='labs' and r.get('unit')=='P.01' for r in rows())
            assert any(r['kind']=='dataset' and r['dataset']=='robot4' for r in rows())
            # Model time deterministically. Keep this visit isolated from real UI timings.
            p.evaluate("""async()=>{
                const j=await import('/journal.js'),original=Date.now
                let t=original()-180000
                j.leave()
                try{
                    Date.now=()=>t
                    j.enter('#lesson/01.02')
                    j.changeView('theory')
                    t+=12000
                    await j.flush(false,true)
                    j.pythonBusy(true)
                    t+=7000
                    j.pythonBusy(false)
                    dispatchEvent(new Event('blur'))
                    t+=3000
                    dispatchEvent(new Event('focus'))
                    t+=60000
                    j.changeView('tasks')
                    document.dispatchEvent(new Event('pointerdown'))
                    t+=3400
                    j.leave()
                    j.enter('#demo/01.02')
                    j.changeView('theory')
                    t+=10000
                    j.leave()
                    await j.flush()
                }finally{Date.now=original}
            }""")
            intervals=[(r['view'],r['ms']) for r in rows() if r['kind']=='study' and r['unit']=='01.02']
            assert intervals==[('theory',12000),('theory',38000),('tasks',3400)],intervals
            p.goto(url+'map')
            for width in (1024,1366,1440,800,1024,1366):
                p.set_viewport_size(dict(width=width,height=768))
                p.wait_for_timeout(100)
            p.evaluate(flush)
            print('map resize notices',sum(r.get('code')=='ResizeObserver' for r in rows()),flush=True)
            p.goto(url+'lesson/08.10')
            p.locator('.intro h1').filter(has_text='08.10').wait_for(timeout=90000)
            p.wait_for_selector('#graphic svg')
            p.reload()
            p.wait_for_selector('#graphic svg',timeout=90000)
            p.evaluate(flush)
            print('08.10 ms',[(r['kind'],r.get('ms')) for r in rows() if r.get('unit')=='08.10' and (r.get('op')=='scene' or r['kind']=='render')],flush=True)

            # Native dialogs block the UI. Emulate the browser notifications without opening a print spooler.
            p.evaluate("()=>{dispatchEvent(new Event('beforeprint'));dispatchEvent(new Event('afterprint'))}")
            p.evaluate(flush)
            assert [r['opened'] for r in rows() if r['kind']=='print']==[True,False]
            # Acknowledgements can be lost after the server commits the batch.
            retry=p.evaluate("""async()=>{
                const j=await import('/journal.js'),original=window.fetch
                try {
                    let pending=true
                    window.fetch=async (...args)=>{
                        const reply=await original(...args)
                        if(pending&&args[0]==='/api/journal'&&JSON.parse(args[1].body).action==='add'){
                            pending=false
                            throw Error('lost acknowledgement')
                        }
                        return reply
                    }
                    j.note('mini',{item:'mini91',unit:'08.10',outcome:'correct'})
                    const first=await j.flush()
                    const second=await j.flush()
                    return [first.pending,second.pending]
                } finally {window.fetch=original}
            }""")
            assert retry[0] and not retry[1]
            assert len([r for r in rows() if r.get('item')=='mini91'])==1
            other=context.new_page()
            other.goto(url+'home')
            other.wait_for_selector('.hero')
            other.evaluate("async()=>{const j=await import('/journal.js'); window.old=j.trace();j.note('poe',{unit:'01.01',step_type:'predict',outcome:'wrong'})}")
            for mode in ('technical','off'):
                p.click('#options')
                p.select_option('#journalMode',mode)
                p.click('#modeApply')
                p.wait_for_function("()=>document.querySelector('#journalStatus')?.textContent.includes('Применено')")
                p.keyboard.press('Escape')
                other.wait_for_function("async ()=>(await import('/journal.js')).trace().epoch!==window.old.epoch")
                other.evaluate("async()=>{const j=await import('/journal.js');window.old=j.trace();j.note('poe',{unit:'01.01',step_type:'predict',outcome:'wrong'});await j.flush()}")
                assert sum(r['kind']=='poe' for r in rows())==2
            before=j.size()
            p.goto(url+'home')
            p.wait_for_selector('.hero')
            other.reload()
            other.wait_for_selector('.hero')
            other.evaluate(flush)
            assert before==j.size() and j.state()['mode']=='off'
            # Use a fake unavailable receiver to exercise pressure without writing the test flood.
            p.click('#options')
            p.select_option('#journalMode','full')
            p.click('#modeApply')
            p.wait_for_function("()=>document.querySelector('#journalStatus')?.textContent.includes('Применено')")
            pressure=p.evaluate("""async()=>{
                const j=await import('/journal.js'),original=window.fetch
                await j.flush()
                try {
                    window.fetch=async()=>{throw Error('offline')}
                    for(let i=0;i<620;i++)j.note('beat',{visible:true})
                    return await j.flush()
                } finally {window.fetch=original}
            }""")
            assert pressure['overflow']>=20 and pressure['pending']==600
            j.configure('off')
            assert not errors,errors
            print('journal modes and two tabs OK',flush=True)
        finally:
            context.close()
            browser.close()
            server.shutdown()
            server.server_close()
            server.service.jobs.close()


if __name__=='__main__':
    check()
