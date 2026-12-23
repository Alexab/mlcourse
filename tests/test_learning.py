from pathlib import Path
import sys
import io
import contextlib
import time
import json
import sqlite3

import pytest

from mlcourse import labs,problems,choices
from mlcourse.courseware import UNITS, lesson, code, validate, GLOSSARY, ROUTES
from mlcourse.server import Service


def test_catalog(tmp_path,monkeypatch):
    assert not validate() and len(GLOSSARY)>=180
    assert {k for k,u in UNITS.items() if u['route']=='core'}==set(problems.BANK)
    assert sum(u['route']=='core' for u in UNITS.values())==99
    assert all(u['minutes']>0 for u in UNITS.values())
    assert all(k in UNITS for v in ROUTES.values() for k in v.split())
    def visit(k,path):
        assert k not in path
        for d in UNITS[k]['requires']:visit(d,path+[k])
    monkeypatch.chdir(tmp_path)
    for k in UNITS:
        visit(k,[])
        if k in labs.LABS:continue
        material=lesson(k,42)
        for field in ('body','predict','pitfall'):assert material[field],k
        assert bool(material['experiment'])==UNITS[k].get('interactive',True),k
        assert '$$' in material['body']
        with contextlib.redirect_stdout(io.StringIO()):
            exec(code(k,42),{'__name__':'__main__'})


@pytest.mark.parametrize('k',problems.BANK)
def test_variants(k):
    for i in range(3):
        strings=set()
        for seed in range(60):
            q,val,hints,_=problems.problem(k,seed,i)
            assert problems.matches(val,val)
            assert problems.matches(f'{val:.4f}'.replace('.',','),val)
            assert not any(problems.matches(x,val) for x in ['',None,'inf','nan',val+2])
            assert len(hints)==3
            ex=problems.problem(k,seed,i,example=True)[0]
            assert ex['variables']!=q['variables']
            story,items=problems.BANK[k]
            assert all('{'+v+'}' in story+items[i][0] for v in q['variables'])
            strings.add(q['story']+q['question'])
            assert 'answer' not in q and 'code' not in q
        assert len(strings)>3


def complete(s,a,k,job=None):
    answers={str(i):str(problems.problem(k,a['seed'],i)[1]) for i in range(3)}
    return s.api('check',dict(unit=k,aid=a['id'],answers=answers,choices=choices.correct(k,a['seed']),job=job))


def run(s,b,src,stop=False):
    old=s.api('source',b)
    s.api('save',dict(b,text=src,hash=old['hash']))
    j=s.api('run',dict(b,checking=True))
    args=dict(b,job=j['id'])
    if stop:s.api('stop',args)
    deadline=time.monotonic()+70
    while j['status']=='running':
        assert time.monotonic()<deadline
        time.sleep(.04)
        j=s.api('job',args)
    return j


def test_main_route(tmp_path):
    s=Service(tmp_path/'Курс с пробелами')
    for k in problems.BANK:
        a=s.api('open',{'unit':k})['attempt']
        b=dict(unit=k,aid=a['id'])
        jid=None
        if k in problems.CODE:
            guess=problems.problem(k,a['seed'],2)[1]
            fixed=run(s,b,code(k,a['seed']).replace('result = None',f'result = {guess}'))
            assert fixed['status']=='error'
            expr=problems.BANK[k][1][2][1]
            j=run(s,b,code(k,a['seed']).replace('result = None','result = '+expr))
            assert j['status']=='ok',j
            jid=j['id']
        r=complete(s,a,k,jid)
        assert r['verdict']==[True]*3,(k,r)
    assert Service(s.store.home).store.progress()==dict.fromkeys(problems.BANK,3)


def test_persistence(tmp_path):
    s=Service(tmp_path)
    k='02.03'
    s.api('demo',{'unit':k})
    assert s.api('report',{})['attempts']==[]
    d=s.api('open',{'unit':k});a=d['attempt']
    b=dict(unit=k,aid=a['id'])
    state={'t':2,'params':{'k':2},'seed':42}
    s.api('remember',dict(b,note='Вывод',state=state))
    s.api('pin',dict(b,label='Первый',state=state))
    for i in [1,2,3,4,4]:
        assert s.api('hint',dict(b,stage=0))['level']==i
    assert 'events' not in s.api('report',{})
    s=Service(tmp_path)
    d=s.api('open',{'unit':k})
    assert d['attempt']['note']=='Вывод' and d['pins'][0]['state']['t']==2
    path=Path(d['source']['path']);path.write_text('# внешний редактор',encoding='utf8')
    with pytest.raises(ValueError):s.api('save',dict(b,hash=d['source']['hash'],text=''))
    complete(s,a,k)
    s.api('new',b)
    with pytest.raises(ValueError):s.api('remember',dict(b,note='',state=state))
    assert s.store.progress()[k]==3
    backup=s.api('reset',{'confirm':'СБРОС'})['backup']
    assert s.store.progress()=={} and not s.store.pins(k)
    with contextlib.closing(sqlite3.connect(backup)) as con:
        assert con.execute('select count(*) from snapshots').fetchone()[0]==1
    assert path.read_text(encoding='utf8')=='# внешний редактор'


