"""Loopback-only HTTP transport for the local course."""
from __future__ import annotations

from collections import OrderedDict
import copy
import json
import mimetypes
import os
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import __version__,problems,labs,transfer,choices,lab_reports
from .courseware import LEADS,SLIDE_INDEX,SLIDE_ACTIONS,DETAILS,UNITS,SOURCES,GLOSSARY,GLOSSARY_FORMS,WIDGETS,BASE,ROUTES,lesson,model,code
from .storage import Store,fingerprint
from . import prep
from .journal import Journal
from .runs import Jobs
from .updates import UpdateBarrier
from .cases import CASES,compare,public_questions,check_questions

UI=BASE/'ui'

DIAGNOSTIC_QUESTIONS=[
    {
        'id':'py1',
        'topic':'python',
        'topicTitle':'Python и NumPy',
        'question':'Что вернёт выражение `np.array([[1, 2, 3], [4, 5, 6]]).sum(axis=0)` в NumPy?',
        'options':[
            ('`array([5, 7, 9])`',True,'Суммирование по оси `axis=0` объединяет строки и возвращает суммы по столбцам.'),
            ('`array([6, 15])`',False,'Это сумма по строкам (`axis=1`), а не по `axis=0`.'),
            ('`21`',False,'Общая сумма получается без указания `axis`.'),
            ('`array([1, 2, 3, 4, 5, 6])`',False,'Метод `sum(axis=0)` сжимает матрицу по первой оси, а не разворачивает её.'),
        ],
    },
    {
        'id':'py2',
        'topic':'python',
        'topicTitle':'Python и NumPy',
        'question':'Дан список `xs = [2, 4, 6, 8]`. Что получится в результате среза `xs[1:3]`?',
        'options':[
            ('`[4, 6]`',True,'Индексация в Python начинается с `0`, левая граница `1` включается, правая `3` не включается.'),
            ('`[2, 4, 6]`',False,'Элемент с индексом `0` пропускается, а элемент `3` не включается.'),
            ('`[4, 6, 8]`',False,'Правая граница среза `3` в Python не включается.'),
            ('`[2, 4]`',False,'Срез `[1:3]` начинается с индекса `1` (значение `4`), а не с начала списка.'),
        ],
    },
    {
        'id':'la1',
        'topic':'linalg',
        'topicTitle':'Линейная алгебра',
        'question':'Чему равно скалярное произведение векторов $u = (2, -1, 3)$ и $v = (1, 4, 2)$?',
        'options':[
            ('$4$',True,'$2\\cdot 1 + (-1)\\cdot 4 + 3\\cdot 2 = 2 - 4 + 6 = 4$.'),
            ('$12$',False,'Второе слагаемое отрицательно: $(-1)\\cdot 4 = -4$, а не $+4$.'),
            ('$(2, -4, 6)$',False,'Это вектор поэлементных произведений, а не скалярное произведение.'),
            ('$0$',False,'$2 - 4 + 6 = 4 \\neq 0$, векторы не ортогональны.'),
        ],
    },
    {
        'id':'la2',
        'topic':'linalg',
        'topicTitle':'Линейная алгебра',
        'question':'Какова размерность произведения матриц $AB$, если $A$ имеет размер $5 \\times 3$, а $B$ — размер $3 \\times 2$?',
        'options':[
            ('$5 \\times 2$',True,'При умножении $(m \\times k)(k \\times n)$ внутренняя размерность $k$ сворачивается и остаётся $m \\times n$.'),
            ('$3 \\times 3$',False,'Внутренняя размерность $3$ исчезает при суммировании по столбцам $A$ и строкам $B$.'),
            ('$2 \\times 5$',False,'Число строк берётся от левой матрицы ($5$), а число столбцов — от правой ($2$).'),
            ('Умножение невозможно',False,'Число столбцов $A$ ($3$) равно числу строк $B$ ($3$), поэтому произведение определено.'),
        ],
    },
    {
        'id':'pr1',
        'topic':'prob',
        'topicTitle':'Вероятность и статистика',
        'question':'Монету подбрасывают два раза независимо. Вероятность орла в одном броске равна $0{,}5$. Какова вероятность, что оба раза выпадет орёл?',
        'options':[
            ('$0{,}25$',True,'Для независимых событий вероятности перемножаются: $0{,}5 \\cdot 0{,}5 = 0{,}25$.'),
            ('$0{,}5$',False,'$0{,}5$ — вероятность орла в одном броске, а не в двух подряд.'),
            ('$1{,}0$',False,'Вероятности независимых событий перемножаются, а не складываются.'),
            ('$0{,}75$',False,'$0{,}75$ — вероятность того, что орёл выпадет хотя бы один раз.'),
        ],
    },
    {
        'id':'pr2',
        'topic':'prob',
        'topicTitle':'Вероятность и статистика',
        'question':'Набор чисел равен $[2, 4, 4, 6, 9]$. Чему равны среднее и медиана?',
        'options':[
            ('Среднее $5$, медиана $4$',True,'Сумма $25 / 5 = 5$, а средний по порядку элемент упорядоченного списка — $4$.'),
            ('Среднее $4$, медиана $5$',False,'Среднее равно $(2+4+4+6+9)/5 = 5$, а медиана — $4$.'),
            ('Среднее $5$, медиана $5$',False,'Медиана равна центральному элементу отсортированного набора, то есть $4$.'),
            ('Среднее $4{,}5$, медиана $4$',False,'Сумма $2+4+4+6+9 = 25$, поэтому среднее $25/5 = 5$.'),
        ],
    },
]


