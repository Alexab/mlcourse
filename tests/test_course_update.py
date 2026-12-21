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