def test_stop(tmp_path):
    s=Service(tmp_path)
    k='01.08'
    a=s.api('open',{'unit':k})['attempt']
    b=dict(unit=k,aid=a['id'])
    assert run(s,b,'import time\ntime.sleep(10)',stop=True)['status']=='cancelled'
    assert run(s,b,'raise ValueError("Ожидаемая ошибка")')['status']=='error'
    assert run(s,b,'print(33)')['status']=='ok'
    preview=s.api('storage',{})['preview']
    assert len(preview)==3
    assert 'deleted' not in s.api('storage',dict(delete=True,preview=preview[:1]))
    assert s.api('storage',dict(delete=True,preview=preview))['deleted']==3
    assert Path(s.api('source',b)['path']).is_file()


# Developer-only reference snippets, outside the installed course.
BODIES=[
    'texts=[line for p in paths for line in p.read_text(encoding="utf8").splitlines()]; n=list(map(len,texts)); return (min(n),max(n),sum(n)/len(n),"".join(texts).count("a")) if n else (0,0,0.0,0)',
    'return [np.bincount(y[np.argsort(np.linalg.norm(X-q,axis=1),kind="stable")[:k]]).argmax() for q in Q]',
    'return w+eta*np.mean(X*(y/(1+np.exp(y*(X@w))))[:,None],axis=0)',
    'return np.exp(-gamma*((X[:,None]-Z)**2).sum(axis=2))',
    '''g=lambda a:2*np.mean(a)*np.mean(1-a)
    v=[g(y)-(i*g(y[:i])+(len(y)-i)*g(y[i:]))/len(y) for i in range(1,len(x))]
    i=np.argmax(np.round(v,12));return (x[i]+x[i+1])/2,v[i]''',
    '''v=[]
    for j in np.unique(y):
        a=X[y==j];d=a.var(0)+1e-9
        v.append(np.log(len(a))-.5*np.sum(np.log(d)+(Q-a.mean(0))**2/d,axis=1))
    return np.argmax(v,axis=0)''',
    'z=np.argmin(((X[:,None]-centers)**2).sum(2),axis=1);return [X[z==i].mean(0) if i in z else c for i,c in enumerate(centers)]',
    'return np.linalg.pinv(X)@y',
    'return [p.argmax() if np.diff(np.sort(p)[-2:])[0]>tau else -1 for p in P]',
    'e=w[y!=pred].sum();v=w*np.exp(-.5*np.log((1-e)/e)*y*pred);return v/v.sum()',
    'h=expit(W@x);p=expit(v@h);return np.outer((p-y)*p*(1-p)*v*h*(1-h),x)',
    'return np.einsum("ijkl,kl->ij",np.lib.stride_tricks.sliding_window_view(image,kernel.shape),kernel)',
]


@pytest.mark.parametrize('k',labs.LABS)
def test_lab(tmp_path,k):
    s=Service(tmp_path/'Работа 1')
    a=s.api('open',{'unit':k})['attempt']
    b=dict(unit=k,aid=a['id'])
    starter=code(k,a['seed'])
    assert run(s,b,starter)['status']=='error'
    assert s.store.progress()[k]==0
    result=run(s,b,starter.replace('return None',BODIES[int(k[2:])-1]))
    assert result.get('passed'),result
    assert result.get('phase')==2
    assert s.store.progress()[k]==2
    from tools.lab_examples import valid_summary
    summary=valid_summary(k)
    note=f'Лабораторная работа {k}: проведено сравнение реализации solve с эталонным алгоритмом и граничными случаями.'
    if k=='P.01':
        with pytest.raises(ValueError):s.api('reflection',dict(b,note='Коротко',summary=summary))
        with pytest.raises(ValueError):s.api('reflection',dict(b,note=note,summary={'dataset':'Только одно'}))
    done=s.api('reflection',dict(b,note=note,summary=summary))
    assert done['phase']==3 and done['progress'][k]==3
    assert s.store.progress()[k]==3
    assert s.api('open',{'unit':k})['attempt']['answers']['summary']==summary

def test_attempt_version_and_report(tmp_path,monkeypatch):
    s=Service(tmp_path)
    with s.store.db() as conn:
        assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name='events'").fetchone()
    s.journal.configure('full')
    k='01.08'
    a=s.api('open',dict(unit=k))['attempt']
    complete(s,a,k)
    former=s.store.workfile(a)
    assert 'events' not in s.store.report()
    rows=map(json.loads,s.journal.export().splitlines())
    assert [r['action'] for r in rows if r['kind']=='activity']==['open','pass']
    assert s.store.progress()[k]==3
    monkeypatch.setitem(problems.BANK,k,(problems.BANK[k][0]+' Уточнение.',problems.BANK[k][1]))
    assert s.store.progress()[k]==-1
    other=s.api('open',dict(unit=k))['attempt']
    assert other['id']!=a['id'] and former.is_file()
    assert s.store.progress()[k]==-1
    complete(s,other,k)
    assert s.store.progress()[k]==3


