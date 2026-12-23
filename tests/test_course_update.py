"""Regressions observed on refactoring at fabe54e."""
import pytest

from mlcourse.server import Service
from mlcourse.storage import Store


def test_draft_isolation(tmp_path):
    a, b = [Service(tmp_path/p) for p in ('alice','bob')]
    first, other = [s.api('open',dict(unit='01.01')) for s in (a,b)]
    assert first['attempt']['id'] == other['attempt']['id']
    data = dict(unit='01.01', aid=first['attempt']['id'], owner=first['owner'],
                version=0, draft=dict(answers={'answer0':'1234'},note='A'))
    with pytest.raises(ValueError):
        b.api('draft',data)
    assert a.api('draft',data)['version']==1
    old=a.api('draft',dict(data,draft={'note':'stale'}))
    assert old['conflict'] and old['draft']['note']=='A'
    assert Service(tmp_path/'alice').api('open',dict(unit='01.01'))['draft']==data['draft']
    a.store.reset()
    assert a.api('open',dict(unit='01.01'))['owner']!=first['owner']
    with pytest.raises(ValueError):
        a.api('draft',data)


def test_save_before_poll_and_reject_changed_file(tmp_path):
    s=Service(tmp_path)
    u=s.api('open',dict(unit='P.01'))
    b=dict(unit='P.01',aid=u['attempt']['id'])
    original=u['source']
    solution=original['text'].replace('return None',
        'texts=[x for f in paths for x in f.read_text(encoding="utf8").splitlines()]; '
        'n=list(map(len,texts)); return (min(n),max(n),sum(n)/len(n),"".join(texts).count("a")) if n else (0,0,0.,0)')
    src=s.api('save',dict(b,text=solution,hash=original['hash']))
    job=s.api('run',dict(b,checking=True))
    s.jobs.items[job['id']]['worker'].join(15)
    assert s.store.progress()['P.01']==2
    for _ in range(2):
        assert s.api('job',dict(b,job=job['id']))['passed']
    s=Service(tmp_path)
    assert s.api('job',dict(b,job=job['id']))['passed']
    new=s.api('save',dict(b,text=original['text'],hash=src['hash']))
    body=dict(b,note='Сравнил значения среднего на разных коллекциях файлов и проверил длины строк.',
              summary=dict(_version=1,rows=3,minimum=0,maximum=4,mean=2,letters=1))
    with pytest.raises(ValueError):
        s.api('reflection',body)
    s.api('save',dict(b,text=solution,hash=new['hash']))
    assert s.api('reflection',body)['phase']==3
    s.api('save',dict(b,text=original['text'],hash=src['hash']))
    report=s.store.report(True)['attempts'][0]
    assert report['code']==solution and report['accepted_job']==job['id']
    assert 'code' not in s.store.report()['attempts'][0]


def test_old_titles(tmp_path):
    s=Store(tmp_path)
    with s.db() as db:
        db.executemany("INSERT INTO attempts(unit,revision,phase,seed) VALUES(?,?,3,1)",
                       [('07.03','3cc8bda568b8'),('09.08','reflection-1')])
    s=Store(tmp_path)
    rows={r['unit']:r for r in s.report()['attempts']}
    assert rows['07.03']['title']=='DBSCAN'
    assert rows['09.08']['archived'] and 'Квантили' in rows['09.08']['title']
    assert s.progress().get('07.03')!=3


def test_barrier_rechecks_all_pages_and_running_jobs(monkeypatch):
    from types import SimpleNamespace
    from mlcourse.updates import UpdateBarrier
    u=UpdateBarrier()
    jobs=SimpleNamespace(items={})
    for tab in ['a','b']:
        u.visit({'tab':tab})
    def command(action='prepare'):
        return u.prepare(action,'update',jobs)
    assert command()=='waiting'
    with pytest.raises(ValueError):
        with u.operation('run'):pass
    with u.operation('draft'):
        assert command()=='busy'
    u.visit(dict(tab='a',ack='update'))
    u.visit(dict(tab='b',ack='conflict'))
    assert command('commit')=='conflict'
    u.visit(dict(tab='b',ack='update'))
    assert command()=='ready'
    jobs.items['new']=dict(status='running')
    assert command('commit')=='busy'
    jobs.items['new']=dict(status='ok',write_error=True)
    assert command('commit')=='write'
    jobs.items.clear()
    assert command('cancel')=='cancelled'
    with u.operation('run'):pass
    assert command()=='waiting'
    monkeypatch.setattr(u,'deadline',0)
    assert command('commit')=='expired'
    with u.operation('new'):pass
    assert command()=='waiting'
    for tab in ['a','b']:
        u.visit(dict(tab=tab,ack='update'))
    assert command()=='ready'
    u.visit(dict(tab='new'))
    assert command('commit')=='waiting'
    u.visit(dict(tab='new',leave=True))
    assert command('commit')=='ready'
    with pytest.raises(ValueError):
        with u.operation('save'):pass


