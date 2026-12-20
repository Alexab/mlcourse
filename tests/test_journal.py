"""Learner profile and the service journal."""
import json
import os
import threading
import time
import urllib.error
import urllib.request

import pytest

from mlcourse import choices, problems
from mlcourse.journal import Journal
from mlcourse.server import Service, create_server


def records(home):
    return [json.loads(l) for f in sorted((home/'logs').glob('*.jsonl')) for l in f.read_text(encoding='utf8').splitlines()]


@pytest.fixture
def server(tmp_path):
    http = create_server(tmp_path, 0)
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
    assert all(r['ms'] >= 0 for r in calls) and calls[1]['msg'] == 'Неизвестное занятие'
    crash = next(r for r in log if r['kind'] == 'crash')
    assert 'ZeroDivisionError' in crash['msg']


def test_check_keeps_verdicts_but_not_answers(tmp_path):
    s = Service(tmp_path)
    a = s.api('open', {'unit': '01.03'})['attempt']
    answers = {'0': '12345.6789', '1': '', '2': ''}
    s.api('check', dict(unit='01.03', aid=a['id'], answers=answers, choices=choices.correct('01.03', a['seed'])))
    check = next(r for r in records(tmp_path) if r['kind'] == 'check')
    assert check['verdict'] == [False, False, False] and check['choices'] == [True, True]
    assert '12345' not in json.dumps(records(tmp_path), ensure_ascii=False)


def test_client_batch(tmp_path):
    s = Service(tmp_path)
    kept = s.api('journal', {'tab': 't1', 'events': [
        {'kind': 'enter', 'route': '#lesson/01.06'}, {'kind': 'unknown'}, 'мусор',
        {'kind': 'error', 'msg': 'x' * 5000}]})['kept']
    assert kept == 2
    log = [r for r in records(tmp_path) if r['src'] == 'client']
    assert [r['kind'] for r in log] == ['enter', 'error'] and len(log[1]['msg']) == 2000
    with pytest.raises(ValueError):
        s.api('journal', {'tab': 't1', 'events': 'не список'})
    assert s.api('journal', {'action': 'info'})['bytes'] > 0
    assert '#lesson/01.06' in s.api('journal', {'action': 'export'})['text']


def test_unclosed_sections_and_missing_stop(tmp_path):
    first = Journal(tmp_path)
    first.started('0', tmp_path, {})
    first.client('t1', [{'kind': 'enter', 'route': '#lesson/01.05'}, {'kind': 'leave', 'route': '#lesson/01.05'},
                        {'kind': 'enter', 'route': '#lesson/01.06'}, {'kind': 'click', 'target': '5 Обуч.'},
                        {'kind': 'beat'}, {'kind': 'freeze', 'ms': 4000}])
    second = Journal(tmp_path)
    second.started('0', tmp_path, {})
    found = [r for r in records(tmp_path) if r['kind'] == 'unclosed']
    assert {r['what'] for r in found} == {'server', 'section'}
    section = next(r for r in found if r['what'] == 'section')
    assert section['route'] == '#lesson/01.06' and section['action'] == '5 Обуч.' and section['freezes'] == 1
    assert section['beat'] and section['beat'] <= section['last']
    # The same run is not reported twice; a run that ended with a stop record has no problems.
    second.write('stop', why='exit')
    Journal(tmp_path).started('0', tmp_path, {})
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
    status, result = post('journal', {'tab':'browser1','events':[
        {'kind':'tab','view':'tasks','tab':'tasks','note':'private','code':'private'},
        {'kind':'beat'}, {'kind':'set','key':'angle','value':'64'}]})
    assert status == 200 and result['kept'] == 3
    tab = next(r for r in records(tmp_path) if r['kind']=='tab')
    assert tab['tab']=='browser1' and tab['view']=='tasks' and 'private' not in http.service.journal.export()
    post('open',{'unit':'01.06'})
    assert any(r['kind']=='activity' and r['action']=='open' for r in records(tmp_path))


def test_active_day_stays_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr('mlcourse.journal.MAX_BYTES', 1200)
    j=Journal(tmp_path)
    for i in range(60):
        j.write('beat',i=i)
        assert j.size()<=1200
    assert records(tmp_path)[-1]['i']==59
    assert Journal(tmp_path,read_only=True).export()==j.export()
