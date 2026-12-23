"""Learner profile and the service journal."""
import json
import re
import sys
from pathlib import Path
import os
import threading
import time
import urllib.error
import urllib.request

import pytest

from mlcourse import choices, problems
from mlcourse.journal import Journal, uid
from mlcourse.journal_analysis import collapse
from mlcourse.journal_schema import CLIENT_KINDS, FIELDS
from mlcourse.server import Service, create_server


def records(home):
    return [json.loads(l) for f in sorted((home/'logs').glob('*.jsonl')) for l in f.read_text(encoding='utf8').splitlines()]


@pytest.fixture
def server(tmp_path):
    http = create_server(tmp_path, 0)
    http.service.journal.configure('full')
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    port, session = http.server_port, http.service.session

    def post(op, body):
        request = urllib.request.Request(f'http://127.0.0.1:{port}/api/{op}', json.dumps(body).encode(),
                                         {'Content-Type': 'application/json', 'X-MLCourse': session})
        try:
            with urllib.request.urlopen(request) as answer:
                return answer.status, json.loads(answer.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())
    yield http, post
    http.shutdown()
    http.server_close()


def test_profile(tmp_path):
    s = Service(tmp_path)
    assert s.api('profile', {}) == {'profile': {'name': '', 'email': ''}}
    with pytest.raises(ValueError):
        s.api('profile', {'name': '  '})
    with pytest.raises(ValueError):
        s.api('profile', {'name': 'Анна', 'email': 'anna@'})
    saved = s.api('profile', {'name': '  Анна   Петрова ', 'email': ''})['profile']
    assert saved == {'name': 'Анна Петрова', 'email': ''}
    s.api('profile', {'name': 'Анна', 'email': 'anna@example.org'})
    assert s.api('course', {})['profile']['email'] == 'anna@example.org'
    assert s.api('report', {})['profile']['name'] == 'Анна'
    s.api('reset', {'confirm': 'СБРОС'})
    assert s.api('course', {})['profile']['name'] == 'Анна'


def test_api_calls_and_errors_are_journaled(server, tmp_path, monkeypatch):
    http, post = server
    assert post('scene', {'unit': '01.03', 'state': {}})[0] == 200
    assert post('scene', {'unit': 'нет'})[0] == 400
    monkeypatch.setattr(http.service, 'api', lambda op, b: 1 / 0)
    assert post('scene', {'unit': '01.03'})[0] == 500
    log = records(tmp_path)
    assert log[0]['kind'] == 'start'
    calls = [r for r in log if r['kind'] == 'api']
    assert [(r['op'], r['ok']) for r in calls] == [('scene', True), ('scene', False), ('scene', False)]
    assert all(r['ms'] >= 0 for r in calls) and calls[1]['code'] == 'ValueError'
    crash = next(r for r in log if r['kind'] == 'crash')
    assert crash['code'] == 'ZeroDivisionError' and 'msg' not in crash


def test_check_keeps_verdicts_but_not_answers(tmp_path):
    s = Service(tmp_path)
    s.journal.configure('full')
    a = s.api('open', {'unit': '01.03'})['attempt']
    answers = {'0': '12345.6789', '1': '', '2': ''}
    s.api('check', dict(unit='01.03', aid=a['id'], answers=answers, choices=choices.correct('01.03', a['seed'])))
    checks = [r for r in records(tmp_path) if r['kind'] == 'assessment']
    assert [r['outcome'] for r in checks] == ['wrong','skipped','skipped','correct','correct']
    assert '12345' not in json.dumps(records(tmp_path), ensure_ascii=False)


def test_client_batch(tmp_path):
    s = Service(tmp_path)
    epoch = s.journal.configure('full')['epoch']
    kept = s.api('journal', {'tab': uid(), 'epoch':epoch, 'events': [
        {'id':uid(),'kind': 'enter', 'route': '#lesson/01.06'}, {'id':uid(),'kind': 'unknown'}, 'мусор',
        {'id':uid(),'kind': 'error', 'msg': 'x' * 5000}]})['kept']
    assert kept == 2
    log = [r for r in records(tmp_path) if r['src'] == 'client']
    assert [r['kind'] for r in log] == ['enter', 'error'] and 'msg' not in log[1]
    with pytest.raises(ValueError):
        s.api('journal', {'tab': 't1', 'events': 'не список'})
    assert s.api('journal', {'action': 'info'})['bytes'] > 0
    assert '#lesson/01.06' in s.api('journal', {'action': 'export'})['text']


