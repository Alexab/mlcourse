from __future__ import annotations

import csv
import hashlib
import json
import re
import tomllib
from pathlib import Path
from functools import lru_cache

from . import problems,transfer
from .experiments import load
from .labs import LABS

BASE = Path(__file__).parent
ROOT = BASE / 'course'
MODELS = load()
SOURCES = tomllib.loads((ROOT/'sources.toml').read_text(encoding='utf8'))
UNITS = {u['id']:u for u in tomllib.loads((ROOT/'catalog.toml').read_text(encoding='utf8'))['unit']}
ROUTES = {
    'Геометрия':'02.01 02.02 03.03 04.01 04.04 07.01 07.02 07.03 07.04',
    'Оптимизация':'01.03 03.01 03.02 03.05 03.07 04.02 04.03 08.03 11.03',
    'Вероятности':'X.11 06.01 06.02 06.03 06.04 03.05 X.04 06.05 06.06',
    'Обобщение':'01.04 02.03 03.07 05.04 X.09 05.05 08.05 X.17 11.04',
    'Инженерные задачи':'01.01 01.02 01.05 03.06 05.01 06.02 06.06 08.05 P.08',
    'Реализация с нуля':'P.02 P.03 P.06 P.07 P.10 P.11 P.12',
}
DETAILS=json.loads((ROOT/'details.json').read_text(encoding='utf8'))
with (ROOT/'slide_review.tsv').open(encoding='utf8',newline='') as stream:
    SLIDE_INDEX={r['slide']:(r['study'],r['topic'],r['visible']=='1',r['unit'])
                 for r in csv.DictReader(stream,delimiter='\t')}
EXAMPLES=tomllib.loads((ROOT/'python.toml').read_text(encoding='utf8'))
GLOSSARY = {}
LESSONS = {}
for path in sorted(ROOT.glob('*.md')):
    if path.name=='glossary.md':
        GLOSSARY.update(line.split(' | ',1) for line in path.read_text(encoding='utf8').splitlines() if ' | ' in line)
        continue
    for part in re.split(r'^## ',path.read_text(encoding='utf8'),flags=re.M)[1:]:
        key,body=part.strip().split('\n',1)
        if key.strip() in LESSONS:raise ValueError(key)
        LESSONS[key.strip()]=body.strip()

LEADS = dict(line.split(' ',1) for line in (ROOT/'orientation.txt').read_text(encoding='utf8').splitlines() if line.strip())

LAB_MAP=['00.03','02.02','03.05','04.05','05.04','06.03','07.02','09.01','07.06','08.02','11.03','11.05']


def model(key):
    return MODELS[LAB_MAP[int(key[2:])-1] if key.startswith('P.') else key]


def revision(key):
    if key in problems.BANK:return problems.version(key)
    if key in LABS:return hashlib.sha256(repr(LABS[key]).encode()).hexdigest()[:12]
    return 'reflection-1'


def questions(key,seed):
    if key not in problems.BANK:return []
    return [problems.problem(key, seed,i)[0] for i in range(3)]


def code(key,seed):
    chapter,number=key.split('.')
    if number in EXAMPLES.get(chapter,{}):return EXAMPLES[chapter][number]
    if key in LABS:return LABS[key]['starter']
    if key in problems.BANK:return problems.starter(key,seed)
    return ('from mllab.experiments import load\n'
            f'model = load()["{key}"]\n'
            '# Измените номер шага или значение параметра.\n'
            'state = model.create()\nstate["t"] = 1\n'
            'print(state["params"])\nprint(model.evaluate(state)["metrics"])\n')


def lesson(key,seed):
    m=model(key)
    unit=UNITS[key]
    body=LESSONS.get(key,'')
    text='\n'.join(l for l in body.splitlines() if not l.startswith(('? ','! ','~ ')))
    def field(prefix):
        return next((l[2:] for l in body.splitlines() if l.startswith(prefix+' ')),'')
    ex=None
    if key in problems.BANK:
        ex=problems.problem(key,seed,0,example=True)[0]
    return dict(**unit,lead=LEADS[key],body=text,details=DETAILS.get(key,[]),predict=field('?'),experiment=field('!'),pitfall=field('~'),
                engine=m.calc.__name__,steps=m.steps,sweep=m.sweep,descending=m.descending,controls=m.controls,editable=m.editable,example=ex,
                tasks=questions(key,seed),bonus=transfer.task(key,seed)[0],lab=LABS.get(key,{}).get('description'))


def validate():
    errors=[]
    for key,u in UNITS.items():
        try:
            model(key)
            if not LEADS.get(key):errors.append(f'{key} · нет введения')
            if key not in LESSONS and key not in LABS:errors.append(f'{key} · нет объяснения')
            if u['route']=='core' and key not in problems.BANK:errors.append(f'{key} · нет проверки')
            for dep in u['requires']:
                if dep not in UNITS:errors.append(f'{key} · неизвестная зависимость {dep}')
        except KeyError:errors.append(f'{key} · нет модели')
    return errors
