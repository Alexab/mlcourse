"""Independent acceptance examples for the optional preparation module."""
import time
from dataclasses import replace
from pathlib import Path

import pytest

from mlcourse import prep
from mlcourse.courseware import revision
from mlcourse.prep_check import cases, compare, Mistake
from mlcourse.server import Service, grade_diagnostic
from mlcourse.storage import Store


SOLUTIONS = {
    'py_read':'float(raw.strip()[:-2])',
    'py_interval':'low <= value < high',
    'py_ratio':'round(errors / total,2)',
    'py_lengths':'[len(s) for s in text.splitlines()]',
    'py_lines':'[i for i,s in enumerate(path.read_text(encoding="utf-8").splitlines(),1) if len(s)>limit]',
    'py_zip':'dict(zip(names,values))',
    'py_means':'X.mean(axis=0)',
    'py_center':'X-X.mean(axis=0)',
    'py_pairs':'a-b.ravel()',
    'py_columns':'df[names]',
    'py_order':'(X.iloc[order],y.iloc[order])',
    'py_ids':'[i for i,(l,r) in enumerate(zip(X.index,y.index)) if l!=r]',
}


def solution(item,variant=1):
    task=prep.TASKS[item]
    start,tail=task.template(variant).split('    return ',1)
    return start+'    return '+SOLUTIONS[item]+'\n'+tail.split('\n',1)[1]


