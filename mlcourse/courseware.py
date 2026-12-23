from __future__ import annotations

import csv
import hashlib
import json
import re
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib
from pathlib import Path
from functools import lru_cache

from . import problems,transfer,choices,prep
from .experiments import load
from .labs import LABS

BASE = Path(__file__).parent
ROOT = BASE / 'course'
MODELS = load()
SOURCES = tomllib.loads((ROOT/'sources.toml').read_text(encoding='utf8'))
UNITS = {u['id']:u for u in tomllib.loads((ROOT/'catalog.toml').read_text(encoding='utf8'))['unit']}
ROUTES = {
    'Геометрия':'02.01 02.02 03.05 04.01 04.04 07.01 07.02 07.04 07.05',
    'Оптимизация':'01.04 03.01 03.02 03.03 03.04 03.08 03.11 04.02 04.03 08.05 11.03',
    'Вероятности':'06.01 X.11 06.02 06.03 06.04 03.08 X.04 06.06 06.07 06.08 06.09',
    'Обобщение':'01.05 01.06 02.03 03.11 05.06 05.07 05.08 08.07 08.08 11.04',
    'Инженерные задачи':'01.02 01.07 01.08 03.10 05.01 06.02 06.09 08.08 P.08',
    'Реализация с нуля':'P.02 P.03 P.06 P.07 P.10 P.11 P.12',
}
SLIDE_ACTIONS=json.loads((ROOT/'slide_actions.json').read_text(encoding='utf8'))
WARMUPS=json.loads((ROOT/'warmups.json').read_text(encoding='utf8'))
READING=json.loads((ROOT/'reading.json').read_text(encoding='utf8'))
DETAILS=json.loads((ROOT/'details.json').read_text(encoding='utf8'))
WIDGETS=json.loads((ROOT/'widgets.json').read_text(encoding='utf8'))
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