def test_unclosed_sections_and_missing_stop(tmp_path):
    first = Journal(tmp_path)
    epoch = first.configure('full')['epoch']
    first.started()
    events = [{'kind': 'enter', 'route': '#lesson/01.05'}, {'kind': 'leave', 'route': '#lesson/01.05'},
              {'kind': 'enter', 'route': '#lesson/01.06'}, {'kind': 'click', 'control': 'menu'},
              {'kind': 'beat'}, {'kind': 'freeze', 'ms': 4000}]
    first.client(uid(), [dict(e,id=uid()) for e in events], epoch)
    second = Journal(tmp_path)
    second.started()
    found = [r for r in records(tmp_path) if r['kind'] == 'unclosed']
    assert {r['what'] for r in found} == {'server', 'section'}
    section = next(r for r in found if r['what'] == 'section')
    assert section['route'] == '#lesson/01.06' and section['control'] == 'menu' and section['freezes'] == 1
    assert section['beat'] and section['beat'] <= section['last']
    # The same run is not reported twice; a run that ended with a stop record has no problems.
    second.write('stop', why='exit')
    Journal(tmp_path).started()
    assert len([r for r in records(tmp_path) if r['kind'] == 'unclosed']) == 2
    summary = second.summary()
    assert summary['counts']['unclosed'] == 2 and any(p['kind'] == 'freeze' for p in summary['problems'])


def test_old_files_are_removed(tmp_path):
    folder = tmp_path/'logs'
    folder.mkdir()
    old = folder/'journal-20000101.jsonl'
    old.write_text('{}\n', encoding='utf8')
    past = time.time() - 40 * 86400
    os.utime(old, (past, past))
    Journal(tmp_path)
    assert not old.exists()


def test_browser_tab_and_section_are_distinct(server, tmp_path):
    http, post = server
    browser = uid()
    status, result = post('journal', {'tab':browser,'epoch':http.service.journal.state()['epoch'],'events':[
        {'id':uid(),'kind':'tab','view':'tasks','tab':'tasks','note':'private','code':'private'},
        {'id':uid(),'kind':'beat'}, {'id':uid(),'kind':'set','key':'angle','value':64}]})
    assert status == 200 and result['kept'] == 3
    tab = next(r for r in records(tmp_path) if r['kind']=='tab')
    assert tab['tab']==browser and tab['view']=='tasks' and 'private' not in http.service.journal.export()
    post('open',{'unit':'01.06'})
    assert any(r['kind']=='activity' and r['action']=='open' for r in records(tmp_path))


def test_active_day_stays_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr('mlcourse.journal.MAX_BYTES', 1200)
    j=Journal(tmp_path)
    j.configure('full')
    for i in range(60):
        j.write('beat',i=i)
        assert j.size()<=1200
    assert records(tmp_path)[-1]['n']==60
    assert j.summary()['quality']['missing']>0
    assert Journal(tmp_path,read_only=True).export()==j.export()


def test_declared_events_match_ui():
    root=Path(__file__).parents[1]/'mlcourse'/'ui'
    scripts='\n'.join(p.read_text(encoding='utf8') for p in root.glob('*.js'))
    events=set(re.findall(r"\b(?:event|note)\(['\"]([a-z_-]+)['\"]",scripts))
    assert events <= CLIENT_KINDS <= set(FIELDS)
    assert {'study','poe','mini','screen','dataset','toggle','render'} <= events


