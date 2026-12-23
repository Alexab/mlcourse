"""Exercise actual lesson feedback and verify the exported data, using a synthetic profile."""
import argparse
import json
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright
from mlcourse import choices, problems
from mlcourse.server import create_server
from mlcourse import lab_reports
from tools.lab_examples import valid_summary


def forms(page):
    examples = {key: lab_reports.validate(key,valid_summary(key)) for key in lab_reports.SCHEMAS}
    checks = page.evaluate("""async ([schemas, examples])=>{
        const {labForm,readLabSummary,restoreLabDraft,summaryBlock,validateLab}=await import('/labforms.js')
        const {selectReport}=await import('/report.js')
        const host=document.createElement('section')
        document.body.append(host)
        const reviewed=[]
        for(const [key,form] of Object.entries(schemas)){
            const summary=examples[key]
            host.innerHTML=labForm(form,{phase:2})
            const first=host.querySelector('input')
            first.value='0'
            const draft=readLabSummary()
            host.innerHTML=labForm(form,{phase:2})
            restoreLabDraft(draft,form)
            if(host.querySelector('input').value!=='0'||!validateLab(form,readLabSummary()))throw Error(key+' draft')
            restoreLabDraft(summary,form)
            if(validateLab(form,readLabSummary()))throw Error(key+' filled')
            const record={unit:key,answers:{summary},note:'lab-note'}
            const raw={attempts:[record],pins:[],progress:{}}
            const filtered=selectReport(raw,{notes:false,answers:true},()=>true).attempts[0]
            if(filtered.note||filtered.answers)throw Error(key+' privacy')
            const report=JSON.parse(JSON.stringify(selectReport(raw,{notes:true},()=>true)))
            host.innerHTML=summaryBlock(report.attempts[0].answers.summary,form)
            for(const f of form.fields){
                if(summary[f.key]==null)continue
                const row=[...host.querySelectorAll('tr')].find(r=>r.cells[0].textContent===f.label)
                if(!row||row.cells[1].textContent!==String(summary[f.key]))throw Error(key+' '+f.key)
            }
            reviewed.push(key)
        }
        host.remove()
        return reviewed
    }""",[lab_reports.SCHEMAS,examples])
    assert checks==list(examples)
    print(len(checks), 'lab drafts, corrections and report projections', flush=True)


def all_explanations(page):
    items = [(unit, i, j, why) for unit, bank in choices.BANK.items()
             for i, (_, options) in enumerate(bank) for j, (_, _, why) in enumerate(options)]
    failures = page.evaluate(r"""async items=>{
      const {inline}=await import('/app.js')
      const host=document.createElement('div')
      host.className='feedback';host.style.width='280px'
      document.body.append(host)
      const failures=[]
      for(const row of items){
        const why=row[3]
        host.innerHTML=inline(why)
        const math=host.querySelectorAll('.katex-html')
        const expected=(why.match(/\$[^$\n]+\$/g)||[]).length
        const plain=host.cloneNode(true)
        plain.querySelectorAll('.katex,code').forEach(n=>n.remove())
        if(math.length!==expected||host.querySelector('.katex-error,script,img')||
           /(\$|\\[a-z]+|\*\*|`)/i.test(plain.textContent))failures.push(row)
        if(host.scrollWidth>host.clientWidth+1)failures.push([...row,'wide'])
      }
      host.innerHTML=inline('<img src=x> & > (3 < 5)')
      if(host.children.length||host.textContent!=='<img src=x> & > (3 < 5)')failures.push('escaping')
      host.remove()
      return failures
    }""", items)
    assert not failures, (len(failures), failures[:16])
    print(f'{len(items)} explanations from {sum(map(len, choices.BANK.values()))} questions', flush=True)