def test_pre_migration_copy_and_cosmetic_edits(tmp_path,monkeypatch):
    import sqlite3
    from mlcourse import problems, choices
    s=Store(tmp_path)
    old=s.attempt('01.01')
    s.update(old,phase=3,note='Сохранено')
    with s.db() as db:db.execute('PRAGMA user_version=3')
    s=Store(tmp_path)
    s=Store(tmp_path)
    copy,=(tmp_path/'backups').glob('before-v4-*.sqlite')
    backup=sqlite3.connect(copy)
    try:
        assert backup.execute('PRAGMA user_version').fetchone()[0]==3
        assert backup.execute('SELECT note FROM attempts').fetchone()[0]=='Сохранено'
    finally:backup.close()
    k='01.01'
    prompt,items=problems.BANK[k]
    monkeypatch.setitem(problems.BANK,k,(prompt.rstrip('.')+'!',items))
    q,opts=choices.BANK[k][0]
    monkeypatch.setitem(choices.BANK,k,[(q+'  ',opts),*choices.BANK[k][1:]])
    assert s.attempt(k)['id']==old['id'] and s.progress()[k]==3
    monkeypatch.setitem(problems.BANK,k,(prompt+' Другая задача.',items))
    assert s.attempt(k)['id']!=old['id']
    assert s.report()['attempts'][-1]['archived']


def test_reject_stale_course_file(tmp_path,monkeypatch):
    import zipfile
    from installer import build
    course=tmp_path/'mlcourse'/'course'
    course.mkdir(parents=True)
    (course/'01.md').write_bytes(b'current')
    monkeypatch.setattr(build,'ROOT',tmp_path)
    with zipfile.ZipFile(tmp_path/'package.whl','w') as archive:
        archive.writestr('mlcourse/course/01.md','current')
        build.validate_course(archive)
        archive.writestr('mlcourse/course/09.md','obsolete')
        with pytest.raises(ValueError,match='09.md'):build.validate_course(archive)


def test_examples_and_invalid_solutions(capsys):
    import math
    from mlcourse import courseware as cw, problems as pb
    assert cw.WARMUPS.keys()==pb.CODE
    for k,item in cw.WARMUPS.items():
        exec(item['code'],{})
        assert capsys.readouterr().out.strip()==item['output'].strip(),k
        for seed in [0,7,42]:
            _,x,*_=pb.problem(k,seed,2)
            tests=pb.harness(k,seed).replace('from solution import solve','')
            for bad in (x,[x],True,math.nan):
                with pytest.raises(ValueError):
                    exec(tests,{'solve':lambda **kwargs:bad})


def test_navigation_targets():
    from mlcourse.courseware import SLIDE_INDEX,SLIDE_ACTIONS,UNITS,lesson
    assert len(SLIDE_INDEX)==706
    for page,action in SLIDE_ACTIONS.items():
        key=SLIDE_INDEX[page][0]
        assert key in UNITS and any(x['slide']==page and x['action']==action
                                   for x in lesson(key,0)['slideActions'])


def test_ai4i_binary_event_is_not_a_count():
    import csv,gzip
    from mlcourse.courseware import BASE
    with gzip.open(BASE/'data'/'ai4i.csv.gz','rt',encoding='utf-8-sig') as source:
        rows=[(int(r['Machine failure']),[int(r[k]) for k in ('TWF','HDF','PWF','OSF','RNF')])
              for r in csv.DictReader(source)]
    assert sum(y!=any(types) for y,types in rows)==27
    assert sum(y!=sum(types) for y,types in rows)==51
    assert sum(sum(types)>1 for _,types in rows)==24


def test_forecast_counterexamples():
    from mlcourse.forecast import pair
    def metrics(key):
        p=pair(key)
        return p['before']['metrics'],p['after']['metrics']
    a,b=metrics('01.01')
    assert a['Доля ошибок на графике']==pytest.approx(40/114)
    assert b['Доля ошибок на графике']==pytest.approx(154/400)
    a,b=metrics('01.05')
    assert b['MSE обучения']<a['MSE обучения'] and b['MSE валидации']>a['MSE валидации']
    assert [v['Обучений'] for v in metrics('01.06')]==[3,12]
    assert [v['Ошибок'] for v in metrics('02.03')]==[4,0]
    assert [(v['Листьев'],v['Ошибок на обучении']) for v in metrics('05.05')]==[(2,50),(3,6)]
    for v in metrics('07.11'):
        assert v['Отклонение от цели']==pytest.approx(abs(v['Средняя P(B)']-v['Цель']),abs=1e-7)
    for v in metrics('08.07'):
        assert v['Прямой расчёт']==pytest.approx(v['Смещение²']+v['Разброс']+v['Шум²'])


