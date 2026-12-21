"""The lesson standard: tools/content_lint.py checks lessons, metadata and choices."""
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
    key = '01.01'
    task = next(l[2:] for l in content_lint.LESSONS[key].splitlines() if l.startswith('! '))
    monkeypatch.setitem(content_lint.READING, key, dict(guide=task, example='лишний пример'))
    monkeypatch.setitem(content_lint.LEADS, key, 'Как выбрать модель')
    kinds = {c for c, _ in content_lint.check(key)}
    assert {'заголовок', 'повтор задания', 'врезка'} <= kinds
    assert content_lint.questioning('Среди кого считаем долю?')
    assert not content_lint.questioning('Качество классификации')


def test_static_lesson_does_not_require_a_player(monkeypatch):
    key = '01.09'
    assert not content_lint.check(key)
    monkeypatch.setitem(content_lint.UNITS, key, dict(content_lint.UNITS[key], interactive=True))
    assert ('структура', 'нет блока «задание»') in content_lint.check(key)


def test_concepts_cover_all_glossary_terms():
    assert len(content_lint.GLOSSARY) == 212
    assert len(content_lint.SETTINGS['concepts']) == 212
    assert not content_lint.check_concepts_config()


def test_min_core_words_and_time_budget(monkeypatch):
    key = '01.01'
    short = '? Короткий вопрос?\n### Раздел\nМало текста.\n$$y = x$$\n! Проверьте график.\n~ Ловушка.'
    monkeypatch.setitem(content_lint.LESSONS, key, short)
    monkeypatch.setitem(content_lint.DETAILS, key, [])
    kinds = {c for c, _ in content_lint.check(key)}
    assert {'объём', 'бюджет времени'} <= kinds

    bloated = '? Вопрос?\n### Раздел\n' + ('слово ' * 2500) + '\n$$y = x$$\n! Проверьте.\n~ Ловушка.'
    monkeypatch.setitem(content_lint.LESSONS, key, bloated)
    kinds_high = {c for c, _ in content_lint.check(key)}
    assert 'бюджет времени' in kinds_high


def test_extra_and_lab_checks(monkeypatch):
    assert not content_lint.check('00.01')
    assert not content_lint.check('X.01')
    assert not content_lint.check('P.01')

    bad_extra = (
        '? Вопрос?\n### Раздел\nНажмите кнопку в опыте.\n'
        '%% missing-svg-file | Подпись\n'
        'См. 99.99 и формулу $x + рус$\n'
        'Непарный доллар $x\n'
        '$$y = x$$\n! Задание.\n~ Ловушка.'
    )
    monkeypatch.setitem(content_lint.LESSONS, '00.01', bad_extra)
    kinds = {c for c, _ in content_lint.check('00.01')}
    assert {
        'запрещённое слово',
        'слово интерфейса в теории',
        'иллюстрация SVG',
        'ссылка',
        'кириллица в формуле',
        'непарный $ в формуле',
    } <= kinds

    monkeypatch.setitem(content_lint.labs.LABS, 'P.01', dict(
        content_lint.labs.LABS['P.01'],
        description='В опыте проверьте $x + y и 99.99',
    ))
    lab_kinds = {c for c, _ in content_lint.check('P.01')}
    assert {'запрещённое слово', 'непарный $ в формуле', 'ссылка'} <= lab_kinds


def test_empty_and_duplicate_headings(monkeypatch):
    key = '01.02'
    bad = (
        content_lint.LESSONS[key]
        + '\n###   \n### Пустой раздел\n### Повтор\nТекст.\n### Повтор\nЕщё текст.'
    )
    monkeypatch.setitem(content_lint.LESSONS, key, bad)
    errs = [d for c, d in content_lint.check(key) if c == 'заголовок раздела']
    assert any('пустой заголовок' in d for d in errs)
    assert any('пустой раздел' in d for d in errs)
    assert any('дублирующийся заголовок' in d for d in errs)


