"""Read-only inspection of current journals and exported or legacy fragments."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict, deque
from pathlib import Path

from .journal_schema import TIME, RUN, TESTS, fields, integer, is_id

INCIDENTS = {'crash', 'error', 'api-error', 'katex', 'freeze', 'longtask', 'unclosed', 'burst'}


def pseudonym(value):
    return hashlib.sha256(value.encode('utf8')).hexdigest()[:32]


def clean(row):
    """Use the same schema again on read. Old rows never acquire today's profile."""
    if not isinstance(row, dict) or row.get('v', 1) not in (1, 2):
        return
    kind = row.get('kind')
    if not isinstance(kind, str) or not is_id(row.get('t'), TIME):
        return
    if not is_id(row.get('run'), RUN) or not integer(row.get('n')):
        return
    v = row.get('v', 1)
    client = row.get('src') == 'client'
    if v == 1:
        row = dict(row)
        tab = row.get('tab')
        if isinstance(tab, str) and not is_id(tab):
            row['tab'] = pseudonym('tab:' + tab)
        if kind == 'click':
            row.setdefault('control', 'contents' if row.get('target') == 'Разделы занятия' else 'command')
        if kind == 'error' and str(row.get('msg', '')).startswith('ResizeObserver loop'):
            row['code'] = 'ResizeObserver'
        if kind == 'set' and isinstance(row.get('value'), str):
            try:
                row['value'] = float(row['value'])
            except (ValueError, OverflowError):
                return
    data = fields(kind, row, client)
    if data is None:
        return
    data.update(v=v, kind=kind, t=row['t'], run=row['run'], n=row['n'], src='client' if client else 'server')
    if v == 2:
        for key in ('id', 'learner'):
            if is_id(row.get(key)):
                data[key] = row[key]
        if integer(row.get('period')):
            data['period'] = row['period']
    if TESTS['version'](row.get('version')):
        data['version'] = row['version']
    return data


def scan(files, counts, *, run=None, since=None, until=None):
    seen = {}
    seq = {}
    for path in files:
        try:
            with Path(path).open('rb') as stream:
                for line in stream:
                    try:
                        raw = json.loads(line.decode('utf-8-sig'))
                    except (ValueError, RecursionError):
                        counts['broken'] += 1
                        continue
                    if isinstance(raw, dict) and raw.get('kind') in ('export', 'contact'):
                        continue
                    row = clean(raw)
                    if row is None:
                        counts['rejected'] += 1
                        continue
                    if run and row['run'] != run:
                        continue
                    if since and row['t'] < since or until and row['t'][:len(until)] > until:
                        continue
                    scope = (row.get('learner'), row['run'])
                    key = (*scope, row['n'])
                    signature = hashlib.blake2s(json.dumps(row, sort_keys=True).encode(), digest_size=16).digest()
                    if key in seen:
                        counts['duplicates' if seen[key] == signature else 'conflicts'] += 1
                        continue
                    seen[key] = signature
                    seq.setdefault(scope, []).append(row['n'])
                    yield row
        except OSError:
            counts['unreadable'] += 1
    for ns in seq.values():
        counts['missing'] += max(ns) - len(ns) - (min(ns)-1 if since else 0)


def collapse(rows, gap=500):
    """Fold only repeated legacy contents clicks. Never fold outcomes by time."""
    active = None
    for row in rows:
        if active and row['kind'] == 'beat':
            yield row
            continue
        if row.get('control') == 'contents' and row['kind'] == 'click' and row['v'] == 1 and 'at' in row:
            if active and all(row.get(k) == active.get(k) for k in ('run','tab','route')) and 0 <= row['at']-active['end'] <= gap:
                active['count'] += 1
                active['end'] = row['at']
                continue
            if active:
                yield active
            active = dict(row, count=1, end=row['at'])
        else:
            if active:
                yield active
                active = None
            yield row
    if active:
        yield active