def test_new_attempt(tmp_path):
    s=Service(tmp_path)
    for k in problems.BANK:
        a=s.api('open',dict(unit=k))['unit']['tasks']
        b=s.api('new',dict(unit=k))['unit']['tasks']
        assert all((u['story'],u['question'])!=(v['story'],v['question']) for u,v in zip(a,b))


def test_transfer():
    from mlcourse.transfer import KEYS,check,task
    from mlcourse.courseware import model
    settings={
        '01.01':(2,dict(sample=1)),
        '01.04':(4,dict(view=0,noise=4,slope=.75,b=.5)),
        '01.08':(2,dict(front=1.5,left=0.,limit=1.3)),
        '02.02':(0,dict(mode=2)),
        '02.04':(0,dict(kind=1,u=3,v=3,h=.1)),
        '02.06':(15,dict(mode=1,sample=1,h=.4)),
        '03.03':(10,dict(mode=3,shape=1,noise=0,eta=.12)),
        '03.07':(20,dict(xor=1,mode=0),{'0':[-1.,-1.,1]}),
        '03.10':(4,{}),
        '04.01':(0,dict(line=1,angle=0,bias=0)),
        '04.03':(1,dict(line=0,outlier=-3.,C=1.)),
        '04.08':(0,dict(C=5.,epsilon=.6)),
        '05.01':(0,dict(kind=1,u=.5,v=0.)),
        '05.02':(0,dict(mode=1,p1=80,n1=4,p2=40,n2=1)),
        '05.06':(12,{}),
        '06.02':(8,dict(cost=8)),
        '06.09':(0,dict(rho=.95,out=6,trim=1,lam=.2)),
        '07.04':(0,dict(shape=2,m=4,eps=.85)),
        '07.12':(7,{}),
        '08.03':(8,dict(noise=1)),
        '08.06':(8,dict(kind=2,noise=1)),
        '11.01':(0,dict(cross=-2)),
        '11.02':(6,dict(kind=0,width=2,depth=1,f_x1sq=1,f_x2sq=1)),
        '11.04':(10,dict(kind=0,scale=2.5,bn=1)),
    }
    # Change one independent observation in each successful scene. These
    # thresholds are part of the exercise, independent of the checker table.
    rejected = {
        '01.01': ('Доля ошибок на графике',.12), '01.04': ('MAE',1.2),
        '01.08': ('t',1), '02.02': ('Фактическое k',2),
        '02.04': ('@adapt',1), '02.06': ('Эталонов',13), '03.03': ('Q',.08),
        '03.07': ('Нарушений',1), '03.10': ('FPR',.21), '04.01': ('@line',0),
        '04.03': ('M',0), '04.08': ('Сумма штрафов',1.5),
        '05.01': ('p',3), '05.02': ('@delta',.1), '05.06': ('Порог',999),
        '06.02': ('MAP','B'), '06.09': ('Валидация',.87),
        '07.04': ('Групп',1), '07.12': ('E_m',.15),
        '08.03': ('Изменена метка','нет'), '08.06': ('Пней',5),
        '11.01': ('Ошибок',1), '11.02': ('Ошибка на контроле',.05),
        '11.04': ('σ градиента',.009),
    }
    live_keys=[k for k in KEYS if task(k,0)[0].get('live')]
    assert len(live_keys)>=18 and set(live_keys)==set(settings)
    for k in KEYS:
        for i in range(20):
            q,val,_=task(k,i)
            if q.get('live'):
                cfg=settings[k]
                step,params=cfg[:2]
                edits=cfg[2] if len(cfg)>2 else {}
                z=model(k).evaluate(dict(seed=i,params=params,t=step,edits=edits))
                assert check(k,i,[],z)['correct'],(k,i)
                field,wrong=rejected[k]
                if field=='t':
                    z['state']['t']=wrong
                elif field.startswith('@'):
                    z['state']['params'][field[1:]]=wrong
                else:
                    z['metrics'][field]=wrong
                assert not check(k,i,[],z)['correct'],(k,i,field)
            else:
                assert check(k,i,val,None)['correct'] and not check(k,i,[],None)['correct']
                for j in range(len(val)):
                    wrong=list(val)
                    wrong[j]+=1
                    assert not check(k,i,wrong,None)['correct'],(k,i,j)


def test_applied():
    from mlcourse.cases import compare
    assert compare('ai4i')['metrics']['Расхождений меток']==27
    assert compare('iot','forest')['metrics']['Контроль']==.56
    assert compare('meter','qda')['lowRank']
    assert compare('robot2','tree','group',3)['metrics']['Уникальных строк X']==5177
    assert compare('robot2','tree','time',3)['metrics']['Контроль']<1


