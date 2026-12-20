"""The lesson standard: tools/content_lint.py must find nothing in the core lessons."""
from tools import content_lint


def test_core_lessons_pass_content_lint():
    found = content_lint.problems()
    assert not found, '\n'.join(' · '.join(p) for p in found)


def test_lint_catches_violations(monkeypatch):
    key = '03.01'
    original = content_lint.LESSONS[key]
    bad = original.replace('! ', 'Сдвиньте ползунок. ', 1) + '\nВ опыте с бустингом $X^\\ell$ видно всё.'
    monkeypatch.setitem(content_lint.LESSONS, key, bad)
    kinds = {c for c, _ in content_lint.check(key)}
    assert {'структура', 'запрещённое слово', 'слово интерфейса в теории', 'понятие до определения', 'обозначения'} <= kinds


def test_lesson_matrix_document_is_current():
    from tools import methods_doc
    assert methods_doc.DOC.read_text(encoding='utf8') == methods_doc.build(), 'python -m tools.methods_doc'


def test_presentation_guards(monkeypatch):
    key='01.01'
    task=next(l[2:] for l in content_lint.LESSONS[key].splitlines() if l.startswith('! '))
    monkeypatch.setitem(content_lint.READING,key,dict(guide=task,example='лишний пример'))
    monkeypatch.setitem(content_lint.LEADS,key,'Как выбрать модель')
    kinds={c for c,_ in content_lint.check(key)}
    assert {'заголовок','повтор задания','врезка'} <= kinds
    assert content_lint.questioning('Среди кого считаем долю?')
    assert not content_lint.questioning('Качество классификации')


def test_static_lesson_does_not_require_a_player(monkeypatch):
    key='01.09'
    assert not content_lint.check(key)
    monkeypatch.setitem(content_lint.UNITS,key,dict(content_lint.UNITS[key],interactive=True))
    assert ('структура','нет блока «задание»') in content_lint.check(key)