@pytest.mark.parametrize('item', SOLUTIONS)
def test_independent_inputs(item,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    task=prep.TASKS[item]
    assert task.template(1)!=task.template(2)
    for variant in (1,2):
        test={'__name__':'__main__'}
        exec(solution(item,variant),test)
        data=list(cases(item,41,variant))
        assert len(data)>=3
        for args,expected in data:
            compare(test['solve'](*args),expected)
            with pytest.raises(Mistake):
                compare(None,expected)
        with pytest.raises(Mistake):
            compare(data[0][1],data[1][1])
        task.show(variant)


@pytest.mark.parametrize('answers,recommended', [
    ({},'01.01'),({'py1':0,'py2':1},'00.01'),({'py1':1,'py2':0},'00.03'),
    ({'py1':1,'py2':1},'00.01'),({'py1':0,'py2':0},'01.01')])
def test_preparation_diagnostics(answers,recommended):
    d=grade_diagnostic(answers)
    assert d['recommended']==recommended and 'Пропущено' in d['summary']
    if answers.get('py1')==1:assert '00.03' in d['summary']


def opened(s,key='00.03'):
    result=s.api('open',dict(unit=key))
    return dict(unit=key,aid=result['attempt']['id'],slot=result['prep']['slot']),result


def do_run(s,b,item,src=None,check=True):
    sel=s.api('prep',dict(b,item=item,action='select'))
    req=dict(b,slot=sel['prep']['slot'])
    f=s.api('save',dict(req,text=src or solution(item),hash=sel['source']['hash']))
    job=s.api('run',dict(req,hash=f['hash'],checking=check))
    end=time.monotonic()+40
    while job['status']=='running' and time.monotonic()<end:
        time.sleep(.04)
        job=s.api('job',dict(req,job=job['id']))
    assert job['status']!='running'
    return job


def test_prep_credit_restart_and_export(tmp_path):
    s=Service(tmp_path)
    b,r=opened(s)
    with pytest.raises(ValueError):s.api('reflection',dict(b,note='пример '*20))
    assert do_run(s,b,'py_means',check=False)['status']=='ok'
    assert s.store.progress()['00.03']==0
    assert do_run(s,b,'py_means')['phase']==1
    assert do_run(s,b,'py_means')['phase']==1
    assert do_run(s,b,'py_pairs')['phase']==1
    assert do_run(s,b,'py_center','def solve(X):return X.mean(axis=1)')['category']=='shape'
    assert do_run(s,b,'py_center')['phase']==3
    assert do_run(s,b,'py_pairs','def solve(a,b):return None')['category']=='type'
    assert s.api('course',{})['prepCounts']['00.03']['required']==2
    assert all(not e.get('code') for e in s.store.report()['attempts'][0]['exercises'])
    s.jobs.close()
    store=Store(tmp_path)
    assert store.progress()['00.03']==3
    exercises=store.report(True)['attempts'][0]['exercises']
    assert len(exercises)==3 and all(e.get('code')==solution(e['id']) for e in exercises)


def test_prep_alternate_variant_and_conflict(tmp_path):
    s=Service(tmp_path)
    b,r=opened(s)
    draft={'editors':{str(b['slot']):dict(text='my draft',base=r['source']['hash'])}}
    change=dict(b,version=r['version'],owner=r['owner'],draft=draft)
    s.api('draft',change)
    assert s.api('draft',dict(change,draft={'editors':{}}))['conflict']
    next_slot=s.api('prep',dict(b,item='py_means',action='new'))['prep']
    assert s.store.draft(r['attempt'])['draft']==draft
    assert next_slot['slot']!=b['slot']
    assert [q['variant'] for q in next_slot['exercises']]==[2,1,1]
    with pytest.raises(ValueError):s.api('prep',dict(b,item='py_means',action='new'))
    with pytest.raises(ValueError):s.api('source',b)
    with pytest.raises(ValueError):s.api('prep',dict(b,item='py_zip',action='select'))


def test_migration_retains_legacy_solution(tmp_path,monkeypatch):
    store=Store(tmp_path)
    a=store.attempt('00.01')
    src=store.source(a)
    store.draft(a,dict(version=0,owner=store.draft(a)['owner'],draft={'editor':{'text':'old'}}))
    store.update(a,note='Сохранить',phase=3)
    with store.db() as db:db.execute("UPDATE attempts SET revision='legacy'")
    assert store.progress()['00.01']==-1
    new=store.attempt('00.01')
    assert new['id']!=a['id'] and new['phase']==0
    assert store.report()['attempts'][-1]['archived']
    assert store.draft(a)['draft']['editor']['text']=='old'
    assert Path(src['path']).read_text('utf8')==src['text']
    assert [r['text'] for r in store.prep_history(new)]==['old',src['text']]
    before=revision('00.01')
    for item in ('py_ratio','py_read'):
        monkeypatch.setitem(prep.TASKS,item,replace(prep.TASKS[item],check_version=999))
        assert (revision('00.01')==before)==(item=='py_ratio')


def test_late_check_cannot_change_active_variant_or_another_exercise(tmp_path):
    store=Store(tmp_path)
    a=store.attempt('00.03')
    first=store.prep_open(a)['slot']
    def start(job):
        store.start_run({'id':job,'checking':True,'source':store.source(a)['text']},a,'tests')
    def complete(job,status='ok'):
        result=dict(id=job,status=status,output='PREP:ok\n')
        store.finish_run(result)
        return result
    start('older')
    start('latest')
    assert complete('older')['stale']
    assert not complete('latest','cancelled').get('passed')
    start('replaced')
    store.prep_open(a,'py_means',first)
    assert complete('replaced')['stale']
    start('edited')
    source=store.source(a)
    store.save(a,'pass',source['hash'])
    assert complete('edited')['stale']
    assert store.prep_counts()['00.03']['required']==0
    store.prep_open(a,'py_pairs')
    start('optional')
    store.prep_open(a,'py_center')
    complete('optional')
    assert store.prep_counts()['00.03']==dict(required=0,bonus=True,tried=True)
    start('center')
    assert complete('center')['phase']==1
    store.prep_open(a,'py_means')
    start('means')
    assert complete('means')['phase']==3
    assert {e['accepted_job'] for e in store.report()['attempts'][0]['exercises'] if e.get('accepted_job')}=={'optional','center','means'}
    store.reset()
    assert not store.report()['attempts']


def test_optional_revision_preserves_credit(tmp_path,monkeypatch):
    s=Service(tmp_path)
    b,r=opened(s,'00.01')
    for item in ('py_read','py_interval','py_ratio'):assert do_run(s,b,item)['passed']
    s.jobs.close()
    monkeypatch.setitem(prep.TASKS,'py_ratio',replace(prep.TASKS['py_ratio'],check_version=999))
    store=Store(tmp_path)
    same=store.attempt('00.01')
    assert same['id']==b['aid'] and same['phase']==3
    slots=store.prep_open(same)['exercises']
    assert [q['credited'] for q in slots]==[True,True,False]
    assert store.prep_counts()['00.01']==dict(required=2,bonus=False,tried=False)
    assert sum(bool(q['archived']) for q in store.report(True)['attempts'][0]['exercises'])==1


def test_syntax_error_and_changed_input(tmp_path):
    s=Service(tmp_path)
    b,_=opened(s)
    assert do_run(s,b,'py_means','def solve(X) return 7')['category']=='syntax'
    changed='def solve(X):\n    z=X.mean(axis=0)\n    X[:]=0\n    return z'
    result=do_run(s,b,'py_means',changed)
    assert result['category']=='value' and 'данные изменились' in result['output']
    assert s.store.progress()['00.03']==0
    s.jobs.close()


def test_prep_history_stays_out_of_reports_and_cleanup(tmp_path):
    s=Service(tmp_path)
    b,r=opened(s,'00.01')
    for item in ('py_read','py_interval'):
        assert do_run(s,b,item)['passed']
    s.jobs.close()
    notes='Добровольный вывод после зачёта'
    s.api('draft',dict(b,version=r['version'],owner=r['owner'],draft={'note':notes}))
    s.api('prep',dict(b,action='new',item='py_read'))
    assert s.api('prep',dict(b,action='history'))['records'][0]['text']==solution('py_read')
    assert s.api('storage',{})['preview']==[]
    assert s.store.report()['attempts'][0]['note']==notes
    result=s.store.report(True)['attempts'][0]
    assert result['phase']==3 and result['prepCounts']['required']==2
    assert len([e for e in result['exercises'] if e.get('code')])==2


@pytest.mark.parametrize('key',['00.01','00.02','00.03','00.04'])
@pytest.mark.parametrize('reverse',[False,True])
def test_both_required_orders(tmp_path,key,reverse):
    from mlcourse.prep import exercises
    s=Service(tmp_path)
    try:
        base,_=opened(s,key)
        first,second,optional=exercises(key)
        if reverse:
            first,second=second,first
        assert do_run(s,base,first.item)['phase']==1
        assert do_run(s,base,second.item)['phase']==3
        failure=do_run(s,base,optional.item,'def solve(*args):return None')
        assert failure['status']=='error' and not failure.get('passed'),failure
        assert s.store.progress()[key]==3
    finally:
        s.jobs.close()