def test_choice_bank():
    from mlcourse.choices import BANK, public, check, correct
    for key, items in BANK.items():
        assert key in UNITS and UNITS[key]['route'] in ('core', 'extra'), key
        assert len({q for q, _ in items}) == len(items), key
        for question, options in items:
            assert question.strip() and len(options) >= 3, key
            assert sum(o[1] for o in options) == 1, (key, question)
            assert len({o[0] for o in options}) == len(options), (key, question)
            assert all(o[2].strip() for o in options), (key, question)
        # The public view hides the answer; the checker accepts the shuffled correct position.
        view = public(key, 7)
        assert all('correct' not in str(q) for q in view)
        verdict, why = check(key, 7, correct(key, 7))
        assert all(verdict) and all(why)
        wrong = {k: (v+1) % len(view[int(k)]['options']) for k, v in correct(key, 7).items()}
        assert not any(check(key, 7, wrong)[0])
        assert not check(key, 7, {'0': -1})[0][0]
        assert not check(key, 7, {'0': True})[0][0]
    extra = {k for k, u in UNITS.items() if u['route'] == 'extra'}
    assert {k for k in UNITS if k.startswith(('00.', 'X.'))} <= extra
    assert {k for k in extra if len(BANK.get(k, [])) < 2} == set()


def test_lesson_needs_conceptual_answers(tmp_path):
    from mlcourse.server import Service
    s=Service(tmp_path)
    k='01.08'
    a=s.api('open',dict(unit=k))['attempt']
    answers={str(i):str(problems.problem(k,a['seed'],i)[1]) for i in range(3)}
    r=s.api('check',dict(unit=k,aid=a['id'],answers=answers,choices={},job=None))
    assert r['phase']==2 and not any(r['choices'])
    assert complete(s,a,k)['phase']==3


SUMMARY_LESSONS={'01.09','02.10','03.15','04.10','05.09','06.11','07.13','08.10','11.12'}


def test_every_core_lesson_has_two_conceptual_questions():
    from mlcourse.choices import BANK
    core={k for k,u in UNITS.items() if u['route']=='core'}
    assert {k for k in core if len(BANK.get(k,[]))<2}==set()
    assert {k for k in SUMMARY_LESSONS if len(BANK.get(k,[]))<4}==set()


def test_practice_feedback_before_final_check(tmp_path):
    service=Service(tmp_path)
    unit='01.01'
    attempt=service.api('open',dict(unit=unit))['attempt']
    seed=attempt['seed']
    answers={str(i):str(problems.problem(unit,seed,i)[1]) for i in range(3)}
    request=dict(unit=unit,aid=attempt['id'],answers=answers,choices=choices.correct(unit,seed))
    feedback=service.api('review',request)
    assert all(feedback['verdict']) and all(feedback['choices']) and all(feedback['reasoning'])
    current=service.api('open',dict(unit=unit))['attempt']
    assert current['phase']==0 and not current['answers']
    assert service.api('check',request)['phase']==3


def test_p0_frontend_hotfixes_and_live_transfer(tmp_path):
    import re
    from mlcourse.courseware import model
    app_js=(Path(__file__).resolve().parents[1]/'mlcourse'/'ui'/'app.js').read_text(encoding='utf8')
    locked_match=re.search(r"const locked=\{([^}]+)\}",app_js)
    assert locked_match
    locked_text=locked_match.group(1)
    assert "'11.04'" not in locked_text and "'bn'" not in locked_text
    assert "'11.06'" not in locked_text
    assert 'bn' in model('11.04').controls and 'drop' not in model('11.04').controls
    assert {'drop','train'}<=set(model('11.06').controls)
    for dead in ("'08.05'", "'02.05'", "'07.01'"):
        assert dead not in locked_text
    assert 'new AbortController()' in app_js and "e.name==='AbortError'" in app_js
    debounce_match=re.search(r'function rerender\(delay=(\d+)\)',app_js)
    assert debounce_match and 80<=int(debounce_match.group(1))<=100
    assert "if(!base.poe)" in app_js and "call('forecast'" in app_js and 'id="liveBonus"' in app_js and 'Выполнено ✓' in app_js
    s=Service(tmp_path)
    a=s.api('open',dict(unit='02.02'))['attempt']
    res=s.api('transfer',dict(unit='02.02',aid=a['id'],values=[],state=dict(seed=a['seed'],t=0,params=dict(mode=2))))
    assert res['correct'] is True