def test_limits_in_lesson_examples():
    import math
    import numpy as np
    from mlcourse.courseware import LESSONS,READING
    from mlcourse.experiments.neighbors import kernel
    d=np.array([1.,2.,3.,3.])
    for k in range(4):
        assert np.count_nonzero(kernel(d/d[-1],k))==2
        assert kernel(np.ones(4),k).sum()==0
    assert 'одинаков' in LESSONS['02.04'] or 'расстояниях $(1,2,3,3)$' in LESSONS['02.04']
    # Critical point with a vanishing gradient, even on a schedule with divergent sum.
    w=0.
    for t in range(1,101):
        w-=4*w*(w*w-1)/t
    assert (w*w-1)**2==1
    assert 'расписания мало' in LESSONS['03.04']
    # Left and right derivatives of the absolute error disagree at a median.
    def cost(c,sales=(1,2,10),price=4):
        return sum(max(c-y,price*(y-c)) for y in sales)
    assert [cost(c) for c in (1,2,10)]==[40,33,17]
    assert all(cost(c,price=2)==17 for c in (2,3,5.5,10))
    values=[cost(c,(1,2,3,4,50),1) for c in (2,3,4)]
    assert np.diff(values).tolist()==[-1,1]
    assert '4 · (1 + 9)' in LESSONS['04.09']
    # Under a 32-fold sample increase both terms in the MSE bound drop 16-fold.
    def terms(n):
        h=n**(-1/5)
        return np.array([h**4,1/(n*h)])
    assert np.allclose(terms(3200)/terms(100),[1/16,1/16])
    assert 'O(n^{-4/5})' in LESSONS['06.04'] and 'O(n^{-2/5})' in LESSONS['06.04']
    phi=lambda z:math.exp(-z*z/2)/math.sqrt(2*math.pi)
    # Identical components give equal responsibilities and stay at zero after EM.
    for x in [-2,2]:
        assert (phi(x-2)+phi(x+2))/2 > phi(x)
    assert 'не убывает' in LESSONS['07.03']
    forecasts=np.array([3,5])
    assert np.mean((forecasts-2)**2)==(forecasts.mean()-2)**2+forecasts.var()==5
    assert 'квадрат' in READING['08.07']['result'].lower()
    assert 3*math.log(2)!=pytest.approx(math.log(3))
    assert 'softmax' in LESSONS['11.11'].lower()


def test_independent_examples_cover_catalog():
    import re
    from mlcourse.courseware import BASE,UNITS
    doc=(BASE.parent/'docs'/'CONTROL_EXAMPLES.ru.md').read_text(encoding='utf8')
    sections=doc.split('\n### ')[1:]
    assert len(sections)==len(UNITS)
    for section,key in zip(sections,UNITS):
        assert section.startswith(key+' · '+UNITS[key]['title']+'\n')
        assert re.search(r'<summary>Проверить рассуждение</summary>\s*\S',section)


def test_update_waits_for_durable_result_and_cancel_does_not_pass(tmp_path):
    service=Service(tmp_path)
    a=service.store.attempt('P.01')
    try:
        job=service.jobs.start(a['unit'],a['id'],'print(17)',"import time; time.sleep(0.7); print(51)",attempt=a)
        def request(action):
            return service.updates.prepare(action,'w4',service.jobs)
        assert request('prepare')=='busy'
        service.jobs.items[job['id']]['worker'].join(15)
        assert request('prepare')=='ready'
        with service.store.db() as db:
            assert db.execute('SELECT status FROM executions WHERE attempt=?',(a['id'],)).fetchall()[0][0]=='ok'
        assert service.store.attempt(a['unit'])['phase']==2
        assert request('cancel')=='cancelled'
        b=service.store.attempt(a['unit'],new=True)
        job=service.jobs.start(b['unit'],b['id'],'print(17)',"import time; time.sleep(40)",attempt=b)
        service.jobs.stop(job['id'])
        service.jobs.items[job['id']]['worker'].join(15)
        assert service.store.attempt(b['unit'])['phase']==0
        assert not service.store.attempt(b['unit'])['code_pass']
    finally:
        service.jobs.close()
