"""Check lessons and course metadata against the course standard. Run: python -m tools.content_lint

Settings live in mlcourse/course/lint.toml. Each problem is reported as
`lesson · check · detail`; the exit code is 1 when there are problems.
"""
import ast
from difflib import SequenceMatcher
from pathlib import Path
import re
import sys
try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib
import xml.etree.ElementTree as ET

if __package__ in ('', None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mlcourse import cases, labs
from mlcourse.courseware import DETAILS, GLOSSARY, LEADS, LESSONS, READING, SOURCES, UNITS, model

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = tomllib.loads((ROOT / 'mlcourse' / 'course' / 'lint.toml').read_text(encoding='utf8'))
FIG_DIR = ROOT / 'mlcourse' / 'ui' / 'fig'
CHOICES_DIR = ROOT / 'mlcourse' / 'course' / 'choices'
APP_JS = ROOT / 'mlcourse' / 'ui' / 'app.js'

LESSON_REF_RE = re.compile(r'(?<![\d.,])((?:\d\d|X|P)\.\d\d)(?![\d.]*\d)')
WORD_RE = re.compile(r'[А-Яа-яЁёA-Za-z]+')
FORMULA_RE = re.compile(r'\$\$[^$\n]+\$\$|\$[^$\n]+\$')
TEXT_CMD_RE = re.compile(r'\\text\w*\{(?:[^{}]|\{[^{}]*\})*\}')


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


def word_count(text):
    return len(WORD_RE.findall(text))


def formula_count(text):
    return len(FORMULA_RE.findall(text))


def ancestors_map():
    """Return {unit_id: set_of_transitive_prerequisites} safely even if a cycle exists."""
    cache = {}

    def walk(node, visiting):
        if node in cache:
            return cache[node]
        seen = set()
        for dep in UNITS.get(node, {}).get('requires', []):
            if dep in UNITS and dep not in visiting:
                seen.add(dep)
                seen.update(walk(dep, visiting | {dep}))
        if not visiting:
            cache[node] = frozenset(seen)
        return seen

    for k in UNITS:
        walk(k, {k})
    return cache


def load_locked():
    """Parse `const locked = { ... }` map from mlcourse/ui/app.js."""
    js = APP_JS.read_text(encoding='utf8')
    m = re.search(r'const\s+locked\s*=\s*\{([^}]+)\}', js)
    if not m:
        return {}
    locked = {}
    for unit_id, raw_keys in re.findall(r"'([^']+)'\s*:\s*\[([^\]]*)\]", m.group(1)):
        keys = [item.strip().strip("'\"") for item in raw_keys.split(',') if item.strip()]
        locked[unit_id] = keys
    return locked


def check_katex(text):
    """Verify $ parity and that Cyrillic inside formulas only appears inside \\text{...}."""
    out = []
    for line in text.splitlines():
        if line.startswith('@@'):
            continue
        if line.startswith('$$'):
            body = line[2:-2] if line.endswith('$$') and len(line) > 2 else line[2:]
            if '$' in body:
                out.append(('формула KaTeX', f'лишний $ в блочной формуле: {line[:60]}'))
            bare = TEXT_CMD_RE.sub('', body)
            if re.search('[А-Яа-яЁё]', bare):
                out.append(('кириллица в формуле', body[:60]))
            continue
        stripped = line.replace(r'\$', '')
        if stripped.count('$') % 2 != 0:
            out.append(('непарный $ в формуле', line[:60]))
            continue
        for m in re.finditer(r'\$([^$\n]*)\$', stripped):
            bare = TEXT_CMD_RE.sub('', m.group(1))
            if re.search('[А-Яа-яЁё]', bare):
                out.append(('кириллица в формуле', m.group(1)[:60]))
    return out


def check_svgs(text):
    """Verify every `%% <name> | <caption>` references an existing, valid-XML SVG."""
    out = []
    for line in text.splitlines():
        if not line.startswith('%% '):
            continue
        name = line[3:].split(' | ', 1)[0].strip()
        if not name:
            out.append(('иллюстрация SVG', 'пустое имя файла после %%'))
            continue
        svg_path = FIG_DIR / f'{name}.svg'
        if not svg_path.exists():
            out.append(('иллюстрация SVG', f'файл mlcourse/ui/fig/{name}.svg не найден'))
            continue
        try:
            ET.fromstring(svg_path.read_text(encoding='utf8'))
        except ET.ParseError as exc:
            out.append(('иллюстрация SVG', f'невалидный XML в {name}.svg: {exc}'))
    return out


def check_headings(text):
    """Verify no empty ### heading, empty ### section body, or duplicate ### heading."""
    out = []
    lines = text.splitlines()
    seen = set()
    for i, line in enumerate(lines):
        if not line.startswith('### '):
            continue
        title = line[4:].strip()
        if not title:
            out.append(('заголовок раздела', 'пустой заголовок ###'))
            continue
        norm = title.casefold()
        if norm in seen:
            out.append(('заголовок раздела', f'дублирующийся заголовок «{title}»'))
        seen.add(norm)
        has_body = False
        for nxt in lines[i + 1:]:
            if nxt.startswith(('### ', '! ', '~ ', '? ')):
                break
            if nxt.strip():
                has_body = True
                break
        if not has_body:
            out.append(('заголовок раздела', f'пустой раздел «{title}»'))
    return out


def check_forbidden(text, s):
    out = []
    for p in s['forbidden']:
        for m in re.finditer(p, text, re.I):
            out.append(('запрещённое слово', m.group(0)))
    return out


def check_interface(text, s):
    out = []
    iface = re.compile('|'.join(s['interface']), re.I)
    for heading, line in sections(text):
        if line.startswith(('! ', '~ ')) or 'панел' in line.lower():
            continue
        if any(h.lower() in heading.lower() for h in s['experiment_headings']):
            continue
        m = iface.search(line)
        if m:
            out.append(('слово интерфейса в теории', m.group(0)))
    return out


def check_references(key, text, pos, anc, s):
    out = []
    route = UNITS[key]['route']
    anchor_pos = max((pos[a] for a in anc.get(key, ()) if a in pos), default=-1)
    for m in re.finditer(r'(' + '|'.join(s['backward']) + r')\s+((?:\d\d|X|P)\.\d\d)', text, re.I):
        ref = m.group(2)
        if ref not in UNITS:
            continue
        if route == 'core' and UNITS[ref]['route'] == 'core':
            if pos[ref] > pos[key]:
                out.append(('ссылка вперёд', f'«{m.group(0)}», но {ref} идёт позже'))
        elif UNITS[ref]['route'] == 'lab' and route == 'core':
            if not any(dep in pos and pos[dep] <= pos[key] for dep in UNITS[ref]['requires']):
                out.append(('ссылка вперёд', f'«{m.group(0)}», но {ref} относится к более поздней теме'))
        elif ref != key and ref not in anc.get(key, ()):
            if ref not in pos or pos[ref] > anchor_pos:
                out.append(('ссылка вперёд', f'«{m.group(0)}», но {ref} не предшествует {key}'))
    for ref in LESSON_REF_RE.findall(prose(text)):
        if ref not in UNITS:
            out.append(('ссылка', f'занятия {ref} нет в каталоге'))
    return out


def check_locked_task(key, text, locked_map):
    out = []
    locked_keys = locked_map.get(key)
    if not locked_keys:
        return out
    task = next((l[2:] for l in text.splitlines() if l.startswith('! ')), '')
    if not task:
        return out
    try:
        mod = model(key)
    except KeyError:
        return out
    for ck in locked_keys:
        spec = mod.controls.get(ck)
        if not spec:
            continue
        label = spec[0]
        if len(spec) == 3:
            if re.search(rf'(?<!\w){re.escape(label)}(?!\w)', task, re.I):
                out.append(('заблокированный контрол в !', f'{ck} («{label}») скрыт в app.js'))
                continue
            default_idx = spec[1]
            for idx, opt in enumerate(spec[2]):
                if idx == default_idx:
                    continue
                probe = opt.split(' · ', 1)[0].strip()
                if len(probe) >= 3 and re.search(rf'(?<!\w){re.escape(probe)}(?!\w)', task, re.I):
                    out.append(('заблокированный контрол в !', f'{ck} («{opt}») скрыт в app.js'))
                    break
        else:
            stem = label[:-1] if (' ' not in label and len(label) >= 6 and label[-1] in 'аяиеоы') else label
            if re.search(rf'(?<!\w){re.escape(stem)}', task, re.I):
                out.append(('заблокированный контрол в !', f'{ck} («{label}») скрыт в app.js'))
    return out


def check(key, _anc=None, _locked=None):
    s = SETTINGS
    unit = UNITS[key]
    route = unit['route']
    if route == 'lab':
        desc = labs.LABS.get(key, {}).get('description', '')
        out = []
        out.extend(check_forbidden(desc, s))
        out.extend(check_katex(desc))
        for ref in LESSON_REF_RE.findall(desc):
            if ref not in UNITS:
                out.append(('ссылка', f'занятия {ref} нет в каталоге'))
        return out + presentation(key)

    text = LESSONS[key]
    order = core()
    pos = {k: i for i, k in enumerate(order)}
    anc = _anc if _anc is not None else ancestors_map()
    locked_map = _locked if _locked is not None else load_locked()
    out = []

    # 1. Structure: question, formula, task, pitfall.
    lines = text.splitlines()
    for mark, name in [('? ', 'вопрос'), ('$$', 'формула'), ('! ', 'задание'), ('~ ', 'ловушка')]:
        if mark == '! ' and not unit.get('interactive', True):
            continue
        if not any(l.startswith(mark) for l in lines):
            out.append(('структура', f'нет блока «{name}»'))
    if not lines or not lines[0].startswith('? '):
        out.append(('структура', 'занятие начинается не с вопроса'))

    # 2. Core prose floor & composite time-budget model.
    prose_words = word_count(prose(text))
    if route == 'core':
        min_words = s['min_core_words']
        if prose_words < min_words:
            out.append(('объём', f'{prose_words} слов в основном тексте, минимум {min_words}'))
    tb = s['time_budget']
    det_text = ' '.join(f"{d.get('body', '')} {d.get('question', '')} {d.get('answer', '')}"
                        for d in DETAILS.get(key, []))
    det_words = word_count(prose(det_text))
    formulas = formula_count(text) + formula_count(det_text)
    inter_w = tb['interactive_words'] if unit.get('interactive', True) else 0
    prac_w = tb['practice_words'] if READING[key].get('practice', '').strip() else 0
    score = prose_words + det_words * tb['detail_weight'] + formulas * tb['formula_words'] + inter_w + prac_w
    rate = score / unit['minutes']
    if not tb['min_per_minute'] <= rate <= tb['max_per_minute']:
        out.append(('бюджет времени',
                    f'{score:.0f} ед. на {unit["minutes"]} мин — {rate:.1f} ед./мин, '
                    f'норма {tb["min_per_minute"]:g}–{tb["max_per_minute"]:g}'))

    # 3. Forbidden words.
    out.extend(check_forbidden(text, s))

    # 4. Interface words outside experiment descriptions.
    out.extend(check_interface(text, s))

    # 5. Concepts used before the lesson that defines them (core lessons, validated with DAG + catalog order).
    preview = re.compile('|'.join(s['preview']), re.I)
    if route == 'core' and key not in s['overview']:
        body_no_q = '\n'.join(l for l in lines if not l.startswith('? '))
        body_sents = sentences(prose(body_no_q))
        for pattern, home in s['concepts'].items():
            if home not in UNITS or key == home:
                continue
            home_route = UNITS[home]['route']
            before = (
                (key in anc.get(home, ()))
                or (home_route == 'core' and pos[key] < pos[home])
                or (home_route != 'core' and home not in anc.get(key, ()))
            )
            if not before:
                continue
            for sentence in body_sents:
                m = re.search(pattern, sentence, re.I)
                if m and not preview.search(sentence):
                    out.append(('понятие до определения', f'«{m.group(0)}» вводится в {home}'))
                    break

    # 6 & 7. Backward phrasing pointing forward & broken lesson references.
    out.extend(check_references(key, text, pos, anc, s))

    # 8. KaTeX $ balance and Cyrillic only inside \text{…}.
    out.extend(check_katex(text))

    # 9. Notation: sample size is n.
    if key not in s['ell_allowed']:
        for p in s['ell_patterns']:
            m = re.search(p, text)
            if m:
                out.append(('обозначения', f'ℓ как объём выборки: {m.group(0)} (в курсе n)'))
                break

    # 10. Headings (no empty or duplicate ### headings) and SVGs.
    out.extend(check_headings(text))
    out.extend(check_svgs(text))

    # 11. Experiment ! instructions vs locked controls in app.js.
    out.extend(check_locked_task(key, text, locked_map))

    return out + presentation(key)


QUESTION = re.compile(
    r'^(?:(?:в|на|к|с|от|из|о|для|за|при|по|у|перед|среди)\s+)?'
    r'(?:как(?:о[йем]|ого|ому|ая|ую|ие|их|им|ими|ов[аоы]?)?|что|где|чем|чему|чего|чём|кто|кого|кем|кому|чей|чья|чьё|почему|зачем|когда|'
    r'сколько|откуда|куда|насколько|можно ли|стоит ли|нужно ли|верно ли)\b', re.I)


def questioning(title):
    title = title.strip()
    return title.endswith('?') or bool(QUESTION.match(title))


def presentation(key):
    info = READING[key]
    lines = LESSONS.get(key, '').splitlines()
    titles = [UNITS[key]['title'], LEADS[key]]
    titles.extend(l[4:] for l in lines if l.startswith('### '))
    titles.extend(d['title'] for d in DETAILS.get(key, []))
    out = [('заголовок', t) for t in titles if questioning(t)]
    if any(l.startswith('? ') for l in lines) and not info.get('answer', '').strip():
        out.append(('структура', 'нет ответа для самопроверки'))
    if UNITS[key]['route'] == 'core' and not info.get('practice', '').strip():
        out.append(('структура', 'нет цели практики'))
    if 'example' in info:
        out.append(('врезка', 'лишнее поле example в reading.json'))
    if UNITS[key].get('interactive', True):
        guide = info.get('guide', '')
        task = next((l[2:] for l in lines if l.startswith('! ')), '')
        if not guide.strip():
            out.append(('структура', 'нет пояснения к интерактиву'))
        if guide and task:
            norm = lambda s: ' '.join(s.casefold().split())
            similarity = SequenceMatcher(None, norm(guide), norm(task), autojunk=False).ratio()
            if similarity > .45:
                out.append(('повтор задания', f'сходство с пояснением {similarity:.1%}'))
    return out


def scene_titles():
    """Check all literal branches without running heavy calculations during lint."""
    for path in sorted((ROOT / 'mlcourse/experiments').glob('*.py')):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf8'))):
            if isinstance(node, ast.Call) and getattr(node.func, 'id', None) == 'scene' and node.args:
                for part in ast.walk(node.args[0]):
                    if isinstance(part, ast.Constant) and isinstance(part.value, str):
                        yield f'{path.name}:{part.lineno}', part.value
    widgets = (ROOT / 'mlcourse/ui/reading.js').read_text(encoding='utf8')
    for name, title in re.findall(r"^\s*(\w+):\['([^']+)'", widgets, re.M):
        yield 'reading.js/' + name, title


def check_dag():
    """Verify requires DAG is valid, acyclic, and core dependencies appear earlier."""
    out = []
    pos = {k: i for i, k in enumerate(UNITS)}
    for k, u in UNITS.items():
        for dep in u['requires']:
            if dep not in UNITS:
                out.append((k, 'DAG зависимостей', f'неизвестная зависимость {dep}'))
            elif u['route'] == 'core':
                if UNITS[dep]['route'] != 'core':
                    out.append((k, 'DAG зависимостей', f'основное занятие зависит от {dep} ({UNITS[dep]["route"]})'))
                elif pos[dep] >= pos[k]:
                    out.append((k, 'DAG зависимостей', f'зависимость {dep} идёт позже в catalog.toml'))
    state = {}

    def dfs(node):
        state[node] = 1
        for dep in UNITS[node]['requires']:
            if dep not in UNITS:
                continue
            if state.get(dep) == 1:
                out.append((node, 'DAG зависимостей', f'цикл через {dep}'))
            elif state.get(dep, 0) == 0:
                dfs(dep)
        state[node] = 2

    for k in UNITS:
        if state.get(k, 0) == 0:
            dfs(k)
    return out


def check_concepts_config():
    """Verify [concepts] covers all glossary terms and maps to valid units."""
    out = []
    concepts = SETTINGS.get('concepts', {})
    for pat, home in concepts.items():
        if home not in UNITS:
            out.append(('lint.toml', 'понятия', f'неизвестный урок {home} для «{pat}»'))
    compiled = [re.compile(p, re.I) for p in concepts]
    for term in GLOSSARY:
        if not any(rx.search(term) for rx in compiled):
            out.append(('glossary.md', 'покрытие понятий', f'термин «{term}» не покрыт в [concepts]'))
    return out


def check_details():
    """Verify details.json keys, unique titles, KaTeX, SVGs, forbidden words and refs."""
    out = []
    s = SETTINGS
    seen_titles = set()
    for key, items in DETAILS.items():
        if key not in UNITS:
            out.append((key, 'details.json', 'занятия нет в каталоге'))
        for idx, item in enumerate(items):
            title = item.get('title', '').strip()
            if not title:
                out.append((key, 'details.json', f'пустой заголовок врезки #{idx}'))
            else:
                norm = title.casefold()
                if norm in seen_titles:
                    out.append((key, 'details.json', f'дублирующийся заголовок «{title}»'))
                seen_titles.add(norm)
            for fld in ('title', 'body', 'question', 'answer'):
                val = item.get(fld, '')
                if not isinstance(val, str) or not val.strip():
                    out.append((key, 'details.json', f'пустое поле {fld} во врезке «{title or idx}»'))
                    continue
                for c, d in check_katex(val):
                    out.append((key, f'details.json · {c}', d))
                for c, d in check_forbidden(val, s):
                    out.append((key, f'details.json · {c}', d))
                for c, d in check_svgs(val):
                    out.append((key, f'details.json · {c}', d))
                for ref in LESSON_REF_RE.findall(prose(val)):
                    if ref not in UNITS:
                        out.append((key, 'details.json · ссылка', f'занятия {ref} нет в каталоге'))
    return out


def check_reading():
    """Verify reading.json keys, timing, source refs, KaTeX, forbidden words and refs."""
    out = []
    s = SETTINGS
    for key, u in UNITS.items():
        if key not in READING:
            out.append((key, 'reading.json', 'нет записи для занятия'))
    for key, info in READING.items():
        if key not in UNITS:
            out.append((key, 'reading.json', 'занятия нет в каталоге'))
            continue
        timing = info.get('timing', [])
        if len(timing) != 4 or sum(timing) != UNITS[key]['minutes']:
            out.append((key, 'reading.json', f'timing {timing} не сходится с {UNITS[key]["minutes"]} мин'))
        ref = info.get('ref', '')
        if f'teaching_{ref}' not in SOURCES:
            out.append((key, 'reading.json', f'источник teaching_{ref} не найден в sources.toml'))
        for fld in ('guide', 'result', 'answer', 'practice', 'python'):
            val = info.get(fld)
            if isinstance(val, str) and val.strip():
                for c, d in check_katex(val):
                    out.append((key, f'reading.json · {c}', d))
                for c, d in check_forbidden(val, s):
                    out.append((key, f'reading.json · {c}', d))
                for ref_id in LESSON_REF_RE.findall(prose(val)):
                    if ref_id not in UNITS:
                        out.append((key, 'reading.json · ссылка', f'занятия {ref_id} нет в каталоге'))
    return out


def check_glossary():
    """Verify glossary.md structure, uniqueness, KaTeX and forbidden words."""
    out = []
    s = SETTINGS
    seen = set()
    lines = (ROOT / 'mlcourse' / 'course' / 'glossary.md').read_text(encoding='utf8').splitlines()
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        if ' | ' not in line:
            out.append((f'glossary.md:{lineno}', 'структура глоссария', 'нет разделителя « | »'))
            continue
        term, defn = line.split(' | ', 1)
        if not term.strip() or not defn.strip():
            out.append((f'glossary.md:{lineno}', 'структура глоссария', 'пустой термин или определение'))
            continue
        norm = term.strip().casefold()
        if norm in seen:
            out.append(('glossary.md', 'дубликат термина', term.strip()))
        seen.add(norm)
        for c, d in check_katex(term + ' ' + defn):
            out.append((f'glossary.md:{term}', c, d))
        for c, d in check_forbidden(term + ' ' + defn, s):
            out.append((f'glossary.md:{term}', c, d))
    return out


def check_cases_and_sources():
    """Verify lesson IDs in cases.py and sources.toml exist in UNITS."""
    out = []
    for cid, (_, ids_str, _) in cases.CASES.items():
        for ref in ids_str.split():
            if ref not in UNITS:
                out.append((f'cases.py:{cid}', 'ссылка', f'занятия {ref} нет в каталоге'))
    for skey, sval in SOURCES.items():
        chg = sval.get('change', '')
        for ref in LESSON_REF_RE.findall(chg):
            if ref not in UNITS:
                out.append((f'sources.toml:{skey}', 'ссылка', f'занятия {ref} нет в каталоге'))
    return out


def check_locked_controls():
    """Verify every unit and control key in app.js `locked` exists."""
    out = []
    for unit_id, keys in load_locked().items():
        if unit_id not in UNITS:
            out.append((f'app.js:{unit_id}', 'locked', 'занятия нет в каталоге'))
            continue
        try:
            ctrl = model(unit_id).controls
        except KeyError:
            out.append((f'app.js:{unit_id}', 'locked', 'модель интерактива не найдена'))
            continue
        for ck in keys:
            if ck not in ctrl:
                out.append((f'app.js:{unit_id}', 'locked', f'несуществующий контрол «{ck}»'))
    return out


def check_choices(strict=None, choices_dir=None):
    """Verify choices/*.toml structural validity, KaTeX parity and option length-bias."""
    s = SETTINGS
    if strict is None:
        strict = s.get('choice_bias_mode', 'warn') == 'error'
    max_bias = s.get('max_choice_bias', 0.45)
    root_dir = Path(choices_dir) if choices_dir is not None else CHOICES_DIR
    out = []
    for path in sorted(root_dir.glob('*.toml')):
        data = tomllib.loads(path.read_text(encoding='utf8'))
        qs = data.get('q', [])
        if not qs:
            out.append((path.name, 'вопросы', 'файл не содержит вопросов [[q]]'))
            continue
        biased = 0
        for qi, q in enumerate(qs):
            lesson = q.get('lesson', '')
            if lesson not in UNITS:
                out.append((path.name, 'ссылка', f'вопрос #{qi + 1}: занятия «{lesson}» нет в каталоге'))
            qtext = q.get('question', '')
            if not isinstance(qtext, str) or not qtext.strip():
                out.append((lesson or path.name, 'вопрос', f'пустой текст вопроса #{qi + 1}'))
            else:
                for c, d in check_katex(qtext):
                    out.append((lesson or path.name, f'вопрос · {c}', d))
                for c, d in check_forbidden(qtext, s):
                    out.append((lesson or path.name, f'вопрос · {c}', d))
            opts = q.get('options', [])
            if len(opts) < 3:
                out.append((lesson or path.name, 'варианты ответа', f'вопрос #{qi + 1}: меньше 3 вариантов'))
                continue
            correct_opts = [o for o in opts if o.get('correct')]
            if len(correct_opts) != 1:
                out.append((lesson or path.name, 'варианты ответа',
                            f'вопрос #{qi + 1}: верных вариантов {len(correct_opts)}, ожидается 1'))
            seen_opts = set()
            for oi, o in enumerate(opts):
                otext = o.get('text', '')
                owhy = o.get('why', '')
                if not isinstance(otext, str) or not otext.strip():
                    out.append((lesson or path.name, 'варианты ответа', f'вопрос #{qi + 1}: пустой вариант #{oi + 1}'))
                else:
                    norm = otext.strip().casefold()
                    if norm in seen_opts:
                        out.append((lesson or path.name, 'варианты ответа',
                                    f'вопрос #{qi + 1}: дублируется вариант «{otext[:40]}»'))
                    seen_opts.add(norm)
                    for c, d in check_katex(otext):
                        out.append((lesson or path.name, f'вариант · {c}', d))
                    for c, d in check_forbidden(otext, s):
                        out.append((lesson or path.name, f'вариант · {c}', d))
                if not isinstance(owhy, str) or not owhy.strip():
                    out.append((lesson or path.name, 'пояснение ответа', f'вопрос #{qi + 1}: пустое why у #{oi + 1}'))
                else:
                    for c, d in check_katex(owhy):
                        out.append((lesson or path.name, f'пояснение · {c}', d))
                    for c, d in check_forbidden(owhy, s):
                        out.append((lesson or path.name, f'пояснение · {c}', d))
            if len(correct_opts) == 1 and all(isinstance(o.get('text'), str) for o in opts):
                max_len = max(len(o['text'].strip()) for o in opts)
                if len(correct_opts[0]['text'].strip()) == max_len:
                    biased += 1
        ratio = biased / len(qs)
        if ratio > max_bias:
            msg = f'{biased}/{len(qs)} ({ratio:.1%}) — самый длинный вариант верный (порог {max_bias:.0%})'
            if strict:
                out.append((path.name, 'перекос длины ответов', msg))
            else:
                print(f'WARN {path.name} · перекос длины ответов · {msg}', file=sys.stderr)
    return out


def problems():
    anc = ancestors_map()
    locked_map = load_locked()
    out = [(k, c, d) for k in UNITS for c, d in check(k, _anc=anc, _locked=locked_map)]
    out.extend(check_dag())
    out.extend(check_concepts_config())
    out.extend(check_details())
    out.extend(check_reading())
    out.extend(check_glossary())
    out.extend(check_cases_and_sources())
    out.extend(check_locked_controls())
    out.extend(check_choices())
    out.extend((where, 'заголовок сцены', t) for where, t in scene_titles() if questioning(t))
    return out


def main():
    found = problems()
    for k, c, d in found:
        print(f'{k} · {c} · {d}')
    print(f'{len(found)} замечаний по курсу из {len(UNITS)} занятий')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
