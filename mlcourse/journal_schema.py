"""Versioned, positive-list schema for the local JSON Lines journal.

This module deliberately does not import the course, learner profile or UI.
The same field filters apply to disk writes, the v1 adapter and both exports.
"""
from __future__ import annotations

import math
import re

MODES = ('full', 'technical', 'off')
LEARNING = set('study task_start help assessment completion diagnostic poe mini transfer activity check'.split())
CLIENT_KINDS = set('enter leave screen tab click toggle set beat error api-error katex freeze longtask burst show hide '
                   'render print dataset help task_start poe mini study'.split())
OPS = set('course profile scene diagnostic report reset storage open new stop-active stop draft run save job '
          'review hint transfer check pin reflection remember source folder demo forecast prep '
          'case case_check update update-page shutdown'.split())
PRIVATE_OPS = set('hint diagnostic review transfer check reflection forecast case_check prep'.split())
SECTIONS = set('home map labs cases history demo help chapter lesson'.split())
STATUS = set('ok error cancelled timeout running skipped'.split())
OUTCOME = set('correct wrong technical skipped invalid'.split())
CATEGORY = set('ok correct wrong empty invalid precision sign method code syntax type shape value runtime '
               'technical cancelled timeout environment assertion unknown storage missing dirty format data'.split())
ERRORS = set('ResizeObserver TypeError NameError SyntaxError IndentationError TabError ModuleNotFoundError '
             'ImportError ZeroDivisionError FloatingPointError ValueError IndexError KeyError AttributeError '
             'MemoryError RuntimeError AssertionError TimeoutError OverflowError OSError FileNotFoundError '
             'PermissionError ReferenceError RangeError AbortError UnhandledRejection Error Unknown'.split())
# Parameter identifiers in the shipped controls. Do not copy arbitrary form keys.
PARAMETERS = set("""C I0 M a act adapt alpha angle b b0 batch bias blocks bn boot c cminus compare convert
cost count cplus criterion cross d data degree delta depth digit drop dup edge eps eps2 epsilon eta f
f_cross f_x1sq f_x2sq features final flip form frac front gamma goal h hi hops initial k kind labels
lam leak left limit line lo m method miss mix mode mu mul n n1 n2 neg neuron noise obs order out
outlier outliers output p p1 p2 part penalty pixel poly pool prior q radius rank rate reset rho ridge
right root sample scale schedule search shape shift sigma slope source speed start step stop strength
stride subgroup target task tau theta thr total train trim truth u v value view w w0 w1 w2 width window
x1 x2 xor y""".split())
WIDGETS = set("""menu lesson contents link details command model predict control zoom show run stop check
editor save practice theory code print help history settings comparison dataset next previous player""".split())
SKILLS = set('python probability linalg calculation concept explanation transfer forecast lab comparison'.split())
TASKS = set('py_read py_interval py_ratio py_lengths py_lines py_zip py_means py_center py_pairs py_columns py_order py_ids'.split())
DATASETS = set('ai4i robot2 robot4 robot24 meter iot'.split())
UNITS = r'(?:0[0-9]|11|P|X)\.[0-9]{2}'
ROUTE = rf'#(?:home|map|labs|history|demo|help|cases(?:/(?:{"|".join(sorted(DATASETS))}))?|chapter/(?:[0-9]{{2}}|P|X)|(?:lesson|demo)/{UNITS}(?:/[0-9]{{1,2}})?(?:/s[0-9]{{2}}-[0-9]{{1,3}})?)'
UID = r'[0-9a-f]{32}'
TIME = r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)?'
RUN = r'(?:[0-9]{6}-[a-f0-9]{6}|[a-f0-9]{32})'


def is_id(value, pattern=UID):
    return isinstance(value, str) and len(value) < 100 and re.fullmatch(pattern, value) is not None


def number(n, hi=86_400_000, low=0):
    return type(n) in (float, int) and low <= n <= hi and math.isfinite(n)


def integer(n, hi=2**53-1):
    return type(n) is int and 0 <= n <= hi


def enum(*values):
    return lambda x: isinstance(x, str) and x in values


def exception_name(value):
    return value if isinstance(value, str) and value in ERRORS else 'Unknown'


