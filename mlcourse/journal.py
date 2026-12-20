"""Service journal: what the learner did and how the course responded.

Records are JSON Lines in <home>/logs/journal-YYYYMMDD.jsonl. The journal keeps
actions, outcomes, timings and errors. Program text, notes and typed answers are
never written: only their size and the verdicts the course returned.
"""
from __future__ import annotations

import json
import platform
import secrets
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

KEEP_DAYS = 30
MAX_BYTES = 50 * 2**20
CLIENT_KINDS = {'enter', 'leave', 'tab', 'click', 'set', 'beat', 'error', 'api-error', 'katex',
                'freeze', 'longtask', 'burst', 'show', 'hide'}
TEXT_LIMIT = 2000
CLIENT_FIELDS = {'route','at','ms','view','target','key','value','msg','line','col','stack',
                 'file','op','status','last','visible','count','fromView'}


def _clip(value, limit=TEXT_LIMIT):
    if isinstance(value, str):
        return value[:limit]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return str(value)[:limit]


class Journal:
    def __init__(self, home, *, read_only=False):
        self.folder = Path(home) / 'logs'
        self.lock = threading.Lock()
        if read_only:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        self.run = datetime.now().strftime('%H%M%S') + '-' + secrets.token_hex(3)
        self.seq = 0
        self.prune()
        self._day = self.path()
        self._bytes = self.size()

    def path(self, day=None):
        return self.folder / f"journal-{(day or datetime.now()).strftime('%Y%m%d')}.jsonl"

    def files(self):
        return sorted(self.folder.glob('journal-*.jsonl'))

    def write(self, kind, **fields):
        record = {'t': datetime.now().isoformat(timespec='milliseconds'), 'run': self.run,
                  'src': fields.pop('src', 'server'), 'kind': kind}
        record.update({k: v for k, v in fields.items() if v is not None and v != ''})
        try:
            with self.lock:
                self.seq += 1
                record['n'] = self.seq
                line = json.dumps(record, ensure_ascii=False, default=str)
                path = self.path()
                data = (line + '\n').encode('utf8')
                if path != self._day or self._bytes + len(data) > MAX_BYTES:
                    self.prune(reserve=len(data))
                    self._day, self._bytes = path, self.size()
                if len(data) <= MAX_BYTES:
                    with path.open('ab') as stream:
                        self._bytes += stream.write(data)
        except OSError:
            pass  # The journal must never break the course.

    def client(self, tab, events):
        """Store a batch from one browser tab; unknown kinds and long values are cut."""
        if not isinstance(events, list):
            raise ValueError('Журнал: ожидается список событий')
        tab = _clip(str(tab or '?'), 40)
        kept = 0
        for event in events[:300]:
            if not isinstance(event, dict) or not isinstance(event.get('kind'), str) or event['kind'] not in CLIENT_KINDS:
                continue
            fields = {k: _clip(v) for k, v in event.items() if k in CLIENT_FIELDS and isinstance(v, (str, bool, int, float))}
            if 'value' in fields and (event['kind'] != 'set' or not str(fields['value']).replace('.', '', 1).lstrip('-').isdigit()):
                del fields['value']
            self.write(event['kind'], src='client', tab=tab, **fields)
            kept += 1
        return kept

    def crash(self, where, exc=None):
        text = ''.join(traceback.format_exception(*(sys.exc_info() if exc is None else (type(exc), exc, exc.__traceback__))))
        self.write('crash', where=where, msg=text[-8000:])

    def install_hooks(self):
        previous = sys.excepthook

        def hook(kind, value, tb):
            self.write('crash', where='main', msg=''.join(traceback.format_exception(kind, value, tb))[-8000:])
            previous(kind, value, tb)

        def thread_hook(args):
            self.write('crash', where='thread ' + str(args.thread.name if args.thread else '?'),
                       msg=''.join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))[-8000:])

        sys.excepthook = hook
        threading.excepthook = thread_hook

    def started(self, version, home, profile):
        self.write('start', version=version, python=platform.python_version(), os=platform.platform(),
                   home=str(home), learner=profile.get('name'), email=profile.get('email'))
        for problem in self.inspect_previous():
            self.write('unclosed', **problem)

    def prune(self, reserve=0):
        now = time.time()
        files = self.files()
        for f in files:
            try:
                if now - f.stat().st_mtime > KEEP_DAYS * 86400:
                    f.unlink()
            except OSError:
                pass
        files = self.files()
        total = self.size() + reserve
        for oldest in files:
            if total <= MAX_BYTES:
                break
            try:
                size = oldest.stat().st_size
                if oldest == self.path() and size:
                    # Even a busy day retains the newest complete events.
                    with oldest.open('rb') as f:
                        f.seek(max(0, size - MAX_BYTES // 2))
                        if f.tell():
                            f.readline()
                        tail = f.read()
                    tmp = oldest.with_suffix('.tmp')
                    tmp.write_bytes(tail)
                    tmp.replace(oldest)
                    total -= size - len(tail)
                else:
                    oldest.unlink(missing_ok=True)
                    total -= size
            except OSError:
                continue

    def records(self):
        for f in self.files():
            with open(f, encoding='utf8', errors='replace') as stream:
                for line in stream:
                    try:
                        row = json.loads(line)
                        if isinstance(row, dict) and isinstance(row.get('kind'), str):
                            yield row
                    except ValueError:
                        continue

    def size(self):
        total = 0
        for f in self.files():
            try:
                total += f.stat().st_size
            except OSError:
                continue
        return total

    def export(self):
        with self.lock:
            return ''.join(f.read_text(encoding='utf8', errors='replace') for f in self.files())

    @staticmethod
    def open_sections(records):
        """Sections entered without a matching exit, per run and browser tab."""
        state = {}
        for r in records:
            if r.get('src') != 'client' or not isinstance(r.get('tab'), str):
                continue
            key = (r.get('run'), r.get('tab'))
            s = state.setdefault(key, {'route': None, 'since': None, 'last': None, 'action': None, 'freezes': 0})
            s['last'] = r.get('t')
            if r['kind'] == 'enter':
                s['route'], s['since'] = r.get('route'), r.get('t')
            elif r['kind'] == 'leave' and r.get('route') == s['route']:
                s['route'] = None
            elif r['kind'] in ('click', 'set'):
                s['action'] = str(r.get('target') or r.get('key') or '') + (' = ' + str(r['value']) if 'value' in r else '')
            elif r['kind'] in ('freeze', 'longtask'):
                s['freezes'] += 1
        return [dict(run=k[0], tab=k[1], **v) for k, v in state.items() if v['route']]

    def inspect_previous(self):
        """Explain how the previous run ended: missing stop, open sections, freezes."""
        runs, by_run, done = [], {}, set()
        for r in self.records():
            run = r.get('run')
            if r['kind'] == 'inspected':
                done.add(r.get('prev'))
            if run == self.run or not run:
                continue
            if run not in by_run:
                runs.append(run)
                by_run[run] = []
            by_run[run].append(r)
        if not runs:
            return []
        last = runs[-1]
        records = by_run[last]
        if last in done:
            return []
        problems = []
        if not any(r['kind'] == 'stop' for r in records):
            problems.append(dict(what='server', prev=last, last=records[-1].get('t'),
                                 msg='Предыдущий запуск завершился без записи об остановке: сбой, закрытие окна или выключение компьютера.'))
        for s in self.open_sections(records):
            problems.append(dict(what='section', prev=last, tab=s['tab'], route=s['route'], since=s['since'], last=s['last'],
                                 action=s['action'], freezes=s['freezes'],
                                 msg='Вход в раздел без выхода. Последняя запись вкладки — время, после которого страница перестала отвечать или была закрыта без выгрузки.'))
        self.write('inspected', prev=last, problems=len(problems))
        return problems

    def summary(self):
        counts, problems, last_run = {}, [], None
        records = list(self.records())
        for r in records:
            counts[r['kind']] = counts.get(r['kind'], 0) + 1
            if r['kind'] in ('crash', 'error', 'api-error', 'katex', 'freeze', 'longtask', 'unclosed', 'burst') or (r['kind'] == 'api' and not r.get('ok', True)):
                problems.append(r)
            if r['kind'] == 'start':
                last_run = r['run']
        live = self.open_sections([r for r in records if r.get('run') == last_run]) if last_run else []
        return dict(files=[f.name for f in self.files()], bytes=self.size(), counts=counts,
                    problems=problems[-50:], open=live)
