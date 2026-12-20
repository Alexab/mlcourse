"""Check core lessons against the lesson standard. Run: python -m tools.content_lint

Settings live in mlcourse/course/lint.toml. Each problem is reported as
`lesson · check · detail`; the exit code is 1 when there are problems.
"""
import ast
from difflib import SequenceMatcher
import re
import sys
import tomllib
from pathlib import Path

if __package__ in ('', None):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from mlcourse.courseware import UNITS, LESSONS, LEADS, DETAILS, READING

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = tomllib.loads((ROOT/'mlcourse'/'course'/'lint.toml').read_text(encoding='utf8'))


def core():
    return [k for k, u in UNITS.items() if u['route'] == 'core']


def prose(text):
    """Lesson text without formulas, figure lines and tables."""
    lines = [l for l in text.splitlines() if not l.startswith(('%%', '|', '$$'))]
    return re.sub(r'\$[^$]*\$', ' ', '\n'.join(lines))


def sentences(text):
    return re.split(r'(?<=[.!?])\s+|\n', text)


def sections(text):
    """Yield (heading, line) for every line of the lesson."""
    heading = ''
    for line in text.splitlines():
        if line.startswith('### '):
            heading = line[4:]
        yield heading, line


def check(key):
    s = SETTINGS
    text = LESSONS[key]
    unit = UNITS[key]
    order = core()
    pos = {k: i for i, k in enumerate(order)}
    out = []
    # 1. Structure: question, formula, task, pitfall.
    lines = text.splitlines()
    for mark, name in [('? ', 'вопрос'), ('$$', 'формула'), ('! ', 'задание'), ('~ ', 'ловушка')]:
        if mark == '! ' and not unit.get('interactive', True):
            continue
        if not any(l.startswith(mark) for l in lines):
            out.append(('структура', f'нет блока «{name}»'))
    if not lines[0].startswith('? '):
        out.append(('структура', 'занятие начинается не с вопроса'))
    # 2. Volume.
    words = len(re.findall(r'[А-Яа-яЁёA-Za-z]+', prose(text)))
    lo, hi = s['words_per_minute']
    rate = words/unit['minutes']
    if not lo <= rate <= hi:
        out.append(('объём', f'{words} слов на {unit["minutes"]} мин — {rate:.1f} слова в минуту, норма {lo}–{hi}'))
    # 3. Forbidden words.
    for p in s['forbidden']:
        for m in re.finditer(p, text, re.I):
            out.append(('запрещённое слово', m.group(0)))
    # 4. Interface words outside experiment descriptions.
    iface = re.compile('|'.join(s['interface']), re.I)
    for heading, line in sections(text):
        if line.startswith(('! ', '~ ')) or 'панел' in line.lower():
            continue
        if any(h.lower() in heading.lower() for h in s['experiment_headings']):
            continue
        m = iface.search(line)
        if m:
            out.append(('слово интерфейса в теории', m.group(0)))
    # 5. Concepts used before the lesson that defines them.
    preview = re.compile('|'.join(s['preview']), re.I)
    if key not in s['overview']:
        for pattern, home in s['concepts'].items():
            if home not in pos or pos[key] >= pos[home]:
                continue
            # The opening question may name the methods the lesson leads to.
            for sentence in sentences(prose('\n'.join(l for l in lines if not l.startswith('? ')))):
                m = re.search(pattern, sentence, re.I)
                if m and not preview.search(sentence):
                    out.append(('понятие до определения', f'«{m.group(0)}» вводится в {home}'))
                    break
    # 6. Backward phrasing pointing forward.
    for m in re.finditer(r'(' + '|'.join(s['backward']) + r')\s+(\d\d\.\d\d)', text, re.I):
        ref = m.group(2)
        if ref in pos and pos[ref] > pos[key]:
            out.append(('ссылка вперёд', f'«{m.group(0)}», но {ref} идёт позже'))
    # 7. Every referenced lesson exists.
    for ref in re.findall(r'(?<![\d.,])((?:\d\d|X|P)\.\d\d)(?![\d.]*\d)', prose(text)):
        if ref not in UNITS:
            out.append(('ссылка', f'занятия {ref} нет в каталоге'))
    # 8. KaTeX accepts Cyrillic only inside \\text{…}.
    for m in re.finditer(r'\$\$?([^$]+)\$\$?', text):
        bare = re.sub(r'\\text\w*\{[^{}]*\}', '', m.group(1))
        if re.search('[А-Яа-яЁё]', bare):
            out.append(('кириллица в формуле', m.group(1)[:60]))
    # 9. Notation: sample size is n.
    if key not in s['ell_allowed']:
        for p in s['ell_patterns']:
            m = re.search(p, text)
            if m:
                out.append(('обозначения', f'ℓ как объём выборки: {m.group(0)} (в курсе n)'))
                break
    return out + presentation(key)