def test_phase2_interactive_contracts():
    import ast
    import re
    from mlcourse.courseware import WIDGETS, READING, model
    from mlcourse.experiments import POE

    ui_dir=Path(__file__).resolve().parents[1]/'mlcourse'/'ui'
    for js_file in sorted(ui_dir.glob('*.js')):
        txt=js_file.read_text(encoding='utf8')
        assert not re.findall(r'(?<![.\w])(confirm|prompt)\s*\(',txt),js_file.name

    app_js=(ui_dir/'app.js').read_text(encoding='utf8')
    locked_match=re.search(r"const locked=\{([^}]+)\}",app_js)
    assert locked_match
    locked_map=ast.literal_eval('{'+locked_match.group(1)+'}')
    assert 'const primary=unlocked.slice(0,3),secondary=[...unlocked.slice(3),...lockedEntries]' in app_js
    assert "$('#moreKnobsList')" in app_js
    for k in UNITS:
        lk=locked_map.get(k,[])
        unlocked=[c for c in model(k).controls if c not in lk]
        assert len(unlocked[:3])<=3,k

    interactive_core={k for k,u in UNITS.items() if u['route']=='core' and u.get('interactive',True)}
    assert len(interactive_core)==98
    assert interactive_core<=set(POE)
    assert model('05.04').evaluate(model('05.04').create()).get('stepLimit',0)>0
    import math
    for k in sorted(interactive_core):
        entry=POE[k]
        assert entry['question'].strip() and entry['metric'].strip() and entry['why'].strip(),k
        assert len(entry['explain'])==3 and all(isinstance(x,str) and x.strip() for x in entry['explain']),k
        assert entry['correctExplain'] in (0,1,2),k
        m=model(k)
        base_state=m.create()
        for pk,pv in (entry.get('baseParams') or {}).items():
            assert pk in base_state['params'],(k,pk)
            base_state['params'][pk]=pv
            if m.sweep==pk:
                lo,_,step=m.controls[pk][2:]
                pos=round((pv-lo)/step)
                base_state['t']=m.steps-pos if m.descending else pos
        if entry.get('baseT') is not None:
            base_state['t']=entry['baseT']
            if m.sweep:
                lo,_,step=m.controls[m.sweep][2:]
                pos=m.steps-base_state['t'] if m.descending else base_state['t']
                base_state['params'][m.sweep]=round(lo+pos*step,9)
        before_sc=m.evaluate(base_state)
        max_step=before_sc.get('stepLimit',m.steps)
        fut_state=dict(seed=base_state['seed'],t=before_sc['state']['t'],params=dict(before_sc['state']['params']))
        tp=entry.get('targetParam')
        if tp:
            assert tp in m.controls and tp not in locked_map.get(k,[]),(k,tp)
            if entry.get('targetValue') is not None:
                fut_state['params'][tp]=entry['targetValue']
            if m.sweep==tp:
                lo,_,step=m.controls[tp][2:]
                pos=round((fut_state['params'][tp]-lo)/step)
                fut_state['t']=m.steps-pos if m.descending else pos
        if entry.get('targetT') is not None:
            fut_state['t']=min(max_step,max(0,entry['targetT']))
        elif not tp:
            assert max_step>0,k
            fut_state['t']=fut_state['t']+1 if fut_state['t']<max_step else 0
        if m.sweep and m.sweep!=tp:
            lo,_,step=m.controls[m.sweep][2:]
            pos=m.steps-fut_state['t'] if m.descending else fut_state['t']
            fut_state['params'][m.sweep]=round(lo+pos*step,9)
        fut_sc=m.evaluate(fut_state)
        met=entry['metric']
        v0,v1=before_sc['metrics'].get(met),fut_sc['metrics'].get(met)
        assert isinstance(v0,(int,float)) and math.isfinite(v0),(k,met,v0)
        assert isinstance(v1,(int,float)) and math.isfinite(v1),(k,met,v1)

    core_units=[k for k,u in UNITS.items() if u['route']=='core']
    dm_keys=('focusParam','cursorParam','dotParam','lineHandles','radiusParam','pointDragParams','clickStart','pixelEditor','outputBox')
    dm_count=0
    for k in core_units:
        m=model(k)
        sc=m.evaluate(m.create())
        cmp=sc.get('comparison') or {}
        if m.editable or any(d in sc or d in cmp for d in dm_keys) or sc.get('network',{}).get('playground'):
            dm_count+=1
    assert dm_count>=45,dm_count

    widget_units=set(WIDGETS.get('derivations',{}))|{k for k,r in READING.items() if r.get('figures')}
    assert len(widget_units)>=60 and len(WIDGETS.get('derivations',{}))>=60


