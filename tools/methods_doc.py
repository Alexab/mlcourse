"""Regenerate the lesson matrix docs/METHODS.ru.md from the catalog. Run: python -m tools.methods_doc

The introduction of the document is kept; tables are rebuilt from catalog.toml,
reading.json, sources.toml and the lesson texts, so they never drift from the course.
"""
from pathlib import Path

from mlcourse.courseware import UNITS, READING, SOURCES, LESSONS, LEADS

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT/'docs'/'METHODS.ru.md'
MARK = '| Раздел | Занятий |'
NAMES = {'00': 'Python и NumPy', 'X': 'Углубления', 'P': 'Лабораторные работы'}


def hours(m):
    if m <= 90:
        return f'{m} мин'
    return f'{m//60} ч' + (f' {m % 60} мин' if m % 60 else '')


def cell(text):
    return ' '.join(str(text).split()).replace('|', '\\|')


def question(key):
    return next((l[2:] for l in LESSONS.get(key, '').splitlines() if l.startswith('? ')), '')


def source(key):
    ref = READING[key].get('ref')
    s = SOURCES.get('teaching_'+ref) or SOURCES.get(ref)
    return f'[{cell(s["title"])}]({s["url"]})<br>{cell(s.get("change", ""))}' if s else '—'


def group(units):
    t = [sum(READING[k]['timing'][i] for k in units) for i in range(4)]
    return t, sum(UNITS[k]['minutes'] for k in units)


def summary_row(name, units):
    t, total = group(units)
    return f'| {name} | {len(units)} | ' + ' | '.join(map(str, t)) + f' | {hours(total)} |'


def table(units):
    rows = ['| Занятие и опора | Ориентир и его логика | Аннотация | Проверка понимания | Минуты |',
            '|---|---|---|---|---|']
    for k in units:
        u = UNITS[k]
        after = ', '.join(u['requires']) or 'начало курса'
        t = READING[k]['timing']
        rows.append(f'| **{k}** {cell(u["title"])}<br>После {after} | {source(k)} | {cell(LEADS.get(k) or "—")} | '
                    f'{cell(question(k) or "—")} | {" + ".join(map(str, t))} = {u["minutes"]} |')
    return rows


def build():
    head = DOC.read_text(encoding='utf8').split(MARK)[0]
    core = [k for k, u in UNITS.items() if u['route'] == 'core']
    extra = [k for k, u in UNITS.items() if u['route'] == 'extra']
    labs = [k for k, u in UNITS.items() if u['route'] == 'lab']
    lectures = sorted({k[:2] for k in core})
    out = [MARK + ' Чтение | Математика | Иллюстрации и интерактив | Программа и задания | Всего |',
           '|---|---:|---:|---:|---:|---:|---:|',
           summary_row('Основная программа', core), summary_row('Дополнения', extra), summary_row('Лабораторные работы', labs)]
    out += [summary_row(f'Лекция {n}', [k for k in core if k[:2] == n]) for n in lectures]
    for prefix in ('00', 'X'):
        units = [k for k in extra if k.split('.')[0] == prefix]
        if units:
            out.append(summary_row(NAMES[prefix], units))
    out += ['', 'Первые три строки — независимые итоги. Ниже идёт их разбивка. В последней графе каждого занятия — '
            'те же четыре слагаемых в том же порядке. Лекции 09 отдельного модуля нет: её материал вошёл в занятия '
            '01.04, 02.09, 03.13, 03.14, 04.09 и 07.12.', '']
    for n in lectures:
        out += [f'## Лекция {n}', ''] + table([k for k in core if k[:2] == n]) + ['']
    for prefix in ('00', 'X', 'P'):
        units = [k for k in extra + labs if k.split('.')[0] == prefix]
        if units:
            out += [f'## {NAMES[prefix]}', ''] + table(units) + ['']
    return head + '\n'.join(out).rstrip() + '\n'


if __name__ == '__main__':
    DOC.write_text(build(), encoding='utf8', newline='\n')