QUESTION = re.compile(
    r'^(?:(?:в|на|к|с|от|из|о|для|за|при|по|у|перед|среди)\s+)?'
    r'(?:как(?:о[йем]|ого|ому|ая|ую|ие|их|им|ими|ов[аоы]?)?|что|где|чем|чему|чего|чём|кто|кого|кем|кому|чей|чья|чьё|почему|зачем|когда|'
    r'сколько|откуда|куда|насколько|можно ли|стоит ли|нужно ли|верно ли)\b',re.I)


def questioning(title):
    title=title.strip()
    return title.endswith('?') or bool(QUESTION.match(title))


def presentation(key):
    info=READING[key]
    lines=LESSONS.get(key,'').splitlines()
    titles=[UNITS[key]['title'],LEADS[key]]
    titles.extend(l[4:] for l in lines if l.startswith('### '))
    titles.extend(d['title'] for d in DETAILS.get(key,[]))
    out=[('заголовок',t) for t in titles if questioning(t)]
    if any(l.startswith('? ') for l in lines) and not info.get('answer','').strip():
        out.append(('структура','нет ответа для самопроверки'))
    if UNITS[key]['route']=='core' and not info.get('practice','').strip():
        out.append(('структура','нет цели практики'))
    if 'example' in info:
        out.append(('врезка','лишнее поле example в reading.json'))
    if UNITS[key].get('interactive',True):
        guide=info.get('guide','')
        task=next((l[2:] for l in lines if l.startswith('! ')),'')
        if not guide.strip():
            out.append(('структура','нет пояснения к интерактиву'))
        if guide and task:
            norm=lambda s:' '.join(s.casefold().split())
            similarity=SequenceMatcher(None,norm(guide),norm(task),autojunk=False).ratio()
            if similarity>.45:
                out.append(('повтор задания',f'сходство с пояснением {similarity:.1%}'))
    return out


def scene_titles():
    """Check all literal branches without running heavy calculations during lint."""
    for path in sorted((ROOT/'mlcourse/experiments').glob('*.py')):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf8'))):
            if isinstance(node,ast.Call) and getattr(node.func,'id',None)=='scene' and node.args:
                for part in ast.walk(node.args[0]):
                    if isinstance(part,ast.Constant) and isinstance(part.value,str):
                        yield f'{path.name}:{part.lineno}',part.value
    widgets=(ROOT/'mlcourse/ui/reading.js').read_text(encoding='utf8')
    for name,title in re.findall(r"^\s*(\w+):\['([^']+)'",widgets,re.M):
        yield 'reading.js/'+name,title


def problems():
    out=[(k,c,d) for k,u in UNITS.items()
         for c,d in (check(k) if u['route']=='core' else presentation(k))]
    out.extend((where,'заголовок сцены',t) for where,t in scene_titles() if questioning(t))
    return out


def main():
    found = problems()
    for k, c, d in found:
        print(f'{k} · {c} · {d}')
    print(f'{len(found)} замечаний по курсу из {len(UNITS)} занятий')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