def test_v2_and_legacy_export_are_safe(tmp_path,monkeypatch,capsys):
    from mlcourse.__main__ import main
    s=Service(tmp_path)
    assert not s.journal.state()['chosen']
    s.api('profile',dict(name='PRIVATE-NAME',email='private@example.org'))
    assert not records(tmp_path)
    state=s.journal.configure('full')
    j=s.journal
    sample=dict(msg='PRIVATE-MESSAGE',target='PRIVATE-LABEL', answer='PRIVATE-ANSWER',
                file=r'C:\PRIVATE-PATH\script.py',stack='PRIVATE-STACK',output='PRIVATE-OUTPUT',
                source='PRIVATE-SOURCE',note='PRIVATE-NOTE',token='PRIVATE-TOKEN',code='PRIVATE-CODE')
    j.write('api',op='scene',unit='PRIVATE-UNIT',**sample)
    j.crash('api scene',RuntimeError('PRIVATE-EXCEPTION'))
    j.client(uid(),[dict(sample,id=uid(),kind='click',route='#cases/PRIVATE-DATA',control='command'),
                    dict(sample,id=uid(),kind='error')],state['epoch'])
    raw=j.path().read_text(encoding='utf8')
    assert 'PRIVATE' not in raw and 'private@' not in raw
    old=j.folder/'journal-v1.jsonl'
    legacy=dict(kind='start',run='123456-abc123',t='2026-01-01T10:00:00.000',n=1,learner='PRIVATE-LEGACY',**sample)
    old.write_bytes(('\n'.join(json.dumps(r) for r in (legacy,legacy,dict(legacy,kind='stop'),dict(legacy,kind='other'))) + '\n{"broken"').encode())
    before=old.read_bytes()
    exported=s.api('journal',dict(action='export'))
    quality=exported['summary']['quality']
    assert quality['duplicates']==quality['conflicts']==quality['broken']==quality['rejected']==1
    assert 'PRIVATE' not in exported['text'] and 'private@' not in exported['text']
    assert all('learner' not in r for r in map(json.loads,exported['text'].splitlines()) if r['v']==1)
    monkeypatch.setattr(sys,'argv',['mlcourse','journal','export','--home',str(tmp_path),'--run',j.run])
    main()
    assert capsys.readouterr().out==s.api('journal',dict(action='export',run=j.run))['text']
    explicit=s.api('journal',dict(action='export',name=True))['text']
    assert 'PRIVATE-NAME' in explicit and 'private@' not in explicit
    imported=tmp_path/'download.jsonl'
    imported.write_text(explicit,encoding='utf8')
    assert j.summary(files=[imported,imported])['total']==exported['summary']['total']
    assert 'PRIVATE-NAME' not in j.export(files=[imported])
    assert old.read_bytes()==before


def test_mode_switch_late_batch_and_period(tmp_path):
    s=Service(tmp_path)
    j=s.journal
    cfg=j.configure('full')
    profile=records(tmp_path)[0]['learner']
    s.api('profile',{'name':'Example'})
    tab=uid()
    event=dict(id=uid(),kind='poe',step_type='predict',unit='01.01',outcome='wrong')
    req=dict(tab=tab,events=[event],epoch=cfg['epoch'])
    assert s.api('journal',req)['kept']==1
    assert s.api('journal',req)['counts']=={'duplicate':1}
    technical=j.configure('technical')
    assert s.api('journal',req)['counts']=={'stale':1}
    assert s.api('journal',dict(req,epoch=technical['epoch']))['counts']=={'disabled':1}
    assert j.write('api',op='hint',ok=True)=='disabled'
    assert j.write('api',op='scene',ok=True)=='saved'
    s.api('reset',{'confirm':'СБРОС'})
    j.write('stop')
    assert records(tmp_path)[-1]['period']==1 and records(tmp_path)[-1]['learner']==profile
    other=Service(tmp_path/'other')
    other.journal.configure('full')
    assert records(tmp_path/'other')[0]['learner']!=profile
    j.configure('off')
    before=records(tmp_path)
    s=Service(tmp_path)
    s.api('open',dict(unit='01.01'))
    assert s.journal.state()['mode']=='off' and records(tmp_path)==before
    s.journal.clear()
    assert not records(tmp_path) and s.store.report()['profile']['name']=='Example'


def test_retry_delivery_and_no_dependencies_on_writes(tmp_path,monkeypatch):
    s=Service(tmp_path)
    j=s.journal
    state=j.configure('full')
    req=dict(tab=uid(),epoch=state['epoch'],events=[dict(kind='enter',route='#home',id=uid())])
    before=j.path().read_bytes()
    real=Path.open
    def denied(path,*args,**kwargs):
        if path==j.path() and args and args[0]=='ab':
            raise PermissionError
        return real(path,*args,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path,'open',denied)
        assert s.api('journal',req)['counts']=={'retry':1}
        assert s.api('open',dict(unit='01.01'))['attempt']['id']>0
        assert j.path().read_bytes()==before and j.errors['write']>=1
    assert s.api('journal',req)['kept']==1
    assert s.api('journal',req)['kept']==0
    assert j.summary()['counts']['enter']==1


