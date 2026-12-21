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
              summary={'metric':'length','value':'2'})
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