def test_sqlite_v1_to_v2_migration_and_case_reset(tmp_path):
    from mlcourse.courseware import revision
    from mlcourse.storage import Store
    prog=tmp_path/'progress'
    prog.mkdir(parents=True)
    db_file=prog/'learn-v6.sqlite'
    with contextlib.closing(sqlite3.connect(db_file)) as con:
        con.executescript("""
        CREATE TABLE attempts (
            id INTEGER PRIMARY KEY, unit TEXT, revision TEXT, seed INTEGER,
            created INTEGER, state TEXT DEFAULT '{}', answers TEXT DEFAULT '{}',
            hints TEXT DEFAULT '{}', note TEXT DEFAULT '', phase INTEGER DEFAULT 0,
            job TEXT DEFAULT '', active INTEGER DEFAULT 1);
        CREATE TABLE snapshots (
            id INTEGER PRIMARY KEY, unit TEXT, created INTEGER, label TEXT, state TEXT, metrics TEXT);
        CREATE TABLE events (
            created INTEGER, unit TEXT, action TEXT, duration REAL);
        PRAGMA user_version=1;
        """)
        con.execute('INSERT INTO attempts(unit,revision,seed,created,note,phase) VALUES(?,?,?,?,?,?)',
                    ('01.08',revision('01.08'),42,1000,'Старая заметка',3))
        con.execute('INSERT INTO snapshots(unit,created,label,state,metrics) VALUES(?,?,?,?,?)',
                    ('01.08',1000,'Снимок','{}','{}'))
        con.commit()
    store=Store(tmp_path)
    with store.db() as db:
        assert db.execute('PRAGMA user_version').fetchone()[0]==4
        cols={r[1] for r in db.execute('PRAGMA table_info(attempts)').fetchall()}
        assert 'code_pass' in cols
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert {'case_runs','diagnostic'}<=tables
        dcols={r[1] for r in db.execute('PRAGMA table_info(diagnostic)').fetchall()}
        assert {'id','created','score','total','recommended','summary','breakdown','answers','completed'}<=dcols
    assert store.progress()['01.08']==3
    assert store.attempt('01.08')['note']=='Старая заметка'
    assert store.diagnostic() is None
    saved=store.save_diagnostic(4,6,'00.01',{'py1':0},breakdown={'python':1,'linalg':2,'prob':1},summary='Начните с 00.01')
    assert saved['score']==4 and saved['total']==6 and saved['recommended']=='00.01'
    assert saved['breakdown']=={'python':1,'linalg':2,'prob':1} and saved['completed'] is True
    assert store.diagnostic()==saved
    store.record_case('compare','ai4i',kind='forest',split='random',metrics={'Контроль':0.97})
    store.record_case('check','ai4i',answers={'q1':'27','q2':'0'},verdict={'verdict':[True,True],'passed':True})
    assert len(store.case_runs('ai4i'))==2
    backup=store.reset()
    assert store.case_runs()==[] and store.progress()=={} and store.diagnostic() is None
    with contextlib.closing(sqlite3.connect(backup)) as con:
        assert con.execute('SELECT count(*) FROM case_runs').fetchone()[0]==2
        assert con.execute('SELECT count(*) FROM snapshots').fetchone()[0]==1
        assert con.execute('SELECT count(*) FROM diagnostic').fetchone()[0]==1

    # Verify v2 -> v3 migration compatibility on a v2 database.
    v2_home=tmp_path/'v2_home'
    v2_prog=v2_home/'progress'
    v2_prog.mkdir(parents=True)
    with contextlib.closing(sqlite3.connect(v2_prog/'learn-v6.sqlite')) as con:
        con.executescript("""
        CREATE TABLE attempts (
            id INTEGER PRIMARY KEY, unit TEXT, revision TEXT, seed INTEGER,
            created INTEGER, state TEXT DEFAULT '{}', answers TEXT DEFAULT '{}',
            hints TEXT DEFAULT '{}', note TEXT DEFAULT '', phase INTEGER DEFAULT 0,
            job TEXT DEFAULT '', active INTEGER DEFAULT 1, code_pass TEXT DEFAULT '{}');
        CREATE TABLE snapshots (
            id INTEGER PRIMARY KEY, unit TEXT, created INTEGER, label TEXT, state TEXT, metrics TEXT);
        CREATE TABLE events (
            created INTEGER, unit TEXT, action TEXT, duration REAL);
        CREATE TABLE case_runs (
            id INTEGER PRIMARY KEY, created INTEGER, type TEXT DEFAULT 'compare',
            name TEXT, kind TEXT DEFAULT '', split TEXT DEFAULT '',
            params TEXT DEFAULT '{}', metrics TEXT DEFAULT '{}',
            answers TEXT DEFAULT '{}', verdict TEXT DEFAULT '{}');
        PRAGMA user_version=2;
        """)
        con.commit()
    v2_store=Store(v2_home)
    with v2_store.db() as db:
        assert db.execute('PRAGMA user_version').fetchone()[0]==4
        dcols={r[1] for r in db.execute('PRAGMA table_info(diagnostic)').fetchall()}
        assert {'id','created','score','total','recommended','summary','breakdown','answers','completed'}<=dcols