_JS_ESCAPE_RE = re.compile(r'([\\^$.*+?()[\]{}|/])')
_SPECIAL_WORDS = {
    'окно': '(?:окн|окон)[а-яё]*',
    'пень': 'п(?:ень|н[яюеи]|ней|нём|ням|нями|нях)',
    'метка': 'мет(?:ок|к[аиуе]|кой|кою|ками|ках)',
    'разметка': 'размет(?:ок|к[аиуе]|кой|кою|ками|ках)',
    'псевдометка': 'псевдомет(?:ок|к[аиуе]|кой|кою|ками|ках)',
    'выборка': 'выбор(?:ок|к[аиуе]|кой|кою|ками|ках)',
    'утечка': 'утеч(?:ек|к[аиуе]|кой|кою|ками|ках)',
    'ошибка': 'ошиб(?:ок|к[аиуе]|кой|кою|ками|ках)',
    'ошибок': 'ошиб(?:ок|к[аиуе]|кой|кою|ками|ках)',
    'точка': 'точ(?:ек|к[аиуе]|кой|кою|ками|ках)',
    'остаток': 'остат(?:ок|к[ауеи]|ком|ков|кам|ками|ках)',
    'псевдоостаток': 'псевдоостат(?:ок|к[ауеи]|ком|ков|кам|ками|ках)',
    'список': 'спис(?:ок|к[ауеи]|ком|ков|кам|ками|ках)',
    'уровня': 'уров(?:ень|н[яюеи]|нем|ней|ням|нями|нях)',
    'ядро': '(?:ядр[ауеом]?|ядер|ядрам|ядрами|ядрах)',
    'число': '(?:числ[ауеом]?|чисел|числам|числами|числах)',
    'дерева': 'дерев(?:[аоуе]|ом|ья|ьев|ьям|ьями|ьях)',
    'линия': 'лини(?:[ияюей]|ями|ях)',
    'лист': 'лист(?:[ауеы]|ом|ов|ам|ами|ах|ья|ьев|ьям|ьями|ьях)?',
    'шаг': 'шаг(?:[ауеи]|ом|ов|ам|ами|ах)?',
    'риск': 'риск(?:[ауеи]|ом|ов|ам|ами|ах)?',
    'лес': 'лес(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'род': 'род(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'рода': 'род(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'поле': 'пол(?:[еяю]|ем|ей|ям|ями|ях)',
    'канал': 'канал(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'токен': 'токен(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'логит': 'логит(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'норма': 'норм(?:[ауеы]|ой|ою|ам|ами|ах)',
    'нормаль': 'нормал(?:[ьию]|ей|ью|ям|ями|ях)',
    'отступ': 'отступ(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'плотность': 'плотност(?:[ьию]|ей|ью|ям|ями|ях)',
    'смесь': 'смес(?:[ьию]|ей|ью|ям|ями|ях)',
    'учителем': 'учител(?:[ьяюе]|ем|ей|ям|ями|ях)',
    'учителя': 'учител(?:[ьяюе]|ем|ей|ям|ями|ях)',
    'подкреплением': 'подкреплени(?:[еяю]|ем|й|ям|ями|ях)',
    'обучения': 'обучени(?:[еяю]|ем|й|ям|ями|ях)',
    'оценки': 'оцен(?:ок|к[аиуе]|кой|кою|ками|ках)',
    'нейрона': 'нейрон(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'соседа': 'сосед(?:[ауеи]|ом|ей|ям|ями|ях)?',
    'классов': 'класс(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'экспертов': 'эксперт(?:[ауеы]|ом|ов|ам|ами|ах)?',
    'джини': 'джини',
    'минковского': 'минковск(?:ого|ому|им|ом|ий)',
    'парзена': 'парзен[а-яё]*',
    'надарая': 'надара[а-яё]*',
    'ватсон': 'ватсон[а-яё]*',
    'нестерова': 'нестеров[а-яё]*',
    'вороного': 'вороного',
    'грама': 'грама',
    'лапласа': 'лапласа',
    'пирсона': 'пирсона',
    'махаланобиса': 'махаланобис[а-яё]*',
    'уорда': 'уорда',
    'ккт': 'ккт',
    'ммп': 'ммп',
    'мнк': 'мнк',
}


def _js_escape(s):
    return _JS_ESCAPE_RE.sub(r'\\\1', s)


def _word_pattern(w):
    lw = w.lower()
    if lw in ('—', '–', '-'):
        return r'\s*[—–-]\s*'
    if lw in _SPECIAL_WORDS:
        return _SPECIAL_WORDS[lw]
    if '-' in lw and re.search('[а-яё]', lw):
        return '-'.join(_word_pattern(p) for p in lw.split('-'))
    if not re.search('[а-яё]', lw):
        return _js_escape(w)
    if len(lw) <= 3:
        return _js_escape(lw)
    if lw.endswith(('ия', 'ие')):
        return _js_escape(lw[:-1]) + '[а-яё]*'
    if lw.endswith(('ый', 'ий', 'ой', 'ая', 'ое', 'ые', 'ие', 'их', 'ых')):
        return _js_escape(lw[:-2]) + '(?:ый|ий|ой|ая|ое|ые|ие|ого|его|ому|ему|ым|им|ом|ем|ую|юю|ой|ей|ых|их|ыми|ими)'
    if lw.endswith(('ого', 'его')):
        return _js_escape(lw[:-3]) + '(?:ый|ий|ой|ая|ое|ые|ие|ого|его|ому|ему|ым|им|ом|ем|ую|юю|ой|ей|ых|их|ыми|ими)'
    if lw.endswith('ость'):
        return _js_escape(lw[:-1]) + '(?:[ьию]|ей|ью|ям|ями|ях)'
    if lw.endswith(('ть', 'ль')):
        return _js_escape(lw[:-1]) + '(?:[ьию]|ей|ью|ям|ями|ях)'
    if lw.endswith(('ка', 'га', 'ха')):
        return _js_escape(lw[:-1]) + '(?:[аиуе]|ой|ою|ам|ами|ах)'
    if lw.endswith(('а', 'я')):
        return _js_escape(lw[:-1]) + '(?:[аяыиуею]|ой|ей|ою|ею|ам|ям|ами|ями|ах|ях)'
    if lw.endswith(('о', 'е')):
        return _js_escape(lw[:-1]) + '(?:[оеаяуеи]|ом|ем|ам|ям|ами|ями|ах|ях)'
    return _js_escape(lw) + '(?:[ауеыи]|ом|ем|ов|ев|ам|ям|ами|ями|ах|ях)?'


def _build_glossary_forms():
    forms = []
    for term in GLOSSARY:
        tokens = re.split(r'\s+', term.strip())
        parts = []
        for tok in tokens:
            pat = _word_pattern(tok)
            if tok in ('—', '–', '-'):
                if parts and parts[-1] == r'\s+':
                    parts.pop()
                parts.append(pat)
            else:
                if parts and not parts[-1].endswith(r'\s*'):
                    parts.append(r'\s+')
                parts.append(pat)
        forms.append({'term': term, 'pattern': ''.join(parts), 'words': len(tokens), 'length': len(term)})
    forms.sort(key=lambda x: (-x['words'], -x['length'], x['term']))
    return forms


GLOSSARY_FORMS = _build_glossary_forms()

# Only labs with the same calculation as the lesson share an engine.
LAB_MAP={'P.02':'02.02','P.03':'X.04','P.04':'04.05','P.05':'05.06',
         'P.07':'07.02','P.09':'07.09','P.10':'08.03'}


def model(key):
    return MODELS[LAB_MAP.get(key,key)]


def assessment_id(key):
    """Keep mathematical expressions intact, ignore prose spacing and final punctuation."""
    def prose(text):
        return ' '.join(text.split()).rstrip(' .!?…')
    required=[(q.item,q.revision) for q in prep.exercises(key) if q.required]
    if required:
        return hashlib.sha256(repr(required).encode()).hexdigest()[:16]
    parts=[]
    if key in problems.BANK:
        story,items=problems.BANK[key]
        parts.append(('generator-4',key in problems.CODE,prose(story),
                      [(prose(task),expression,extra) for task,expression,hint,*extra in items]))
    if key in choices.BANK:
        parts.append([(prose(question),[(prose(text),ok) for text,ok,why in options])
                      for question,options in choices.BANK[key]])
    if key in LABS:
        lab=LABS[key]
        parts.append((prose(lab['description']),lab['starter'],lab['checks']))
    return hashlib.sha256(repr(parts).encode()).hexdigest()[:16]


# Map the first content fingerprints to already issued attempt revisions.
ISSUED=json.loads((ROOT/'issued.json').read_text(encoding='utf8'))


def revision(key):
    current=assessment_id(key)
    saved=ISSUED.get(key)
    return saved[1] if saved and saved[0]==current else 'assessment-'+current


def questions(key,seed):
    if key not in problems.BANK:return []
    return [problems.problem(key, seed,i)[0] for i in range(3)]


def code(key,seed):
    chapter,number=key.split('.')
    if number in EXAMPLES.get(chapter,{}):return EXAMPLES[chapter][number]
    if key in LABS:
        # The labelled experiment is for local exploration only. The assessed
        # function, its tests and previously issued revisions remain unchanged.
        if key == 'P.09':
            return LABS[key]['starter'].split('if __name__')[0]+'''if __name__ == "__main__":
    P = np.array([[.25,.75],[.50,.50],[.875,.125],[.625,.375]])
    truth = np.array([1,0,0,1])  # используем только для оценки
    for tau in (0, .25, .75):
        labels = np.asarray(solve(P, tau))
        if labels.shape != truth.shape:
            print("Верните из solve по одной метке на каждую строку.")
            break
        accepted = labels != -1
        errors = accepted & (labels != truth)
        print("Порог", tau, "принято", accepted.sum(), "ошибок", errors.sum())
'''
        return LABS[key]['starter']
    if key in problems.CODE:return problems.starter(key,seed)
    if 'code' in READING[key]:return READING[key]['code']
    return problems.starter(key,seed)


def blocks(key,body):
    """Preserve mathematical paragraphs and place diagrams at explicit %%mini directives."""
    info=READING[key]
    result=[]
    def add(kind,content):
        if content:result.append(dict(kind=kind,content=content))
    add('scheme',info.get('scheme'))
    for line in body.splitlines():
        if line.startswith('%%mini '):
            add('figure',line[7:].strip())
            continue
        kind='heading' if line.startswith('### ') else 'formula' if line.startswith('$') else 'text'
        add(kind,line)
    if UNITS[key].get('interactive',True):add('model',info['guide'])
    add('detail',key if key in DETAILS else None)
    add('python',key)
    add('question',key)
    add('summary',info['result'])
    return result


def recall(key,prerequisite):
    """Use a contextual bridge for single dependencies, otherwise keep the complete takeaway."""
    if len(UNITS[key]['requires'])==1 and READING[key].get('recall'):
        return READING[key]['recall']
    return READING[prerequisite]['result']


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
    links=[dict(slide=p,topic=SLIDE_INDEX[p][1],owner=SLIDE_INDEX[p][3],action=v)
           for p,v in SLIDE_ACTIONS.items() if SLIDE_INDEX[p][0]==key]
    return dict(**unit,slideActions=links,lead=LEADS[key],body=text,reading=READING[key],blocks=blocks(key,text),recap=[dict(id=k,body=recall(key,k)) for k in unit['requires']],details=DETAILS.get(key,[]),predict=field('?'),experiment=field('!'),pitfall=field('~'),
                engine=m.calc.__name__,steps=m.steps,sweep=m.sweep,descending=m.descending,controls=m.controls,editable=m.editable,example=ex,warmup=WARMUPS.get(key),
                tasks=questions(key,seed),choices=choices.public(key,seed),bonus=transfer.task(key,seed)[0],lab=LABS.get(key,{}).get('description'))


def validate():
    errors=[]
    for key,u in UNITS.items():
        try:
            model(key)
            if not LEADS.get(key):errors.append(f'{key} · нет введения')
            if key not in LESSONS and key not in LABS:errors.append(f'{key} · нет объяснения')
            if u['route']=='core' and key not in problems.BANK:errors.append(f'{key} · нет проверки')
            if key in LABS:
                topics=u.get('lab_topics',[])
                if not topics or not set(u['requires']).issubset(topics) or len(set(topics))!=len(topics):
                    errors.append(f'{key} · проверьте список тем к лабораторной')
                for target in topics:
                    if target not in UNITS or target in LABS:
                        errors.append(f'{key} · нет занятия по теории {target}')
            for dep in u['requires']:
                if dep not in UNITS:errors.append(f'{key} · неизвестная зависимость {dep}')
        except KeyError:errors.append(f'{key} · нет модели')
        figs=[l[7:].strip() for l in LESSONS.get(key,'').splitlines() if l.startswith('%%mini ')]
        if figs!=READING[key].get('figures',[]):errors.append(f'{key} · рассинхрон %%mini и reading.json[figures]')
        for fid in figs:
            if fid not in WIDGETS['reading']:errors.append(f'{key} · неизвестный виджет {fid}')
    return errors