def diagnostic_public():
    return [
        {
            'id':q['id'],
            'topic':q['topic'],
            'topicTitle':q['topicTitle'],
            'question':q['question'],
            'options':[opt[0] for opt in q['options']],
        }
        for q in DIAGNOSTIC_QUESTIONS
    ]


def grade_diagnostic(raw_answers):
    if not isinstance(raw_answers,dict):
        raise ValueError('Передайте ответы диагностики в виде словаря.')
    breakdown={'python':0,'linalg':0,'prob':0}
    verdict,why=[],[]
    cleaned={}
    for idx,q in enumerate(DIAGNOSTIC_QUESTIONS):
        val=raw_answers.get(q['id'],raw_answers.get(str(idx)))
        try:
            if isinstance(val,bool):raise TypeError
            pos=int(val)
            if pos<0 or pos>=len(q['options']):raise IndexError
            opt=q['options'][pos]
            cleaned[q['id']]=pos
            ok=bool(opt[1])
            verdict.append(ok)
            why.append(opt[2])
            if ok:breakdown[q['topic']]+=1
        except (TypeError,ValueError,IndexError):
            verdict.append(False)
            why.append('Вопрос пропущен. Навык не оценивали.')
    score=sum(verdict)
    total=len(DIAGNOSTIC_QUESTIONS)
    errors={q['id'] for q,correct in zip(DIAGNOSTIC_QUESTIONS,verdict) if not correct and q['id'] in cleaned}
    recommended='00.01' if 'py2' in errors else '00.03' if 'py1' in errors else '01.01'
    messages=[]
    if 'py2' in errors:messages.append('Для повторения срезов откройте 00.01.')
    if 'py1' in errors:messages.append('Перед первой функцией в 01.02 потренируйтесь выбирать ось массива в 00.03.')
    if recommended=='01.01':messages.append('Можно начать с 01.01.')
    if len(cleaned)<total:messages.append(f'Пропущено вопросов — {total-len(cleaned)}. Эти навыки не оценивали.')
    if errors.intersection(('la1','la2')):messages.append('Матричные операции можно повторить в 03.13 и X.19.')
    if errors.intersection(('pr1','pr2')):messages.append('Перед байесовскими методами загляните в X.11 и 06.01.')
    summary=' '.join(messages)
    return dict(score=score,total=total,breakdown=breakdown,recommended=recommended,
                summary=summary,answers=cleaned,verdict=verdict,why=why)


