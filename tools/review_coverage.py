"""Rebuild the editorial queue from the real catalog and check the edited examples."""
import ast
from collections import Counter
import contextlib
import csv
import io
from pathlib import Path
import re
from mlcourse.courseware import UNITS, READING, WARMUPS, lesson, revision
from mlcourse import choices, labs, lab_reports, prep


def check_sample(k):
    sample=WARMUPS.get(k) or READING[k]
    stream=io.StringIO()
    with contextlib.redirect_stdout(stream):
        exec(sample['code'],{})
    actual=stream.getvalue().strip()
    if 'output' in sample:
        assert actual==sample['output'].strip(), (k,actual)
    if k=='01.01':
        assert [float(line.split()[-1]) for line in actual.splitlines()]==[154/400,42/400,round(154/42,2)]
    if k=='01.03':assert int(actual)==1
    if k=='01.08':assert float(actual)==1


def collect():
    rows=[]
    counts=Counter()
    for k, unit in UNITS.items():
        u=lesson(k,0)
        rd=READING[k]
        scheme=bool(rd.get('scheme'))
        if scheme:assert rd.get('schemeQuestion','').endswith('?'), k
        if k in labs.LABS:assert k in lab_reports.SCHEMAS
        tasks=prep.exercises(k)
        if tasks:assert len(tasks)==3 and sum(q.required for q in tasks)==2
        if rd.get('bridge'):check_sample(k)
        recaps=u['recap']
        assert all(r['body'].strip() and r['id'] in UNITS for r in recaps)
        formulas=re.findall(r'\$+([^$\n]+)\$+', u['body'])
        longest=max(map(len,formulas),default=0)
        calls=set()
        for code in (rd.get('code',''),WARMUPS.get(k,{}).get('code','')):
            for n in ast.walk(ast.parse(code)):
                if isinstance(n,ast.Call):calls.add(ast.unparse(n.func))
        checks=[]
        if scheme:checks.append('вопрос к схеме')
        if recaps and not rd.get('recall'):checks.append('связь с предыдущей темой')
        if u['experiment'].count('. ')>=2:checks.append('последовательность действий')
        if longest>=90:checks.append('длина формул')
        if calls:checks.append('знакомство с функциями Python')
        group='00' if tasks else unit['route']
        counts[group]+=1
        rows.append((k,group,revision(k),len(checks),', '.join(checks),longest,
                     ', '.join(sorted(calls)),sum(len(x[1]) for x in choices.BANK.get(k,[]))))
    return counts,rows


if __name__=='__main__':
    counts,rows=collect()
    target=Path('artifacts/review6/coverage.csv')
    target.parent.mkdir(exist_ok=True,parents=True)
    with target.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(['Занятие','Маршрут','Редакция','Признаков','Что проверить','Длина формулы','Вызовы','Пояснения'])
        writer.writerows(sorted(rows,key=lambda x:-x[3]))
    print(dict(counts),len(rows),'lessons,',sum(x[-1] for x in rows),'explanations',target)
