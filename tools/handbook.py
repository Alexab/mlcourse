"""Assemble the printable instructor's cards from the same lesson sources."""
from pathlib import Path
from itertools import groupby

from mlcourse.courseware import UNITS, lesson
from mlcourse.transfer import KEYS


def positions(labels):
    out=[]
    for number,items in groupby(labels,lambda x:x.split('/')[0]):
        ids=sorted({int(s.split('/')[1]) for s in items})
        seq=[]
        for _,chunk in groupby(enumerate(ids),lambda pair:pair[1]-pair[0]):
            v=[z[1] for z in chunk]
            seq.append(str(v[0]) if len(v)==1 else f'{v[0]}–{v[-1]}')
        out.append(f'{number} · '+', '.join(seq))
    return ' / '.join(out)


def handbook():
    cards=['# Карточки преподавателя · основная программа',
           'Каждая карточка рассчитана на 3–7 минут. Выберите номер в разделе «Демонстрация». Дайте аудитории сначала сделать прогноз, затем проведите эксперимент, откройте объяснение и сверьте ответ на дополнительном примере. Для повторного показа сохраните JSON эксперимента и загрузите его кнопкой «Воспроизвести».',
           'Позиции указывают на место в презентации для проверки тематического охвата. Материалы для занятия находятся в самом приложении. Номера обозначают разделы курса, а не файлы, которые требуется открыть.',
           'Числовые иллюстрации ниже относятся к отдельному демонстрационному примеру. Они не зависят от студенческих вариантов.']
    for k,item in UNITS.items():
        if item['route']!='core':continue
        u=lesson(k,0)
        ex=u['example']
        cards.extend([f"## {k} · {u['title']}",
            f"Лекция и позиции по матрице — {positions(u['slides'])}. Рекомендуется вспомнить {', '.join(u['requires']) or 'базовую работу с таблицами'}.",
            '**Вопрос до эксперимента**\n\n'+u['predict'],
            '**Действие и цель показа**\n\n'+u['experiment'],
            '**Математический разбор**\n\n'+u['body'].replace('\n','\n\n'),
            *(f"**{d['title']}**\n\n"+d['body'].replace('\n','\n\n')+
              f"\n\n**Проверьте себя**\n\n{d['question']}\n\n{d['answer']}" for d in u['details']),
            '**Проверочный пример для доски**\n\n'+ex['story']+' '+ex['question']+
            '\n\n'+ex['reason']+' Ответ '+ex['answer']+'.\n\n'+'~~~python\n'+ex['code']+'~~~',
            '**Граница применимости или типичная ошибка**\n\n'+u['pitfall'],
            '**Усложнение**\n\n'+(u['bonus']['prompt'] if k in KEYS and not u['bonus'].get('options')
            else u['tasks'][2]['story']+' '+u['tasks'][2]['question'])])
    Path('docs/DEMONSTRATIONS.md').write_text('\n\n'.join(cards)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':handbook()