class Service:
    def __init__(self,home):
        self.tray=False
        self.journal=Journal(home)
        self.store=Store(home,self.journal)
        self.journal.started()
        self.jobs=Jobs(home,self.store)
        self.updates=UpdateBarrier()
        self.session=secrets.token_urlsafe(32)
        self.lock=threading.RLock()
        self._scene_lock=threading.Lock()
        self._scene_cache=OrderedDict()
        self._scene_inflight={}

    def _scene(self,key,raw_state):
        exp=model(key)
        canonical=exp.restore(raw_state or {})
        ck=(key,json.dumps(canonical,sort_keys=True,separators=(',',':')))
        with self._scene_lock:
            cached=self._scene_cache.get(ck)
            if cached is not None:
                self._scene_cache.move_to_end(ck)
                return copy.deepcopy(cached)
            slot=self._scene_inflight.get(ck)
            if slot is None:
                slot={'event':threading.Event(),'result':None,'error':None}
                self._scene_inflight[ck]=slot
                leader=True
            else:
                leader=False
        if not leader:
            slot['event'].wait()
            if slot['error'] is not None:raise slot['error']
            return copy.deepcopy(slot['result'])
        try:
            res=exp.evaluate(canonical)
            with self._scene_lock:
                self._scene_cache[ck]=res
                self._scene_cache.move_to_end(ck)
                if len(self._scene_cache)>64:
                    self._scene_cache.popitem(last=False)
                slot['result']=res
            return copy.deepcopy(res)
        except Exception as exc:
            slot['error']=exc
            raise
        finally:
            with self._scene_lock:
                self._scene_inflight.pop(ck,None)
            slot['event'].set()

    def api(self,op,b):
        db=self.store
        key=b.get('unit','')
        if op=='course':
            return dict(units=[dict(u,lead=LEADS.get(k,'')) for k,u in UNITS.items()],sources=SOURCES,glossary=GLOSSARY,
                        glossaryForms=GLOSSARY_FORMS,slides=SLIDE_INDEX,slideActions=list(SLIDE_ACTIONS),
                        detailTitles={k:[d['title'] for d in v] for k,v in DETAILS.items()},widgets=WIDGETS,
                        progress=db.progress(),prepCounts=db.prep_counts(),tray=self.tray,version=__version__,routes=ROUTES,cases=CASES,
                        caseQuestions=public_questions(),caseRuns=db.case_runs(),labForms=lab_reports.SCHEMAS,
                        pilot=(db.home/'progress'/'pilot.on').is_file(),journal=self.journal.state(),
                        profile=db.profile(),diagnostic=db.diagnostic(),run=self.journal.run)
        if op=='diagnostic':
            if 'answers' not in b or b.get('answers') is None:
                return dict(questions=diagnostic_public(),diagnostic=db.diagnostic())
            graded=grade_diagnostic(b.get('answers'))
            with self.lock:
                saved=db.save_diagnostic(graded['score'],graded['total'],graded['recommended'],
                                         graded['answers'],graded['breakdown'],graded['summary'],completed=True)
            self.journal.write('diagnostic',score=graded['score'],total=graded['total'],recommended=graded['recommended'])
            for i,(q,ok) in enumerate(zip(DIAGNOSTIC_QUESTIONS,graded['verdict'])):
                status='skipped' if q['id'] not in graded['answers'] else ('correct' if ok else 'wrong')
                self.journal.learning('assessment','diagnostic',{},item=f'question{i}',
                                      skill='probability' if q['topic']=='prob' else q['topic'],outcome=status)
            return dict(questions=diagnostic_public(),diagnostic=saved,verdict=graded['verdict'],why=graded['why'])
        if op=='profile':
            if 'name' in b:
                with self.lock:profile=db.profile(name=b.get('name',''),email=b.get('email',''))
            return dict(profile=db.profile())
        if op=='journal':
            action=b.get('action','add')
            if action=='add':return self.journal.client(b.get('tab'),b.get('events'),b.get('epoch'))
            if action=='state':return self.journal.state()
            if action=='configure':
                return self.journal.configure(b.get('mode'),stop_all=b.get('stopAll') is True,expected=b.get('epoch'))
            if action=='clear' and b.get('confirm')=='ЖУРНАЛ':return self.journal.clear()
            if action=='info':
                return dict(bytes=self.journal.size(),folder=str(self.journal.folder),canOpen=os.name=='nt',
                            runs=self.journal.summary()['runs'],state=self.journal.state())
            if action in ('preview','export'):
                contact={k:v for k,v in db.profile().items() if b.get(k) is True}
                return self.journal.extract(run=b.get('run'),since=b.get('since'),until=b.get('until'),
                                            include_text=action=='export',contact=contact,delivery=b.get('delivery'))
            if action=='folder' and os.name=='nt':
                os.startfile(str(self.journal.folder))
                return dict(ok=True)
            raise ValueError('Неизвестное действие журнала')
        if op=='case':
            with self.lock:
                res=compare(**b)
                params={k:b[k] for k in ('depth','threshold','cost') if k in b}
                res['runId']=db.record_case('compare',b.get('name',''),kind=b.get('kind','const'),
                                            split=b.get('split','random'),params=params,metrics=res.get('metrics',{}))
                return res
        if op=='case_check':
            with self.lock:
                res=check_questions(b.get('name',''),b.get('answers',{}))
                questions=public_questions()[res['name']]
                for i,correct in enumerate(res['verdict']):
                    supplied=str(b.get('answers',{}).get(questions[i]['id'],'')).strip()
                    self.journal.learning('assessment','cases',{},dataset=res['name'],skill='comparison',
                                          item=f'question{i}',variant=res['name'],required=False,
                                          outcome='correct' if correct else 'wrong' if supplied else 'skipped')
                db.record_case('check',res['name'],answers=b.get('answers',{}),
                               verdict={'verdict':res['verdict'],'passed':res['passed']})
                res['caseRuns']=db.case_runs()
                return res
        if op=='report':return db.report(b.get('code') is True)
        if op=='stop-active' or (op=='reset' and b.get('confirm')=='СБРОС'):
            with self.lock:
                running=next((k for k,j in self.jobs.items.items() if j['status']=='running'),None)
                if op=='stop-active':
                    if running is None:raise ValueError('Нет активного задания')
                    self.jobs.stop(running)
                    return dict(stopped=True)
                if running is not None:raise ValueError('Дождитесь окончания задания перед сбросом.')
                backup=db.reset()
                self.journal.new_period()
                return dict(backup=backup,journal=self.journal.state())
        if op=='storage':
            with db.db() as conn:
                protected={r[0] for r in conn.execute('SELECT job FROM attempts WHERE job!=""')}
                protected.update(r[0] for r in conn.execute("SELECT accepted_job FROM attempts WHERE accepted_job!=''"))
                protected.update(r[0] for r in conn.execute("SELECT accepted_job FROM prep_slots WHERE accepted_job!=''"))
                for (cp_raw,) in conn.execute('SELECT code_pass FROM attempts WHERE code_pass!="" AND code_pass!="{}"'):
                    try:
                        cp_job=json.loads(cp_raw).get('job')
                        if cp_job:protected.add(cp_job)
                    except ValueError:pass
            root=db.home/'results'
            candidates=[]
            for row in root.glob('*/*/run.json'):
                path=row.parent
                if path.name in protected or root not in path.resolve().parents:continue
                size=sum(p.stat().st_size for p in path.iterdir() if p.is_file())
                candidates.append([path,size])
            summary=[[p.parent.name,p.name,s] for p,s in candidates]
            if b.get('delete') and summary==b.get('preview'):
                # Only app-produced files from the exact reviewed list are eligible.
                for folder,_ in candidates:
                    for name in ('output.txt','run.json','solution.py','check.py'):
                        (folder/name).unlink(missing_ok=True)
                    for p in list(folder.iterdir()):
                        if p.is_file() and p.suffix.lower() in ('.png','.svg'):
                            p.unlink(missing_ok=True)
                return dict(deleted=len(candidates))
            return dict(preview=summary)
        if key not in UNITS:raise ValueError('Неизвестное занятие')
        exp=model(key)
        if op=='forecast':
            from .forecast import pair
            return pair(key,lambda state:self._scene(key,state))
        if op=='scene':
            return self._scene(key,b.get('state',{}))
        if op=='demo':
            return dict(unit=lesson(key,0),attempt={'id':0,'state':{},'seed':0,'phase':0,'note':'','answers':{},'hints':{}},pins=[],source={'text':code(key,0)})
        with self.lock:
            preparation=bool(prep.exercises(key))
            if preparation and op=='new':
                raise ValueError('Выберите новый вариант внутри конкретного упражнения.')
            a=db.attempt(key,op=='new')
            if op in ('open','new'):
                db.log(key,op)
                practice=db.prep_open(a) if preparation else None
                if practice:practice['example']=code(key,a['seed'])
                src=db.source(a)
                cp=a.get('code_pass') or {}
                code_passed=bool(key in problems.CODE and cp.get('status')=='ok' and cp.get('hash')==src['hash'])
                return dict(unit=lesson(key,a['seed']),attempt=a,pins=db.pins(key),source=src,prep=practice,
                            progress=db.progress(),codePassed=code_passed,journalVariant=self.journal.variant(key,a),**db.draft(a))
            if b.get('profileId') and b['profileId']!=db.draft(a)['owner']:
                raise ValueError('Открыт другой профиль. Обновите страницу.')
            if b.get('aid')!=a['id']:
                raise ValueError('Попытка изменилась. Откройте занятие заново.')
            if preparation:
                if op=='reflection':
                    raise ValueError('Для зачёта выполните обе обязательные мини-задачи.')
                if op=='prep':
                    action=b.get('action')
                    if action=='history':
                        return dict(records=db.prep_history(a))
                    item=b.get('item')
                    if action not in ('select','new','hint','refresh') or item not in {q.item for q in prep.exercises(key)}:
                        raise ValueError('Проверьте код упражнения.')
                    if action in ('new','hint'):
                        if db.prep_slot(a,b.get('slot'))['item']!=item:
                            raise ValueError('Вариант из другого упражнения.')
                    if action=='refresh':
                        with db.db() as conn:
                            from .prep_store import exercises
                            return dict(exercises=exercises(conn,a['id']),progress=db.progress(),counts=db.prep_counts())
                    q=prep.TASKS[item]
                    if action=='hint':
                        slot=b['slot']
                        position=prep.exercises(key).index(q)
                        db.update(a,hints={**a['hints'],str(position):1,f'prep-{slot}':1})
                        self.journal.learning('help',key,a,item=item,skill='python',
                                              required=q.required,level=1,variant=slot)
                        return dict(level=1)
                    practice=db.prep_open(a,item,b.get('slot') if action=='new' else None)
                    self.journal.learning('task_start',key,a,item=item,skill='python',
                                          required=q.required,variant=practice['slot'])
                    return dict(prep=practice,source=db.source(a))
                if op in ('source','folder','save','run'):
                    db.prep_slot(a,b.get('slot'))
            if op=='draft':return db.draft(a,b)
            if op=='activity':
                db.log(key,b['action'],min(15,max(0,float(b.get('duration',0)))))
                return dict(ok=True)
            if op=='remember':
                state=exp.restore(b['state']) if UNITS[key].get('interactive',True) else {}
                fields=dict(state=state)
                if 'owner' in b:
                    if b['owner']!=db.draft(a)['owner']:raise ValueError('Профиль изменился.')
                    db.update(a,**fields)
                    return dict(ok=True)
                fields['note']=b.get('note','')[:6000]
                ans_updates={}
                if key in labs.LABS and isinstance(b.get('summary'),dict):
                    ans_updates['summary']=b['summary']
                if isinstance(b.get('choices'),dict) and choices.BANK.get(key):
                    for ck,cv in b['choices'].items():
                        ck_clean=str(ck).lstrip('c')
                        if ck_clean.isdigit():ans_updates['c'+ck_clean]=cv
                if ans_updates:
                    fields['answers']={**a['answers'],**ans_updates}
                db.update(a,**fields)
                return dict(ok=True)
            if op=='pin':
                db.pin(key,b['label'],exp.evaluate(b['state']))
                return dict(pins=db.pins(key))
            if op=='source':return db.source(a)
            if op=='folder' and os.name=='nt':
                folder=db.workfile(a).parent
                if b.get('job'):
                    j=self.jobs.items[b['job']]
                    if j['attempt']!=a['id']:raise ValueError('Другая попытка')
                    folder=j['folder']
                os.startfile(str(folder))
                return dict(ok=True)
            if op=='save':return db.save(a,b['text'],b['hash'])
            if op=='run':
                check=labs.harness(key,a['seed']) if key in labs.LABS and b.get('checking') else ''
                if preparation:
                    slot=a['prep']
                    src=db.source(a)
                    if b.get('hash')!=src['hash']:
                        raise ValueError('Программа изменилась в другом окне. Сверьте текст перед запуском.')
                    if b.get('example'):
                        return self.jobs.start(key,a['id'],code(key,a['seed']),attempt=a)
                    if b.get('checking'):
                        check=prep.harness(slot['item'],a['seed'],slot['variant'])
                    return self.jobs.start(key,a['id'],src['text'],check,attempt=a)
                if key in problems.CODE:check=problems.harness(key,a['seed'])
                return self.jobs.start(key,a['id'],db.source(a)['text'],check,attempt=a)
            if op in ('job','stop'):
                jid=b['job']
                if jid not in self.jobs.items:return db.result(jid,a['id'])
                if self.jobs.items[jid]['attempt']!=a['id']:raise ValueError('Другая попытка')
                return self.jobs.stop(jid) if op=='stop' else self.jobs.public(jid)
            if op=='reflection' and UNITS[key]['route']=='extra':
                note=str(b.get('note','')).strip()
                if len(note)<20:raise ValueError('Запишите наблюдение и его причину. Нужно хотя бы 20 знаков.')
                extra_choices=choices.BANK.get(key)
                fields=dict(phase=3,note=note[:6000])
                concept,why=[],[]
                if extra_choices:
                    saved_picks={k[1:]:v for k,v in (a.get('answers') or {}).items() if k.startswith('c') and k[1:].isdigit()}
                    for ak,av in (a.get('answers') or {}).items():
                        if str(ak).isdigit() and str(ak) not in saved_picks:saved_picks[str(ak)]=av
                    raw_picked=b.get('choices') if isinstance(b.get('choices'),dict) else (b.get('answers') if isinstance(b.get('answers'),dict) else {})
                    picked={**saved_picks,**{str(k).lstrip('c'):v for k,v in raw_picked.items()}}
                    concept,why=choices.check(key,a['seed'],picked)
                    if not all(concept):
                        raise ValueError('Ответьте верно на все вопросы для самопроверки перед завершением занятия.')
                    fields['answers']={**a['answers'],**{'c'+str(k):v for k,v in picked.items()}}
                db.update(a,**fields)
                if a['phase']<3:
                    db.log(key,'pass')
                    self.journal.learning('completion',key,a,outcome='correct')
                res=dict(progress=db.progress(),phase=3)
                if extra_choices:
                    res['choices']=concept
                    res['why']=why
                return res
            if op=='reflection' and key in labs.LABS:
                passed=a.get('code_pass') or {}
                if (a['phase']<2 or passed.get('status')!='ok' or
                        passed.get('hash')!=db.source(a)['hash'] or b.get('dirty')):
                    raise ValueError('Сначала проверьте функцию solve кнопкой «Проверить функцию».')
                note=str(b.get('note','')).strip()
                if len(note)<50:
                    raise ValueError('Запишите наблюдения и выводы по результатам работы (не менее 50 знаков).')
                summary=b.get('summary')
                if isinstance(summary,str):
                    try:summary=json.loads(summary)
                    except ValueError:summary=None
                clean_summary=lab_reports.validate(key,summary)
                db.update(a,phase=3,job=passed['job'],accepted_job=passed['job'],note=note[:6000],answers={**a['answers'],'summary':clean_summary})
                if a['phase']<3:
                    db.log(key,'pass')
                    self.journal.learning('completion',key,a,outcome='correct',job=passed['job'])
                return dict(progress=db.progress(),phase=3,summary=clean_summary)
            if op=='transfer':
                result=transfer.check(key,a['seed'],b.get('values',[]),self._scene(key,b.get('state',{})))
                self.journal.learning('transfer',key,a,item='transfer',skill='transfer',
                                      outcome='correct' if result['correct'] else 'wrong')
                return result
            if op=='hint':
                i=int(b['stage'])
                levels=a['hints']
                k=str(i)
                hints=problems.problem(key,a['seed'],i)[2]
                ex=problems.problem(key,a['seed'],i,example=True)[0]
                hints=[hints[1],hints[0],hints[2]]+[ex['story']+' '+ex['question']+'\n'+ex['code']+' → '+ex['answer']]
                levels[k]=min(levels.get(k,0)+1,len(hints))
                db.update(a,hints=levels)
                db.log(key,'hint')
                self.journal.learning('help',key,a,item=f'number{i}',skill='calculation',level=levels[k])
                return dict(hint=hints[levels[k]-1],level=levels[k])
            if op=='review' and key not in problems.BANK and choices.BANK.get(key):
                raw_picked=b.get('choices') if isinstance(b.get('choices'),dict) else (b.get('answers') if isinstance(b.get('answers'),dict) else {})
                picked={str(k).lstrip('c'):v for k,v in raw_picked.items()}
                concept,why=choices.check(key,a['seed'],picked)
                self.journal.assess(key,a,b,[],[],concept,picked)
                return dict(verdict=[],reasoning=[],diagnostics=[],choices=concept,why=why)
            if op in ('review','check') and key in problems.BANK:
                verdict=[]
                reasoning=[]
                phase=0
                answers=b['answers']
                src_info=db.source(a)
                for i in range(3):
                    q,expected,hints,_=problems.problem(key,a['seed'],i)
                    reasoning.append(hints[0])
                    ok=problems.matches(answers.get(str(i),''),expected)
                    if i==2 and q['codeRequired']:
                        run=self.jobs.items.get(b.get('job'),{})
                        if run:
                            ok=(run.get('status')=='ok' and run.get('attempt')==a['id'] and
                                run['source']==src_info['text'] and
                                problems.matches((run['output'].strip().splitlines() or [''])[-1],expected))
                        else:
                            cp=a.get('code_pass') or {}
                            ok=(cp.get('status')=='ok' and cp.get('hash')==src_info['hash'] and
                                (not b.get('job') or cp.get('job')==b.get('job')) and
                                problems.matches(cp.get('output',''),expected))
                    if q['codeRequired'] and b.get('dirty'):ok=False
                    verdict.append(bool(ok))
                    if ok and i==phase:phase+=1
                diagnose_fn=getattr(problems,'diagnose',None)
                feedback_items = [problems.feedback(key, a['seed'], i, answers.get(str(i),''), ok)
                                  for i,ok in enumerate(verdict)]
                categories,diagnostics=map(list,zip(*feedback_items))
                picked=b.get('choices',{})
                concept,why=choices.check(key,a['seed'],picked)
                feedback=dict(verdict=verdict,reasoning=reasoning,diagnostics=diagnostics,categories=categories,choices=concept,why=why)
                self.journal.assess(key,a,b,verdict,categories,concept,picked)
                if op=='review':return feedback
                if not all(concept):phase=min(phase,2)
                answers={**answers,**{'c'+k:v for k,v in picked.items()}}
                db.log(key,'pass' if phase==3 else 'check')
                self.journal.write('check',unit=key,phase=phase)
                fields=dict(answers=answers,phase=max(a['phase'],phase))
                if phase==3 and key in problems.CODE:
                    fields['accepted_job']=fields['job']=b.get('job') or (a.get('code_pass') or {}).get('job','')
                if a['phase']<3 or phase==3:db.update(a,**fields)
                if a['phase']<3 and phase==3:
                    self.journal.learning('completion',key,a,outcome='correct',phase=phase)
                return dict(**feedback,progress=db.progress(),phase=fields['phase'])
        raise ValueError('Неизвестное действие')


