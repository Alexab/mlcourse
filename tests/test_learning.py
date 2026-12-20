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
    assert not s.api('report',{})['events']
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
    'texts=[line for p in paths for line in p.read_text(encoding="utf8").splitlines()]; n=list(map(len,texts)); return min(n),max(n),sum(n)/len(n),"".join(texts).count("a")',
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
    assert s.store.progress()[k]==3

def test_version_and_pilot(tmp_path,monkeypatch):
    s=Service(tmp_path)
    (tmp_path/'progress'/'pilot.on').touch()
    k='01.08'
    a=s.api('open',dict(unit=k))['attempt']
    s.api('activity',dict(unit=k,aid=a['id'],action='active',duration=8))
    complete(s,a,k)
    former=s.store.workfile(a)
    report=s.store.report()
    assert [r['action'] for r in report['events']]==['open','active','pass']
    assert set(report['events'][0])=={'created','action','unit','duration'}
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
        '07.04':(0,dict(shape=1,m=4,eps=.85)),
        '07.12':(7,{}),
        '08.03':(8,dict(noise=1)),
        '08.06':(8,dict(kind=2,noise=1)),
        '11.01':(0,dict(cross=-2)),
        '11.02':(6,dict(kind=0,width=2,depth=1,f_x1sq=1,f_x2sq=1)),
        '11.04':(10,dict(kind=0,scale=2.5,bn=1)),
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
            else:
                assert check(k,i,val,None)['correct'] and not check(k,i,[],None)['correct']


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
        assert key in UNITS and UNITS[key]['route'] == 'core', key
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


def test_lesson_needs_conceptual_answers(tmp_path):
    from mlcourse.server import Service
    s=Service(tmp_path)
    k='01.07'
    a=s.api('open',dict(unit=k))['attempt']
    answers={str(i):str(problems.problem(k,a['seed'],i)[1]) for i in range(3)}
    r=s.api('check',dict(unit=k,aid=a['id'],answers=answers,choices={},job=None))
    assert r['phase']==2 and not any(r['choices'])
    assert complete(s,a,k)['phase']==3


def test_every_core_lesson_has_two_conceptual_questions():
    from mlcourse.choices import BANK
    core={k for k,u in UNITS.items() if u['route']=='core'}
    assert {k for k in core if len(BANK.get(k,[]))!=2}==set()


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
    assert '!keys.length&&!maxStep' in app_js and 'id="liveBonus"' in app_js and 'Выполнено ✓' in app_js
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
