"""Local, opt-out diagnostics. Program state never depends on successful logging."""
from __future__ import annotations

import json
from io import StringIO
import secrets
import sys
import threading
import time
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .journal_analysis import pseudonym, report, scan
from .journal_schema import MODES, allowed, exception_name, fields, integer, is_id
from .state_lock import StateLock

KEEP_DAYS = 30
MAX_BYTES = 50 * 2**20
_context = ContextVar('journal_request', default={})


def uid():
    return secrets.token_hex(16)


class Journal:
    def __init__(self, home, *, read_only=False):
        self.home = Path(home)
        self.folder = self.home / 'logs'
        self.settings = self.home / 'progress' / 'diagnostics.json'
        self.pilot = self.settings.with_name('pilot.on')
        self.lock = threading.RLock()
        self.edit = StateLock(self.settings.with_suffix('.lock'), timeout=1)
        self.read_only = read_only
        self.run = uid()
        self.seq = self._bytes = 0
        self._day = None
        self._seen = set()
        self._attempts = Counter()
        self._checked = {}
        self.errors = Counter()
        self._started = False
        self._service = False
        if not read_only:
            self.prune()

    def _config(self):
        try:
            cfg = json.loads(self.settings.read_text(encoding='utf8'))
            if (isinstance(cfg, dict) and cfg.get('mode') in MODES and is_id(cfg.get('learner'))
                    and is_id(cfg.get('epoch')) and integer(cfg.get('period'))):
                return cfg
        except (ValueError, OSError):
            pass
        # The greeting is preselected to full. Nothing is collected until confirmation.
        return dict(mode='off', epoch=None, period=0)

    def state(self):
        cfg = self._config()
        return dict(mode=cfg['mode'], epoch=cfg['epoch'], chosen=bool(cfg['epoch']),
                    pilot=self.pilot.is_file(), run=self.run, losses=dict(self.errors))

    def configure(self, mode, *, stop_all=False, expected=None, reset=False):
        if mode not in MODES or self.read_only:
            raise ValueError('Неизвестный режим записи')
        with self.lock, self.edit:
            cfg = self._config()
            if expected is not None and expected != cfg['epoch']:
                raise ValueError('Настройки изменились в другой вкладке. Откройте их снова.')
            if reset and not cfg['epoch']:
                return self.state()
            cfg.setdefault('learner', uid())
            if reset:
                cfg['period'] += 1
            else:
                cfg['mode'] = 'off' if stop_all else mode
            cfg['epoch'] = uid()
            tmp = self.settings.with_suffix('.tmp')
            tmp.write_text(json.dumps(cfg), encoding='utf8')
            tmp.replace(self.settings)
            self._seen.clear()
            self._checked.clear()
            if stop_all:
                self.pilot.unlink(missing_ok=True)
            if self._service and cfg['mode'] != 'off' and not self._started:
                self._begin()
            return self.state()

    def new_period(self):
        try:
            state = self.configure('off', reset=True)
            with self.context({'epoch': state['epoch']}):
                self.write('reset')
        except OSError:
            self.errors['write'] += 1

    def clear(self):
        with self.lock:
            self.configure(self._config()['mode'])  # invalidate outstanding batches
            for path in self.files():
                path.unlink(missing_ok=True)
            self._day = None
            self._attempts.clear()
            self.errors.clear()
            self.run, self.seq, self._started = uid(), 0, False
            return self.state()

    def path(self, day=None):
        return self.folder / f"journal-{(day or datetime.now()).strftime('%Y%m%d')}.jsonl"

    def files(self):
        return sorted(self.folder.glob('journal-*.jsonl'))

    @contextmanager
    def context(self, data=None):
        raw = data if isinstance(data, dict) else {}
        ctx = {key: raw[key] for key in ('tab', 'action_id', 'visit', 'request') if is_id(raw.get(key))}
        ctx['epoch'] = raw.get('epoch', self._config()['epoch'])
        token = _context.set(ctx)
        try:
            yield
        finally:
            _context.reset(token)

    def write(self, kind, **metadata):
        return self._append(kind, metadata)

    def _append(self, kind, metadata, *, client=False, event_id=None, epoch=None):
        if self.read_only:
            return 'disabled'
        with self.lock:
            ctx = _context.get()
            cfg = self._config()
            if client and epoch != cfg['epoch'] or not client and ctx.get('epoch', cfg['epoch']) != cfg['epoch']:
                return 'stale'
            clean = fields(kind, metadata if client else {**ctx, **metadata}, client)
            if clean is None:
                return 'invalid'
            if not allowed(cfg['mode'], kind, clean):
                return 'disabled'
            if event_id in self._seen:
                return 'duplicate'
            record = dict(clean, v=2, id=event_id or uid(), run=self.run, learner=cfg['learner'],
                          period=cfg['period'], version=__version__, src='client' if client else 'server',
                          t=datetime.now(timezone.utc).isoformat(timespec='milliseconds'), kind=kind, n=self.seq+1)
            try:
                payload = (json.dumps(record, separators=(',', ':'), allow_nan=False) + '\n').encode()
                if len(payload) > MAX_BYTES:
                    raise OSError('record limit')
                self.folder.mkdir(parents=True, exist_ok=True)
                path = self.path()
                if path != self._day or self._bytes + len(payload) > MAX_BYTES:
                    self.prune(reserve=len(payload))
                    self._day, self._bytes = path, self.size()
                with path.open('ab') as stream:
                    if stream.write(payload) != len(payload):
                        raise OSError('short write')
                self._bytes += len(payload)
                self.seq += 1
                if event_id:
                    self._seen.add(event_id)
                return 'saved'
            except OSError:
                self.errors['write'] += 1
                return 'retry'

    @staticmethod
    def variant(unit, attempt, slot=None):
        return pseudonym(repr((unit, attempt.get('id'), attempt.get('revision'), slot)))

    def learning(self, kind, unit, attempt, *, variant=None, **data):
        if self._config()['mode'] != 'full':
            return
        a = attempt or {}
        # A local work id, never a seed, answer, job path or content hash.
        variant_key = self.variant(unit, a, variant)
        if data.get('skill') == 'python':
            from .prep import TASKS
            exercise = TASKS.get(data.get('item'))
            if exercise:
                data['task_revision'] = exercise.revision
        key = (kind, variant_key, data.get('item'))
        with self.lock:
            status = self.write(kind, unit=unit, revision=a.get('revision'), variant=variant_key,
                                attempt=self._attempts[key]+1, **data)
            if status == 'saved':
                self._attempts[key] += 1
            return status

    def assess(self, unit, attempt, body, verdict, categories, concepts, picked):
        """Only explicit checks count. A final submission can repeat a preview unchanged."""
        if self._config()['mode'] != 'full':
            return
        only = body.get('only')
        for i, correct in enumerate([*verdict, *concepts]):
            if only is not None and i != only:
                continue
            numeric = i < len(verdict)
            index = str(i if numeric else i-len(verdict))
            item = ('number' if numeric else 'choice') + index
            raw = (body.get('answers', {}) if numeric else picked).get(index)
            category = categories[i] if numeric else ('empty' if raw is None else 'method')
            outcome = ('correct' if correct else 'skipped' if category=='empty' else
                       'invalid' if category in ('invalid','code') else 'wrong')
            # Ephemeral equality only. No raw answer, selection, hash or seed leaves this process.
            signature = hash((str(raw), outcome, str(body.get('job')) if numeric and i==2 else None))
            key = (unit, attempt['id'], item)
            if only is None and self._checked.get(key) == signature:
                continue
            status = self.learning('assessment', unit, attempt, item=item,
                                   skill='calculation' if numeric else 'concept',
                                   outcome=outcome, category='correct' if correct else category,
                                   required=not bool(attempt.get('prep')),
                                   level=attempt.get('hints', {}).get(index,0) if numeric else 0)
            if status == 'saved':
                self._checked[key] = signature

    def client(self, tab, events, epoch):
        if not isinstance(events, list):
            raise ValueError('Журнал ожидает список событий')
        statuses = []
        for i, event in enumerate(events):
            ident = event.get('id') if isinstance(event, dict) else None
            if i >= 300 or not is_id(ident) or not is_id(tab):
                status = 'invalid'
            else:
                status = self._append(event.get('kind'), dict(event, tab=tab), client=True, event_id=ident, epoch=epoch)
            statuses.append(dict(id=ident if is_id(ident) else None, status=status))
        counts = Counter(s['status'] for s in statuses)
        return dict(kept=counts['saved'], acknowledgements=statuses, counts=counts, state=self.state())

    def crash(self, where, exc=None):
        stage, _, op = where.partition(' ')
        self.write('crash', stage=stage, op=op, code=exception_name(type(exc or sys.exc_info()[1]).__name__))

    def install_hooks(self):
        previous, thread_previous = sys.excepthook, threading.excepthook

        def hook(kind, value, tb):
            self.crash('main', value)
            previous(kind, value, tb)

        def thread_hook(args):
            self.crash('thread', args.exc_value)
            thread_previous(args)

        sys.excepthook = hook
        threading.excepthook = thread_hook

    def started(self):
        self._service = True
        if self._config()['mode'] != 'off':
            self._begin()

    def _begin(self):
        self._started = True
        with self.context():
            previous = self.inspect_previous()
            self.write('start', platform=sys.platform)
            for problem in previous:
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


    def size(self):
        total = 0
        for f in self.files():
            try:
                total += f.stat().st_size
            except OSError:
                continue
        return total

    def inspect_previous(self):
        learner = self._config().get('learner')
        # Never attribute an old fragment without an ID to the current learner.
        details = report(row for row in scan(self.files(), Counter())
                         if learner and row.get('learner') == learner and row['run'] != self.run)
        if not details['runs']:
            return []
        last = next(reversed(details['runs']))
        issues = []
        if last in details['unclosed_runs']:
            issues.append(dict(what='server', prev=last, last=details['last']))
        issues.extend(dict(s, what='section', prev=last) for s in details['open'] if s['run']==last)
        return issues

    def summary(self, **filters):
        return self.extract(include_text=False, **filters)['summary']

    def export(self, **filters):
        return self.extract(**filters)['text']

    def extract(self, *, files=None, run=None, since=None, until=None, include_text=True, contact=None, delivery=None):
        """One projection for the CLI and the local web app. Never rewrite input files."""
        counts = Counter()
        output = StringIO()
        def append(row):
            output.write(json.dumps(row, ensure_ascii=False, separators=(',', ':'))+'\n')
        def selected():
            for row in scan(self.files() if files is None else files, counts, run=run, since=since, until=until):
                if include_text:
                    append(row)
                yield row
        with self.lock:
            summary = report(selected())
            summary.update(quality=dict(counts), bytes=self.size(), losses=dict(self.errors))
        result = dict(summary=summary)
        if include_text:
            if isinstance(delivery, dict):
                stats = {k:delivery[k] for k in ('confirmed','overflow','rejected','filtered','pending','retried')
                         if integer(delivery.get(k))}
                append(dict(kind='export',v=2,confirmed_tab=delivery.get('tab') if is_id(delivery.get('tab')) else None,
                            delivery=stats,quality=dict(counts),other_tabs='unknown',write_failures=self.errors['write']))
            if contact:
                append(dict(kind='contact', v=2, **{k: contact[k] for k in ('name','email') if contact.get(k)}))
            result['text'] = output.getvalue()
        return result