def create_server(home,port=0):
    service=Service(home)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass

        def send(self,data,status=200,ctype='application/json; charset=utf-8'):
            if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type',ctype)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store' if 'json' in ctype or 'html' in ctype else 'private, max-age=3600')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers()
            try:self.wfile.write(data)
            except (ConnectionAbortedError,BrokenPipeError,ConnectionResetError):pass

        def local(self):
            return self.headers.get('Host') in [f'{h}:{self.server.server_port}' for h in ('127.0.0.1','localhost')]

        def do_GET(self):
            if not self.local():return self.send({},403)
            path=urlsplit(self.path).path
            if path=='/':
                data=(UI/'index.html').read_text(encoding='utf8').replace('__SESSION__',service.session)
                return self.send(data.encode(),ctype='text/html; charset=utf-8')
            if path=='/notices':
                return self.send((BASE/'THIRD_PARTY_NOTICES.md').read_bytes(),ctype='text/plain; charset=utf-8')
            if path.startswith('/job-files/'):
                parts=path[len('/job-files/'):].split('/')
                if len(parts)!=3 or not all(parts):return self.send({},404)
                unit_id,jid,fname=[unquote(p) for p in parts]
                if (any(c in x for x in (unit_id,jid,fname) for c in '/\\') or
                    any(x in ('.','..') for x in (unit_id,jid,fname))):
                    return self.send({},403)
                if unit_id not in UNITS:return self.send({},404)
                ext=Path(fname).suffix.lower()
                if ext not in ('.png','.svg'):return self.send({},403)
                results_root=(service.store.home/'results').resolve()
                expected_dir=(results_root/unit_id/jid).resolve()
                if expected_dir.parent.parent!=results_root:return self.send({},403)
                target=(expected_dir/fname).resolve()
                if target.parent!=expected_dir or results_root not in target.parents:return self.send({},403)
                if not target.is_file():return self.send({},404)
                mime={'.png':'image/png','.svg':'image/svg+xml'}[ext]
                return self.send(target.read_bytes(),ctype=mime)
            target=(UI/path.lstrip('/')).resolve()
            if UI not in target.parents or not target.is_file():return self.send({},404)
            mime={'.js':'text/javascript','.css':'text/css','.woff2':'font/woff2'}.get(target.suffix,mimetypes.guess_type(str(target))[0] or 'text/plain')
            return self.send(target.read_bytes(),ctype=mime)

        def do_POST(self):
            if (not self.local() or not self.path.startswith('/api/') or
                self.headers.get('X-MLCourse')!=service.session or
                self.headers.get('Origin',f'http://{self.headers.get("Host")}')!=f'http://{self.headers.get("Host")}'):
                return self.send({},403)
            op,unit,start=self.path[5:],None,time.perf_counter()
            journal=service.journal
            def note(ok,msg=None):
                # Polling of a running job and the journal's own batches would only add noise.
                if op=='journal' or (op=='job' and ok and msg=='running'):return
                journal.write('api',op=op,unit=unit,ms=round(1000*(time.perf_counter()-start),1),ok=ok,
                              code=msg if not ok else None,job=job)
            job=None
            trace=None
            try:
                size=int(self.headers.get('Content-Length','0'))
                if size<0 or size>1_000_000:raise ValueError('Слишком большой запрос')
                if op=='shutdown':
                    self.server.stop_reason='shutdown'
                    threading.Thread(target=self.server.shutdown,daemon=True).start()
                    return self.send({})
                body=json.loads(self.rfile.read(size))
                unit=body.get('unit') if isinstance(body,dict) else None
                if isinstance(body,dict):
                    trace=body.pop('_trace',None)
                    job=body.get('job') if op in ('job','stop') else None
                if op=='update-page':
                    return self.send(service.updates.visit(body))
                if op=='update':
                    if not service.tray or self.headers.get('X-Update')!=service.updates.token:
                        return self.send({},403)
                    state=service.updates.prepare(body['action'],body['request'],service.jobs)
                    if state=='ready' and body['action']=='commit':
                        self.server.stop_reason='update'
                        threading.Thread(target=self.server.shutdown,daemon=True).start()
                    return self.send(dict(state=state))
                with journal.context(trace),service.updates.operation(op):
                    result=service.api(op,body)
                    if op=='run' and isinstance(result,dict):job=result.get('id')
                    note(True,result.get('status') if op=='job' and isinstance(result,dict) else None)
                self.send(result)
            except (ValueError,TypeError,KeyError,IndexError,OSError) as exc:
                with journal.context(trace):
                    note(False,type(exc).__name__)
                self.send({'error':str(exc)},400)
            except Exception as exc:
                import traceback
                traceback.print_exc()
                with journal.context(trace):
                    journal.crash('api '+op,exc)
                    note(False,type(exc).__name__)
                self.send({'error':'Не удалось выполнить операцию. Проверьте параметры эксперимента.'},500)

    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.service=service
    return server


def serve(home,port,launch,fragment,launcher_ready=False):
    http=create_server(home,port)
    journal=http.service.journal
    journal.install_hooks()
    url=f'http://127.0.0.1:{http.server_port}/#{fragment}'
    if launcher_ready:
        http.service.tray=True
        print('MLCOURSE_READY\t'+json.dumps(dict(url=url.split('#',1)[0],token=http.service.session,update=http.service.updates.token)),flush=True)
    else:
        print(url,flush=True)
    if launch:webbrowser.open(url)
    try:http.serve_forever()
    except KeyboardInterrupt:http.stop_reason='keyboard'
    except BaseException as exc:
        journal.crash('serve',exc)
        raise
    finally:
        journal.write('stop',why=getattr(http,'stop_reason','exit'))
        http.service.jobs.close()
        http.server_close()