def test_dag_topological_order(monkeypatch):
    assert not content_lint.check_dag()

    monkeypatch.setitem(content_lint.UNITS, '01.01', dict(content_lint.UNITS['01.01'], requires=['01.02']))
    errs = [d for _, _, d in content_lint.check_dag()]
    assert any('цикл' in d for d in errs)
    assert any('идёт позже' in d for d in errs)

    monkeypatch.setitem(content_lint.UNITS, '01.01', dict(content_lint.UNITS['01.01'], requires=['X.01']))
    errs_route = [d for _, _, d in content_lint.check_dag()]
    assert any('основное занятие зависит' in d for d in errs_route)


def test_cases_sources_and_locked_controls(monkeypatch):
    assert not content_lint.check_cases_and_sources()
    assert not content_lint.check_locked_controls()

    monkeypatch.setitem(content_lint.cases.CASES, 'ai4i', ('AI4I', '01.02 99.99', 'desc'))
    assert any('99.99' in d for _, _, d in content_lint.check_cases_and_sources())

    bad_task = content_lint.LESSONS['11.09'].replace(
        '\n! ',
        '\n! Переключите ячейку на LSTM и измените Вентиль выхода. ',
        1,
    )
    monkeypatch.setitem(content_lint.LESSONS, '11.09', bad_task)
    locked_errs = [c for c, _ in content_lint.check('11.09')]
    assert 'заблокированный контрол в !' in locked_errs


def test_metadata_checks_pass():
    assert not content_lint.check_details()
    assert not content_lint.check_reading()
    assert not content_lint.check_glossary()


def test_choices_validation_and_bias_modes(monkeypatch, tmp_path, capsys):
    # Real choices/*.toml pass with zero issues and zero bias warnings in both modes.
    assert not content_lint.check_choices()
    monkeypatch.setitem(content_lint.SETTINGS, 'choice_bias_mode', 'warn')
    assert not content_lint.check_choices()
    assert 'перекос длины ответов' not in capsys.readouterr().err

    # Synthetic biased choice TOML triggers stderr warning in warn mode and failure in error mode.
    bias_dir = tmp_path / 'bias'
    bias_dir.mkdir()
    (bias_dir / '98.toml').write_text(
        '[[q]]\n'
        'lesson = "01.01"\n'
        'question = "Корректный вопрос без перекоса структуры?"\n'
        'options = [\n'
        '  { text = "Очень длинный правильный вариант ответа для проверки порога", correct = true, why = "Пояснение 1" },\n'
        '  { text = "Короткий 1", why = "Пояснение 2" },\n'
        '  { text = "Короткий 2", why = "Пояснение 3" },\n'
        ']\n',
        encoding='utf8',
    )
    assert not content_lint.check_choices(choices_dir=bias_dir)
    assert 'перекос длины ответов' in capsys.readouterr().err

    monkeypatch.setitem(content_lint.SETTINGS, 'choice_bias_mode', 'error')
    strict_errs = content_lint.check_choices(choices_dir=bias_dir)
    assert any(c == 'перекос длины ответов' for _, c, _ in strict_errs)

    # Synthetic choice TOML catching structural, KaTeX, and length-bias issues.
    struct_dir = tmp_path / 'struct'
    struct_dir.mkdir()
    sample = struct_dir / '99.toml'
    sample.write_text(
        '[[q]]\n'
        'lesson = "01.01"\n'
        'question = "Вопрос с непарным $x?"\n'
        'options = [\n'
        '  { text = "Очень длинный правильный вариант ответа для теста перекоса", correct = true, why = "Пояснение 1" },\n'
        '  { text = "Короткий 1", why = "Пояснение 2" },\n'
        '  { text = "Короткий 2", why = "Пояснение 3" },\n'
        ']\n'
        '[[q]]\n'
        'lesson = "99.99"\n'
        'question = "Нет верного варианта"\n'
        'options = [\n'
        '  { text = "Один", why = "Почему 1" },\n'
        '  { text = "Один", why = "Почему 2" },\n'
        '  { text = "Три", why = "Почему 3" },\n'
        ']\n',
        encoding='utf8',
    )
    syn_errs = content_lint.check_choices(strict=True, choices_dir=struct_dir)
    kinds = {c for _, c, _ in syn_errs}
    assert {
        'вопрос · непарный $ в формуле',
        'ссылка',
        'варианты ответа',
        'перекос длины ответов',
    } <= kinds