TESTS = {
    'unit': lambda x: is_id(x, UNITS) or x in ('diagnostic','cases'), 'route': lambda x: is_id(x, ROUTE),
    'op': enum(*OPS), 'code': enum(*ERRORS), 'status': enum(*STATUS),
    'input': enum('keyboard', 'pointer', 'other'), 'control': enum(*WIDGETS),
    'view': enum('tasks', 'theory', 'code', 'task', 'demo'), 'menu': enum(*SECTIONS),
    'dataset': enum(*DATASETS), 'key': enum(*PARAMETERS), 'value': lambda x: number(x, 1e9, -1e9),
    'source': enum('link', 'direct', 'back', 'search', 'route', 'menu', 'lesson', 'history'),
    'outcome': enum(*OUTCOME), 'category': enum(*CATEGORY), 'skill': enum(*SKILLS),
    'item': lambda x: is_id(x, r'(?:(?:number|choice|mini|task|question)[0-9]{1,3}|quiz|summary|forecast|transfer|lab|case|explain)') or
                      (isinstance(x, str) and x in TASKS),
    'revision': lambda x: is_id(x, r'[0-9a-f]{12}(?:-[0-9a-f]{12})?'),
    'task_revision': lambda x: is_id(x, r'[0-9a-f]{16}'),
    'level': lambda x: integer(x, 10), 'phase': lambda x: integer(x, 3),
    'what': enum('section', 'server'), 'stage': enum('main', 'thread', 'serve', 'api', 'render', 'execution', 'write'),
    'step': lambda x: integer(x, 100000), 'ms': number, 'duration': lambda x: number(x, 86400),
    'at': integer, 'end': integer, 'seq': integer, 'attempt': integer, 'count': integer,
    'score': integer, 'total': integer, 'recommended': lambda x: is_id(x, UNITS),
    'version': lambda x: is_id(x, r'[0-9]{1,4}(?:\.[0-9]{1,4}){1,4}(?:(?:\.dev|rc)[0-9]+)?'),
    'platform': enum('win32', 'linux', 'darwin'), 'why': enum('exit', 'update', 'shutdown', 'cancelled'),
    'prev': lambda x: is_id(x, RUN), 'last': lambda x: is_id(x, TIME), 'beat': lambda x: is_id(x, TIME),
    'http': lambda x: integer(x, 599) and x >= 100,
    'fromView': enum('tasks', 'theory', 'code', 'task', 'demo'),
    'active_ms': number, 'background_ms': number, 'freezes': integer,
    'step_type': enum('predict', 'explain'), 'visit': is_id, 'job': is_id, 'variant': is_id,
    'action_id': is_id, 'request': is_id, 'tab': is_id,
    'action': enum('open', 'new', 'view', 'active', 'hint', 'prediction', 'pass', 'run', 'check'),
    **{k: lambda x: type(x) is bool for k in ('printing', 'visible', 'ok', 'checking', 'opened',
                                             'first_open', 'repeat', 'required', 'demo', 'shown')},
}

FIELDS = {
    'start': 'platform', 'stop': 'why', 'reset': '', 'profile': '',
    'inspected': 'prev count', 'unclosed': 'prev what route last beat freezes control',
    'api': 'op ok ms code http job', 'api-error': 'op code http',
    'run': 'job status code duration checking', 'crash': 'stage code op',
    'enter': 'route source', 'leave': 'route ms active_ms background_ms', 'tab': 'view fromView ms',
    'screen': 'menu view source demo dataset', 'dataset': 'dataset',
    'click': 'input control repeat count end', 'toggle': 'control opened first_open input repeat count end',
    'set': 'key value', 'beat': 'visible', 'error': 'code count end', 'katex': 'stage',
    'longtask': 'ms printing control', 'freeze': 'ms printing control', 'burst': 'op count',
    'hide': '', 'show': '', 'print': 'opened ms', 'render': 'step ms shown',
    'study': 'view ms', 'activity': 'action duration', 'diagnostic': 'score total recommended', 'check': 'phase',
    'poe': 'step_type outcome', 'mini': 'item outcome', 'completion': 'phase outcome job revision variant',
    'assessment': 'item skill revision task_revision variant attempt required level job category outcome dataset',
    'transfer': 'item skill revision variant attempt level outcome',
    'task_start': 'item skill revision task_revision variant required', 'help': 'item skill revision task_revision variant level required',
}
COMMON = 'unit tab visit action_id request'
REQUIRED = {'study': {'unit','view','ms'}, 'poe': {'step_type','outcome','unit'}, 'mini': {'unit','outcome'},
            'assessment': {'unit','outcome','item','skill'}, 'enter': {'route'}, 'leave': {'route'},
            'click': {'control'}, 'toggle': {'control','opened'}, 'set': {'key','value'},
            'help': {'item','unit'}, 'task_start': {'item','unit'}, 'dataset': {'dataset'}}


def fields(kind, row, client=False):
    """Only copy explicitly typed, bounded fields for this particular event."""
    if not isinstance(kind, str) or kind not in FIELDS or (client and kind not in CLIENT_KINDS):
        return None
    allowed = (COMMON + ' ' + FIELDS[kind] + (' route at seq' if client else '')).split()
    data = {k: row[k] for k in allowed if k in row and TESTS[k](row[k])}
    if not REQUIRED.get(kind, set()).issubset(data):
        return None
    if kind == 'study' and (not is_id(data['unit'], UNITS) or data['view'] not in ('theory', 'tasks')
                            or not integer(data['ms'], 86_400_000) or not data['ms']
                            or not data.get('route', '').startswith('#lesson/' + data['unit'])):
        return None
    return data


def allowed(mode, kind, row):
    if mode == 'full':
        return True
    if mode != 'technical' or kind in LEARNING:
        return False
    if row.get('op') in PRIVATE_OPS:
        return False
    return True
