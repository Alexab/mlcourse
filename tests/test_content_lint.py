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