def report(rows):
    counts, api, python, incidents = Counter(), Counter(), Counter(), Counter()
    problems, slow = deque(maxlen=50), deque(maxlen=12)
    tabs, stopped, runs = {}, set(), {}
    active_ms = background_ms = legacy = 0
    skills, study_ms = defaultdict(Counter), defaultdict(Counter)
    started, graded, pending, helped, optional, forecasts = set(), set(), set(), set(), set(), {}
    first = last = None
    for row in rows:
        kind, t = row['kind'], row['t']
        legacy += int(row['v'] == 1)
        first = min(first or t, t)
        last = max(last or t, t)
        counts[kind] += 1
        run, tab = row['run'], row.get('tab')
        runs.setdefault(run, t)
        if kind == 'stop':
            stopped.add(run)
        if tab:
            k = run, tab
            if kind == 'enter':
                tabs[k] = dict(tab=tab, run=run, route=row.get('route'), since=t, freezes=0)
            s = tabs.get(k)
            if s:
                s['last'] = t
                if kind == 'leave' and s['route'] == row.get('route'):
                    tabs.pop(k)
                elif kind in ('click', 'toggle', 'set'):
                    s['control'] = row.get('control', 'control')
                elif kind == 'beat':
                    s['beat'] = t
                elif kind in ('freeze', 'longtask'):
                    s['freezes'] += 1
        if kind == 'study':
            study_ms[row['unit']][row['view']] += row['ms']
        if kind == 'leave':
            active_ms += row.get('active_ms', 0)
            background_ms += row.get('background_ms', 0)
        if kind == 'api':
            api['ok' if row.get('ok') else 'error'] += 1
        if kind == 'run':
            python[row.get('status', 'unknown')] += 1
        if kind in ('api', 'render') and row.get('ms', 0) >= 500:
            slow.append(row)
        if kind in INCIDENTS or kind == 'api' and not row.get('ok') or kind == 'run' and row.get('status') != 'ok':
            problems.append(row)
            signature = ' · '.join(str(v) for v in (kind, row.get('unit') or row.get('route'), row.get('op'),
                                    row.get('code') or row.get('status') or row.get('what'), 'print' if row.get('printing') else None) if v)
            incidents[signature] += row.get('count', 1)
        if kind not in ('task_start', 'help', 'assessment', 'transfer', 'mini', 'poe'):
            continue
        skill = row.get('skill') or ('explanation' if row.get('step_type') == 'explain' else
                                     'forecast' if kind in ('poe', 'mini') else 'calculation')
        unit = row.get('unit', '?')
        label = ' · '.join(filter(None,(unit, skill, row.get('dataset'), row.get('revision'))))
        key = (row.get('learner') or run, row.get('period'), label, row.get('item'), row.get('variant') or row.get('visit') or run)
        if kind == 'poe':
            fkey = (run, tab, unit, row.get('visit'))
            if row.get('step_type') == 'predict':
                forecasts[fkey] = forecasts.get(fkey, 0) + 1
            elif forecasts.get(fkey):
                forecasts[fkey] -= 1
        stats = skills[label]
        if row.get('required') is False and key not in optional:
            optional.add(key)
            stats['optional_started'] += 1
        if kind == 'help' or row.get('level', 0):
            if key not in helped:
                stats['helped'] += 1
                helped.add(key)
        if kind == 'help':
            continue
        if kind == 'transfer':
            if row.get('outcome') in ('correct','wrong'):
                stats['transfer'] += 1
                stats['transfer_ok'] += int(row['outcome'] == 'correct')
            continue
        if key not in started:
            started.add(key)
            stats['started'] += 1
            if row.get('required') is not False:
                pending.add(key)
        if kind == 'task_start':
            continue
        outcome = row.get('outcome')
        if outcome not in ('correct','wrong'):
            stats[outcome or 'unknown'] += 1
            continue
        pending.discard(key)
        stats['graded'] += 1
        stats['correct'] += int(outcome == 'correct')
        if outcome == 'wrong' and row.get('category'):
            stats['error_'+row['category']] += 1
        if key not in graded and key not in helped:
            stats['independent'] += 1
            stats['independent_ok'] += int(outcome == 'correct')
        if key in helped:
            stats['assisted'] += 1
            stats['assisted_ok'] += int(outcome == 'correct')
        graded.add(key)
    for k in pending:
        skills[k[2]]['ungraded'] += 1
    return dict(counts=dict(counts), runs=runs, open=list(tabs.values()), unclosed_runs=sorted(set(runs)-stopped),
                api=dict(api), python=dict(python), incidents=dict(incidents), slow=list(slow), problems=list(problems),
                study_ms=dict(study_ms), skills=dict(skills), unexplained=sum(forecasts.values()),
                active_ms=active_ms, background_ms=background_ms,
                first=first, last=last, total=sum(counts.values()), legacy=legacy)