def test_attempts_independent_and_assisted(tmp_path):
    s=Service(tmp_path)
    j=s.journal
    j.configure('full')
    a=s.api('open',{'unit':'01.01'})['attempt']
    b=dict(unit='01.01',aid=a['id'])
    assert s.api('review',dict(b,answers={'0':'9'},only=0))['verdict'][0] is False
    s.api('hint',dict(b,stage=0))
    correct=problems.problem('01.01',a['seed'],0)[1]
    s.api('review',dict(b,answers={'0':str(correct)},only=0))
    s.api('check',dict(b,answers={'0':str(correct)}))
    summary=j.summary()
    skill=next(v for k,v in summary['skills'].items() if 'calculation' in k)
    assert skill['graded']==2 and skill['independent']==1 and skill['independent_ok']==0
    assert skill['assisted']==skill['assisted_ok']==1
    assert skill['skipped']==2


def test_legacy_repetition_and_new_attempts():
    sample=dict(v=1,kind='click',control='contents',route='#lesson/01.01',run=uid(),tab=uid())
    events=[dict(sample,at=i*317) for i in range(2290)]
    a=list(collapse(events))
    assert len(a)<=229 and sum(e['count'] for e in a)==2290
    e=dict(kind='assessment',unit='01.01',at=550)
    assert len(list(collapse([*events[:2],e,e,*events[2:]])))==4
    assert len(list(collapse([events[0],dict(events[1],tab=uid())])))==2


def test_teaching_and_python_are_distinct(tmp_path):
    s=Service(tmp_path)
    j=s.journal
    j.configure('full')
    unit='00.03'
    opened=s.api('open',dict(unit=unit))
    request=dict(unit=unit,aid=opened['attempt']['id'])
    def run(item,expression,check=True):
        selected=s.api('prep',dict(request,action='select',item=item))
        req=dict(request,slot=selected['prep']['slot'])
        saved=s.api('save',dict(req,text='def solve(X):\n    return '+expression+'\n',hash=selected['source']['hash']))
        with j.context(dict(action_id=uid(),tab=uid(),request=uid())):
            job=s.api('run',dict(req,hash=saved['hash'],checking=check))
        s.jobs.items[job['id']]['worker'].join(45)
        return s.jobs.items[job['id']]
    try:
        assert run('py_means','X.mean(axis=0)',False)['status']=='ok'
        assert run('py_means','X.mean(axis=0)')['category']=='ok'
        assert run('py_center','X.mean(axis=1)')['category']=='shape'
        selected=s.api('prep',dict(request,action='select',item='py_center'))
        s.api('prep',dict(request,action='hint',item='py_center',slot=selected['prep']['slot']))
        assert run('py_center','X-X.mean(axis=0)')['phase']==3
        assert run('py_center','X-X.mean(axis=0)')['phase']==3
        assert len([r for r in records(tmp_path) if r['kind']=='completion'])==1
        graded=[r for r in records(tmp_path) if r['kind']=='assessment']
        assert [r['category'] for r in graded]==['ok','shape','ok','ok']
        runs={r['job']:r for r in records(tmp_path) if r['kind']=='run'}
        assert len(runs)==5
        assert all(runs[r['job']]['action_id']==r['action_id'] for r in graded)
        assert not any('mean(' in line for line in j.export().splitlines())
        stats=next(v for k,v in j.summary()['skills'].items() if 'python' in k)
        assert stats['graded']==4 and stats['independent']==2 and stats['assisted_ok']==2
    finally:
        s.jobs.close()