def check(browser_name):
    with tempfile.TemporaryDirectory() as home, sync_playwright() as pw:
        server = create_server(Path(home))
        store = server.service.store
        store.profile(name='ProfileMarker', email='contact@example.invalid')
        server.service.journal.configure('full')
        key = '01.01'
        seed = next(s for s in range(5000) if problems.problem(key, s, 1)[1] == 5/21)
        with_attempt = store.attempt(key)
        with store.db() as db:
            db.execute("UPDATE attempts SET seed=? WHERE id=?", (seed, with_attempt['id']))
        store.save_diagnostic(0, 1, '00.03', {'d': 'DiagMarker'})
        store.record_case('check', 'robot2', answers={'q1': 'CaseMarker'}, verdict=[False])
        for name in ['robot2','robot2','ai4i']:
            store.record_case('compare', name, 'tree', 'random', {'depth': 3},
                              {'Контроль': .45, 'Обучение': .6, 'Macro-F1': .35})
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/#'
        browser = getattr(pw, browser_name).launch()
        page = browser.new_page(viewport={'width': 1366, 'height': 768})
        page.set_default_timeout(60000)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        def download(button):
            with page.expect_download() as waiting:
                page.click(button)
            return waiting.value.path().read_text(encoding='utf8')
        try:
            page.goto(url+'lesson/01.01')
            page.click('[data-tab=tasks]')
            page.wait_for_selector('#answer1')
            all_explanations(page)
            forms(page)
            for value,ok in [('or',False),('and',True)]:
                page.fill('.checkpoint input',value)
                page.click('.checkpoint button')
                assert ('✓' in page.inner_text('.checkpoint [role=status]')) == ok
            for value, cause in [('0,238','precision'),('−0,2381','sign'),('0,2381','correct'),('0.2381','correct')]:
                page.fill('#answer1', value)
                page.click('[data-review="1"]')
                page.wait_for_selector('#result1[data-reason="'+cause+'"]:not(:empty)')
                if cause=='precision':
                    assert '2381' not in page.inner_text('#result1')
            for i in range(1, 5):
                page.click('[data-hint="1"]')
                page.wait_for_selector(f'#hint1 .note:nth-child({i})')
            assert len(set(page.locator('#hint1 p').all_text_contents())) == 4
            right = int(choices.correct(key,seed)['0'])
            for pick in [(right+1)%4, right]:
                page.check(f'input[name=choice0][value="{pick}"]')
                page.click('[data-review="3"]')
                page.wait_for_selector('#why0.bad' if pick!=right else '#why0.feedback:not(.bad)')
            page.goto(url+'lesson/P.02')
            page.wait_for_function("()=>document.querySelector('.intro h1')?.textContent.startsWith('P.02')")
            page.click('[data-tab=tasks]')
            first = page.locator('#labReportSection [data-field]').first
            first.fill('3')
            page.fill('#note','SavedMarker')
            page.click('#writeNote')
            page.locator('#source').evaluate('(el)=>el.setSelectionRange(9,15)')
            page.click('.labLinks a[href="#lesson/02.02"]')
            page.wait_for_function("()=>document.querySelector('.intro h1')?.textContent.startsWith('02.02')")
            page.wait_for_selector('#modelTitle:not(:empty)')
            page.go_back()
            page.wait_for_selector('#labReportSection [data-field]')
            assert first.input_value()=='3' and page.input_value('#note')=='SavedMarker'
            page.wait_for_function("()=>document.querySelector('#source').selectionStart===9 && document.querySelector('#source').selectionEnd===15")
            page.click('.labLinks a[href="#lesson/02.03"]')
            page.wait_for_selector('#lessonReturn[href="#lesson/P.02"]')
            page.click('#lessonReturn')
            page.wait_for_selector('#labReportSection [data-field]')
            assert first.input_value()=='3' and page.input_value('#note')=='SavedMarker'
            page.wait_for_function("()=>document.querySelector('#source').selectionStart===9 && document.querySelector('#source').selectionEnd===15")
            page.goto(url+'cases/robot2')
            page.wait_for_selector('#caseHistory details')
            assert page.locator('#caseHistory section').count()==1
            for scope,n in [('dataset',2),('all',3),('session',0)]:
                page.select_option('#caseScope', scope)
                if n:
                    data=json.loads(download('#caseSave'))
                    assert data['scope']==scope and len(data['runs'])==n
                else:
                    assert page.is_disabled('#caseSave')
            page.select_option('#dataset','ai4i')
            page.select_option('#caseScope','dataset')
            assert len(json.loads(download('#caseSave'))['runs'])==1
            store.update(store.attempt('P.01'),note='NoteMarker',
                         answers={'summary': {'dataset':'SummaryMarker'}},code_pass={'output':'SecretOutput'})
            store.update(store.attempt('01.02'),answers={'0':'AnswerMarker'})
            page.goto(url+'history')
            page.check('#answersOpt')
            page.wait_for_selector('#preview .reportAnswers')
            markers=['ProfileMarker','contact@example.invalid','NoteMarker','SummaryMarker',
                     'AnswerMarker','CaseMarker','DiagMarker','SavedMarker']
            for button in ['#json','#html']:
                text=download(button)
                assert 'SecretOutput' not in text
                assert not [m for m in markers if m not in text], (button,[m for m in markers if m not in text])
            for box in ['answersOpt','profileOpt','notesOpt','casesOpt','diagnosticOpt','drawOpt','also']:
                page.uncheck('#'+box)
            page.wait_for_selector('#preview .panel')
            for button in ['#json','#html']:
                text=download(button)
                assert not [m for m in markers if m in text], button
            assert not errors, errors[:3]
            print(browser_name,'precision, hints, retries, theory round trip, comparisons, HTML/JSON OK')
        finally:
            browser.close()
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--browser', choices=['chromium','firefox'], default='chromium')
    check(parser.parse_args().browser)