def test_code_pass_persists_across_restart(tmp_path):
    k='02.02'
    s1=Service(tmp_path)
    a=s1.api('open',{'unit':k})['attempt']
    b=dict(unit=k,aid=a['id'])
    expr=problems.BANK[k][1][2][1]
    j=run(s1,b,code(k,a['seed']).replace('result = None','result = '+expr))
    assert j['status']=='ok'

    # Simulate service restart with empty in-memory Jobs.
    s2=Service(tmp_path)
    assert not s2.jobs.items
    opened=s2.api('open',{'unit':k})
    assert opened['codePassed'] is True
    res=complete(s2,a,k,job=None)
    assert res['verdict']==[True,True,True] and res['phase']==3
    assert s2.store.progress()[k]==3

    # Editing source invalidates the persisted code_pass until re-run.
    k2='04.02'
    a2=s2.api('open',{'unit':k2})['attempt']
    b2=dict(unit=k2,aid=a2['id'])
    j2=run(s2,b2,code(k2,a2['seed']).replace('result = None','result = '+problems.BANK[k2][1][2][1]))
    assert j2['status']=='ok'
    s3=Service(tmp_path)
    src=s3.api('source',b2)
    s3.api('save',dict(b2,text=src['text'].replace(problems.BANK[k2][1][2][1],'0'),hash=src['hash']))
    assert s3.api('open',{'unit':k2})['codePassed'] is False
    assert complete(s3,a2,k2)['verdict'][2] is False


def test_case_questions_and_api(tmp_path):
    from mlcourse.cases import CASES, CASE_QUESTIONS, public_questions
    pub=public_questions()
    assert set(pub)==set(CASES)
    for name,qs in pub.items():
        assert len(qs)==len(CASE_QUESTIONS[name])>=1
        assert all('expected' not in q and 'why' not in q for q in qs)
    s=Service(tmp_path)
    bad=s.api('case_check',{'name':'ai4i','answers':{'q1':'999','q2':'1'}})
    assert bad['passed'] is False and bad['verdict']==[False,False]
    good=s.api('case_check',{'name':'ai4i','answers':{'q1':'27','q2':'0'}})
    assert good['passed'] is True and good['verdict']==[True,True]
    runs=s.api('course',{})['caseRuns']
    assert len(runs)==2 and runs[0]['type']=='check' and runs[0]['verdict']['passed'] is True
    assert len(s.api('report',{})['caseRuns'])==2


def test_job_files_security_and_storage_plot_cleanup(tmp_path):
    import http.client
    import threading
    from mlcourse.server import create_server

    server=create_server(tmp_path)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        s=server.service
        a=s.api('open',{'unit':'01.08'})['attempt']
        b=dict(unit='01.08',aid=a['id'])
        plot_code=(
            'from pathlib import Path\n'
            'Path("plot.png").write_bytes(b"\\x89PNG\\r\\n\\x1a\\nfake")\n'
            'Path("chart.svg").write_text("<svg></svg>",encoding="utf8")\n'
            'Path("secret.txt").write_text("hidden",encoding="utf8")\n'
        )
        j=run(s,b,plot_code)
        assert j['status']=='ok' and j['plots']==['chart.svg','plot.png']
        jid=j['id']

        def fetch(path,host=None):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=10)
            try:
                conn.request('GET',path,headers={'Host':host or f'127.0.0.1:{server.server_port}'})
                resp=conn.getresponse()
                return resp.status,resp.getheader('Content-Type',''),resp.read()
            finally:
                conn.close()

        st,ct,body=fetch(f'/job-files/01.08/{jid}/plot.png')
        assert st==200 and 'image/png' in ct and body.startswith(b'\x89PNG')
        st,ct,body=fetch(f'/job-files/01.08/{jid}/chart.svg')
        assert st==200 and 'image/svg+xml' in ct and b'<svg>' in body
        assert fetch(f'/job-files/01.08/{jid}/secret.txt')[0]==403
        assert fetch(f'/job-files/01.08/{jid}/..%2Fsecret.png')[0]==403
        assert fetch(f'/job-files/..%2Fprogress/{jid}/plot.png')[0]==403
        assert fetch(f'/job-files/99.99/{jid}/plot.png')[0]==404
        assert fetch(f'/job-files/01.08/{jid}/plot.png',host='evil.example:80')[0]==403

        job_dir=tmp_path/'results'/'01.08'/jid
        assert (job_dir/'plot.png').is_file() and (job_dir/'chart.svg').is_file()
        preview=s.api('storage',{})['preview']
        assert len(preview)==1
        assert s.api('storage',dict(delete=True,preview=preview))['deleted']==1
        assert not (job_dir/'plot.png').exists() and not (job_dir/'chart.svg').exists()
    finally:
        server.shutdown()
        server.server_close()
        server.service.jobs.close()


def test_glossary_forms_cover_all_multiword_terms():
    import re
    from mlcourse.courseware import GLOSSARY_FORMS
    multiword=[t for t in GLOSSARY if len(t.split())>=2]
    assert len(GLOSSARY)==212
    assert len(multiword)==55
    assert len(GLOSSARY_FORMS)==len(GLOSSARY)
    assert {f['term'] for f in GLOSSARY_FORMS}==set(GLOSSARY)
    keys=[(f['words'],f['length']) for f in GLOSSARY_FORMS]
    assert keys==sorted(keys,reverse=True)
    for f in GLOSSARY_FORMS:
        rx=re.compile(f['pattern'],re.I)
        assert rx.fullmatch(f['term']),f['term']
    by_term={f['term']:re.compile(f['pattern'],re.I) for f in GLOSSARY_FORMS}
    for term,inflected in [
        ('Бинарный признак','бинарных признаков'),
        ('Метод Нестерова','методу Нестерова'),
        ('Матрица ошибок','матрице ошибок'),
        ('Опорный вектор','опорными векторами'),
    ]:
        assert by_term[term].fullmatch(inflected),(term,inflected)