def test_v2_midnight_and_empty_directory(tmp_path,monkeypatch):
    from datetime import datetime
    j=Journal(tmp_path)
    assert j.export()=='' and not j.summary()['counts']
    j.configure('full')
    first=datetime(2026,1,1,23,59,59)
    second=datetime(2026,1,2)
    path=j.path
    monkeypatch.setattr(j,'path',lambda:path(first))
    j.write('start')
    monkeypatch.setattr(j,'path',lambda:path(second))
    j.write('stop')
    assert len(j.files())==2
    assert j.summary()['quality']['missing']==0 and not j.summary()['unclosed_runs']


def test_repeated_delivery_both_real_and_duplicate(tmp_path):
    j=Journal(tmp_path)
    epoch=j.configure('full')['epoch']
    sample=dict(kind='mini',item='mini1',outcome='wrong',unit='01.01')
    first=dict(sample,id=uid())
    second=dict(sample,id=uid(),outcome='correct')
    tab=uid()
    assert j.client(tab,[first,first,second],epoch)['counts']=={'saved':2,'duplicate':1}
    assert [r['outcome'] for r in records(tmp_path)]==['wrong','correct']
    assert j.client(tab,[dict(first,id=uid(),unit=['bad'],outcome=42)],epoch)['counts']=={'invalid':1}


def test_old_profile_does_not_enable_a_second_log(tmp_path):
    s=Service(tmp_path)
    (tmp_path/'progress'/'pilot.on').touch()
    with s.store.db() as db:
        db.execute('CREATE TABLE events (created INTEGER, unit TEXT, action TEXT, duration REAL)')
        db.execute("INSERT INTO events VALUES(1,'01.01','PRIVATE-OLD',5)")
    s=Service(tmp_path)
    c=s.api('course',{})
    assert 'pilot' not in c and 'pilot' not in c['journal'] and not c['journal']['chosen']
    a=s.api('open',dict(unit='01.01'))['attempt']
    with pytest.raises(ValueError):
        s.api('activity',dict(unit='01.01',aid=a['id'],action='active',duration=8))
    assert not records(tmp_path)
    s.journal.configure('full')
    s.api('open',dict(unit='01.01'))
    assert 'events' not in s.api('report',{}) and 'PRIVATE-OLD' not in s.journal.export()
    with s.store.db() as db:
        assert [r[0] for r in db.execute('SELECT action FROM events')]==['PRIVATE-OLD']


def test_study_intervals_full_only(tmp_path):
    s=Service(tmp_path)
    j=s.journal
    full=j.configure('full')
    tab=uid()
    def sample(**changes):
        return dict(dict(kind='study',id=uid(),route='#lesson/01.01',unit='01.01',
                         view='theory',ms=1800,answer='PRIVATE-ANSWER'),**changes)
    batch=[sample(),sample(ms=3700),sample(view='tasks',ms=2100),
           sample(unit='P.01',route='#lesson/P.01',view='tasks',ms=500)]
    assert j.client(tab,batch,full['epoch'])['kept']==4
    assert j.client(tab,batch,full['epoch'])['counts']=={'duplicate':4}
    bad=[sample(route='#demo/01.01'),sample(ms=-1),sample(view='demo'),sample(unit='01.02')]
    assert j.client(tab,bad,full['epoch'])['counts']=={'invalid':4}
    assert 'PRIVATE' not in j.export()
    j.write('leave',route='#lesson/01.01',active_ms=9800)
    for mode in ('technical','off'):
        state=j.configure(mode)
        assert j.client(tab,[sample()],state['epoch'])['counts']=={'disabled':1}
    totals=j.summary()
    assert totals['study_ms']=={'01.01':{'theory':5500,'tasks':2100},'P.01':{'tasks':500}}
    assert totals['active_ms']==9800


def test_single_journal_cli(tmp_path,monkeypatch,capsys):
    from mlcourse.__main__ import main
    def run(*args):
        monkeypatch.setattr(sys,'argv',['mlcourse',*args,'--home',str(tmp_path)])
        main()
        return capsys.readouterr().out
    for args in [('pilot','on'),('journal','stop-all')]:
        with pytest.raises(SystemExit) as exc:
            run(*args)
        assert exc.value.code==2
    for mode in ('full','technical','off'):
        assert run('journal',mode).strip()==mode
        state=json.loads(run('journal','state'))
        assert state['mode']==mode and 'pilot' not in state
    assert not (tmp_path/'progress'/'pilot.on').exists()