def test_diagnostic_api_and_recommendations(tmp_path):
    s=Service(tmp_path)
    initial=s.api('diagnostic',{})
    assert initial['diagnostic'] is None
    assert len(initial['questions'])==6
    assert all('correct' not in str(q) for q in initial['questions'])

    # Bool answers and non-dict payloads must be rejected; python < 2 recommends 00.01.
    with pytest.raises(ValueError):
        s.api('diagnostic',{'answers':[]})
    low_py=s.api('diagnostic',{'answers':{'py1':True,'py2':1,'la1':0,'la2':0,'pr1':0,'pr2':0}})
    assert low_py['verdict']==[False,False,True,True,True,True]
    assert low_py['diagnostic']['score']==4 and low_py['diagnostic']['total']==6
    assert low_py['diagnostic']['breakdown']=={'python':0,'linalg':2,'prob':2}
    assert low_py['diagnostic']['recommended']=='00.01'
    assert 'py1' not in low_py['diagnostic']['answers']
    assert s.api('report',{})['diagnostic']==low_py['diagnostic']

    # python == 2 recommends 01.01 even if math topics need review.
    high_py=s.api('diagnostic',{'answers':{'py1':0,'py2':0,'la1':1,'la2':0,'pr1':1,'pr2':1}})
    assert high_py['verdict']==[True,True,False,True,False,False]
    assert high_py['diagnostic']['breakdown']=={'python':2,'linalg':1,'prob':0}
    assert high_py['diagnostic']['recommended']=='01.01'
    assert s.api('report',{})['diagnostic']==high_py['diagnostic']
    assert s.api('course',{})['diagnostic']==high_py['diagnostic']

    s.api('reset',{'confirm':'СБРОС'})
    assert s.api('diagnostic',{})['diagnostic'] is None
    assert s.api('report',{})['diagnostic'] is None


def test_extra_unit_reflection_gating_with_choices(tmp_path):
    s=Service(tmp_path)
    k='X.01'
    opened=s.api('open',{'unit':k})
    a=opened['attempt']
    b=dict(unit=k,aid=a['id'])
    seed=a['seed']
    right=choices.correct(k,seed)
    assert len(right)>=2

    wrong0=(right['0']+1)%len(opened['unit']['choices'][0]['options'])
    rev_bad=s.api('review',dict(b,choices={'0':wrong0,'1':right['1']}))
    assert rev_bad['verdict']==[] and rev_bad['choices']==[False,True] and len(rev_bad['why'])==len(right)
    rev_ok=s.api('review',dict(b,choices=right))
    assert rev_ok['choices']==[True]*len(right) and all(rev_ok['why'])

    s.api('remember',dict(b,note='Черновик наблюдения',state=a['state'],choices={'0':right['0']}))
    reopened=s.api('open',{'unit':k})['attempt']
    assert reopened['note']=='Черновик наблюдения'
    assert reopened['answers']['c0']==right['0']

    long_note='Пошагово проверено поведение срезов и выражений на тестовых данных.'
    with pytest.raises(ValueError):
        s.api('reflection',dict(b,note='Слишком коротко',choices=right))
    with pytest.raises(ValueError):
        s.api('reflection',dict(b,note=long_note))
    with pytest.raises(ValueError):
        s.api('reflection',dict(b,note=long_note,choices={'0':wrong0,'1':right['1']}))
    assert s.store.progress().get(k,0)==0

    done=s.api('reflection',dict(b,note=long_note,choices={'1':right['1']}))
    assert done['phase']==3 and done['progress'][k]==3
    assert done['choices']==[True]*len(right) and all(done['why'])
    assert s.store.progress()[k]==3


def test_08_07_and_08_08_swap_consistency():
    from mlcourse.cases import CASES
    assert 'смещение' in UNITS['08.07']['title'].lower() and 'разброс' in UNITS['08.07']['title'].lower()
    assert 'бэггинг' in UNITS['08.08']['title'].lower() and 'случайный лес' in UNITS['08.08']['title'].lower()
    assert UNITS['08.07']['requires']==['08.06']
    assert UNITS['08.08']['requires']==['08.07']
    assert UNITS['08.09']['requires']==['08.08']
    assert '08.08' in CASES['ai4i'][1].split() and '08.07' not in CASES['ai4i'][1].split()
    assert '08.08' in CASES['iot'][1].split() and '08.07' not in CASES['iot'][1].split()
