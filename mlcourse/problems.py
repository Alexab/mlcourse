"""Versioned, deterministic problem bank. Only packaged expressions are evaluated."""
import ast
import hashlib
import math
import random
from textwrap import wrap

import numpy as np

BANK = {}
# A changed assessment invalidates the corresponding evidence, never personal files.
CODE = {
    '01.02', '01.04', '01.07',
    '02.01', '02.02', '02.04',
    '03.05', '03.08', '03.09',
    '04.02', '04.04', '04.05',
    '05.02', '05.03', '05.06',
    '06.01', '06.06', '06.09',
    '07.02', '07.03', '07.12',
    '08.01', '08.05', '08.09',
    '11.02', '11.03', '11.07',
}


def add(key, prompt, *questions):
    assert key not in BANK and len(questions) == 3
    BANK[key] = (prompt, questions)


def version(key):
    return hashlib.sha256(repr((BANK[key], key in CODE, 'generator-4')).encode()).hexdigest()[:12]


_EVAL_GLOBALS = {
    '__builtins__': {'__import__': __import__},
    'math': math,
    'np': np,
    'abs': abs,
    'max': max,
    'min': min,
    'round': round,
    'sum': sum,
    'len': len,
    'float': float,
    'int': int,
}


def _fmt_val(val):
    if isinstance(val, list):
        return repr(val)
    return str(val)


def _sample_spec(rng, gen_spec, v):
    for name, spec in gen_spec.items():
        kind = spec[0]
        if kind == 'vec_int':
            _, length, lo, hi = spec
            v[name] = [rng.randint(lo, hi) for _ in range(length)]
        elif kind == 'vec_diff':
            _, length, lo, hi, other_key = spec
            arr = [rng.randint(lo, hi) for _ in range(length)]
            if arr == v[other_key]:
                arr[0] = lo if arr[0] != lo else hi
            v[name] = arr
        elif kind == 'vec_pos':
            _, length, lo, hi = spec
            v[name] = [rng.randint(lo, hi) for _ in range(length)]
        elif kind == 'vec_unique_pos':
            _, length, lo, hi = spec
            v[name] = rng.sample(range(lo, hi + 1), length)
        elif kind == 'vec_bin':
            _, length = spec
            arr = [0, 1] + [rng.randint(0, 1) for _ in range(length - 2)]
            rng.shuffle(arr)
            v[name] = arr
        elif kind == 'vec_signs':
            _, length = spec
            arr = [-1, 1] + [rng.choice([-1, 1]) for _ in range(length - 2)]
            rng.shuffle(arr)
            v[name] = arr
        elif kind == 'vec_float':
            _, length, lo, hi, scale = spec
            v[name] = [round(rng.randint(lo, hi) / scale, 4) for _ in range(length)]
        elif kind == 'vec_prob':
            _, length = spec
            counts = [1] * length
            for _ in range(20 - length):
                counts[rng.randrange(length)] += 1
            rng.shuffle(counts)
            v[name] = [round(x / 20, 4) for x in counts]
        elif kind == 'mat_int':
            _, rows, cols, lo, hi = spec
            v[name] = [[rng.randint(lo, hi) for _ in range(cols)] for _ in range(rows)]
        elif kind == 'mat_float':
            _, rows, cols, lo, hi, scale = spec
            v[name] = [[round(rng.randint(lo, hi) / scale, 4) for _ in range(cols)] for _ in range(rows)]
        elif kind == 'mat_cm':
            _, lo, hi = spec
            fp = rng.randint(lo, hi)
            fn = rng.randint(lo, hi)
            if fp == fn:
                fn = lo if fp != lo else hi
            v[name] = [[rng.randint(lo, hi), fp],
                       [fn, rng.randint(lo, hi)]]
        elif kind == 'mat_spd2':
            s1 = rng.randint(2, 6)
            s2 = rng.randint(2, 6)
            cov = rng.choice([-2, -1, 1, 2])
            if s1 * s2 <= cov * cov:
                cov = rng.choice([-1, 1])
            v[name] = [[s1, cov], [cov, s2]]
        elif kind == 'mat_resp':
            _, rows = spec
            mat = []
            for _ in range(rows):
                g0 = rng.randint(1, 9) / 10
                mat.append([g0, round(1.0 - g0, 1)])
            v[name] = mat
        elif kind == 'dists_h':
            _, length, width_key = spec
            w = v[width_key]
            arr = [rng.randint(1, max(2, w - 1)), rng.randint(1, max(2, w - 1)),
                   rng.randint(w, w + 6)]
            arr.extend(rng.randint(1, w + 4) for _ in range(length - 3))
            rng.shuffle(arr)
            v[name] = arr
        elif kind == 'vec_layers':
            v[name] = [rng.randint(2, 8), rng.randint(3, 10), rng.randint(2, 8), rng.randint(1, 4)]
        elif kind == 'idx':
            _, lo, hi = spec
            v[name] = rng.randint(lo, hi)
        else:
            raise ValueError(f'Неизвестный генератор {kind}')


def _eval_env(v):
    return {k: (np.array(val) if isinstance(val, list) else val) for k, val in v.items()}


_START = {
    "01.01": (
        "Какое событие вы считаете ошибкой и сколько всего решений проверено?",
        "Обе доли относятся к одной выборке. Какая из них должна стоять первой в разности?",
        "Посчитайте варианты по каждой оси сетки отдельно. Учли ли вы начальную точку?",
    ),
    "01.04": (
        "Могут ли два одинаковых по модулю промаха разных знаков погасить друг друга в MAE?",
        "Какой вклад даст более крупный промах, если оценивать квадрат ошибки?",
        "В какой момент надо извлечь корень, чтобы вернуть исходные единицы измерения?",
    ),
}


def _direction(key, stage, expr, params):
    """Ask about the structure of the calculation before giving the operation."""
    if key in _START:
        return _START[key][stage]
    arrays = [f"{name} {np.shape(x)}" for name,x in params.items() if isinstance(x,list)]
    if arrays:
        return "Формы входов — " + ", ".join(arrays) + ". Какие оси останутся перед последним усреднением или суммированием?"
    tree = ast.parse(expr, mode="eval").body
    if isinstance(tree, ast.BinOp):
        direction = {
            ast.Div: "Какая величина задаёт масштаб или общее количество? Проверьте, что относится к знаменателю.",
            ast.Mult: "Разделите расчёт на множители. Как изменится результат, если один из них равен нулю?",
            ast.Add: "Какие части дают отдельные вклады в итог? Проверьте, не считаете ли один вклад дважды.",
            ast.Sub: "От какой исходной величины отсчитывается разность? Важен порядок вычитания.",
            ast.Pow: "Что нужно вычислить целиком перед возведением в степень?",
        }.get(type(tree.op))
        if direction:
            return direction
    if isinstance(tree, ast.IfExp):
        return "Сначала определите, какая ветвь условия выполняется. Куда относится случай равенства?"
    if isinstance(tree, ast.Call):
        name = ast.unparse(tree.func)
        if name in ("min","max"):
            return "Какие значения требуется сравнить? Проверьте, есть ли ограничение снизу или сверху."
        if "log" in name:
            return "Восстановите аргумент логарифма. Какое основание соответствует единицам в задаче?"
        if name == "math.hypot":
            return "Представьте две компоненты как катеты прямоугольного треугольника."
        if name == "math.exp":
            return "Каким должен быть знак показателя, чтобы экспонента была меньше единицы?"
    return "Какая из величин в условии соответствует искомому параметру? Сверьте его смысл с определением."


def _build_hints(key, stage, hint, params, spec, eval_env):
    expr = BANK[key][1][stage][1]
    direction = _direction(key, stage, expr, params)
    steps = spec.get('steps', '')
    checkpoints = spec.get('checkpoint', ())
    cp_parts = []
    for label, sub_expr in checkpoints:
        cp_val = eval(sub_expr, {**_EVAL_GLOBALS, **eval_env})
        if isinstance(cp_val, (float, np.floating)):
            cp_str = f'{float(cp_val):.5g}'
        elif isinstance(cp_val, np.ndarray):
            cp_str = repr([round(float(x), 4) for x in cp_val.ravel()])
        else:
            cp_str = str(cp_val)
        cp_parts.append(f'{label} = {cp_str}')

    if steps:
        hint_algo = steps
    else:
        # Keep grouping and signs when substituting actual inputs, including negatives.
        class Substitute(ast.NodeTransformer):
            def visit_Name(self, node):
                if node.id in params:
                    return ast.parse(repr(params[node.id]), mode='eval').body
                return node
        tree = Substitute().visit(ast.parse(expr, mode='eval'))
        hint_algo = 'Подстановка в Python без вычисления ответа\n' + ast.unparse(tree)
    if cp_parts:
        hint_algo += '\nКонтрольная точка на ваших данных: ' + ', '.join(cp_parts) + '.'
    return [hint, direction, hint_algo]


def _context(key, seed, stage, *, example=False):
    if stage not in range(3):
        raise ValueError('Неизвестный шаг')
    rng = random.Random(f'{key}/{seed}/{stage}/{"example" if example else "student"}')
    prompt, problems = BANK[key]
    title, expr, hint, *rest = problems[stage]
    spec = rest[0] if rest else {}
    gen_spec = spec.get('gen', {})
    # The worked example and the last hint must not replay the assessed inputs.
    assessed = _context(key, seed, stage)[0]['variables'] if example else None
    names = {q.id for q in ast.walk(ast.parse(expr, mode='eval')) if isinstance(q, ast.Name)}
    for _ in range(128):
        a, b, c = rng.sample(range(2, 12), 3)
        v = dict(
            a=a, b=b, c=c, n=a + b,
            p=rng.randint(1, 9) / 10,
            h=rng.randint(1, 5) / 10,
            z=rng.randint(-6, 6),
            u=rng.choice([-1, 1]),
            d=rng.randint(2, 5),
        )
        if key == '01.01':
            v['n'] = rng.randint(12, 40)
        if key == '03.14':
            v['z'] = round(math.log(v['p'] / (1 - v['p'])), 6)
        if key == '08.04':
            v['c'] = rng.randint(-b, b)
        if key == '07.13':
            # Realizable as a disjoint pairs plus singleton clusters.
            v['n'] = 2*a + rng.randint(0, 5)
            v['b'] = rng.randint(1, a)
        if gen_spec:
            _sample_spec(rng, gen_spec, v)
        if assessed is None or any(v[name] != value for name, value in assessed.items()):
            break
    else:
        raise ValueError(f'Нет независимого примера для {key}, задание {stage + 1}')
    eval_env = _eval_env(v)
    raw = eval(expr, {**_EVAL_GLOBALS, **eval_env})
    val = float(raw)
    if not math.isfinite(val):
        raise ValueError(f'Некорректный вариант {key}')
    params = {k: x for k, x in v.items() if k in names}
    return {'prompt': prompt, 'title': title, 'expr': expr, 'hint': hint,
            'spec': spec, 'v': v, 'eval_env': eval_env, 'val': val,
            'variables': params}, val


def problem(key, seed, stage, *, example=False):
    """Use independent substreams. Changing one prompt does not redraw its siblings."""
    ctx, val = _context(key, seed, stage, example=example)
    v = ctx['v']
    params = ctx['variables']
    expr = ctx['expr']
    hint = ctx['hint']
    if key in CODE and stage == 2:
        header = 'import math\nimport numpy as np\n' + ''.join(
            f'{k} = np.array({x!r})\n' if isinstance(x, list) else f'{k} = {x!r}\n'
            for k, x in params.items()
        )
    else:
        header = 'import math\n' + ''.join(f'{k} = {x}\n' for k, x in params.items())
    public = {
        'story': ctx['prompt'].format(**v),
        'question': ctx['title'].format(**v),
        'stage': stage,
        'codeRequired': key in CODE and stage == 2,
        'variables': params,
    }
    answer = f'{val:.8g}'
    hints = _build_hints(key, stage, hint, params, ctx['spec'], ctx['eval_env'])
    if example:
        public.update(code=header + 'result = ' + expr + '\nprint(result)\n', answer=answer, reason=hint)
    return public, val, hints, header


def starter(key, seed):
    public, _, _, header = problem(key, seed, 2)
    if public['codeRequired']:
        args = ', '.join(public['variables'])
        comments = ''.join('# ' + line + '\n' for part in ('story', 'question') for line in wrap(public[part], 72))
        return (
            comments + header
            + f'\ndef solve({args}):\n    result = None\n    return result\n\n'
            + f'if __name__ == "__main__":\n    print(solve({args}))\n'
        )
    return problem(key, seed, 0, example=True)[0]['code']


def _parse_number(answer):
    if isinstance(answer, bool):
        return None
    try:
        raw = str(answer).strip().replace(',', '.').replace('−', '-')
        if '_' in raw:
            return None
        x = float(raw)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def matches(answer, expected):
    x = _parse_number(answer)
    return x is not None and math.isclose(x, expected, abs_tol=5.1e-5, rel_tol=1e-6)


def diagnose(key, seed, stage, answer):
    """Return a targeted diagnostic message if answer matches a known common mistake."""
    x = _parse_number(answer)
    if x is None:
        return ''
    ctx, expected = _context(key, seed, stage)
    if matches(x, expected):
        return ''
    eval_env = ctx['eval_env']
    for mistake_expr, message in ctx['spec'].get('diagnose', ()):
        try:
            mval = float(eval(mistake_expr, {**_EVAL_GLOBALS, **eval_env}))
        except Exception:
            continue
        if math.isfinite(mval) and not matches(mval, expected) and matches(x, mval):
            return message
    if abs(expected) > 1e-6 and matches(x, -expected):
        return 'Проверьте знак результата: полученное значение совпадает с правильным по модулю, но имеет противоположный знак.'
    return ''


def feedback(key, seed, stage, answer, ok):
    """Distinguish observed input errors from plausible calculation mistakes."""
    if ok:
        return "correct", ""
    if key in CODE and stage == 2:
        return "code", "Проверьте функцию и запустите сохранённую программу для этого варианта."
    if answer is None or not str(answer).strip():
        return "empty", "Введите численный ответ."
    x = _parse_number(answer)
    if x is None:
        return "invalid", "Нужно конечное число. Для дробной части используйте точку или запятую."
    expected = _context(key, seed, stage)[1]
    if abs(expected) > 1e-6 and matches(x, -expected):
        return "sign", diagnose(key, seed, stage, answer)
    diagnostic = diagnose(key, seed, stage, answer)
    if diagnostic:
        return "method", "Возможная причина. " + diagnostic
    # Match the user's actual decimal precision, not an arbitrary neighbourhood.
    raw = str(answer).strip().replace(",", ".")
    if "." in raw and "e" not in raw.lower():
        digits = len(raw.rsplit(".", 1)[1])
        if 0 < digits < 4 and x == round(expected, digits):
            return "precision", ("Похоже, результат округлён слишком рано. Сохраните точность "
                                 "промежуточных вычислений и округлите итог до четырёх знаков после запятой.")
    return "wrong", "Сверьте ход решения с условием. Если нужно, откройте подсказку."


def check(key, seed, stage, answer):
    """Verify answer against expected scalar and return mistake diagnostics when wrong."""
    _, expected, hints, _ = problem(key, seed, stage)
    ok = matches(answer, expected)
    diag = '' if ok else diagnose(key, seed, stage, answer)
    return {'correct': bool(ok), 'expected': expected, 'diagnose': diag, 'hint': hints[0]}


# 01
add('01.01','Сравниваем два способа выбрать пороги. В первом случае задаём их вручную, во втором перебираем пары значений на обучающих записях.',
    ('Размер проверочной выборки — {n}. Число ошибок ручного правила — {a}. Какова доля ошибок?','a/n','Разделите число ошибок на число записей.'),
    ('Размер другой выборки — {n}. Число ошибок при ручном выборе — {a}, при подборе по данным — {b}. Вычтите вторую долю ошибок из первой и сохраните знак результата.','(a-b)/n','Вычтите числа ошибок в указанном порядке и разделите разность на размер выборки. Отрицательный знак означает преимущество ручного правила.',
     {'diagnose': [
         ('(b-a)/n', 'Перепутан порядок вычитания: нужно из ручной доли ошибок вычесть долю при подборе.'),
         ('a-b', 'Вычислена разность числа ошибок без деления на размер выборки.'),
     ]}),
    ('Пороги пульса перебирают от 60 до 120, гемоглобина — от 100 до 170, оба с шагом {d}, включая концы, если они попадают в сетку. Сколько пар порогов проверяется?','(60//d+1)*(70//d+1)','Число значений на отрезке длины L с шагом d равно L//d+1.'))
add('01.03','Модель выдаёт оценку s(x) и сравнивает её с порогом θ. Для сравнения регрессий используют коэффициент R².',
    ('Оценка объекта s={a}, порог θ={b}. Какой класс выдаст модель: +1 или −1?','1 if a>=b else -1','Класс равен знаку разности s−θ.'),
    ('Сколько бинарных моделей нужно стратегии «один против одного» при {a} классах?','a*(a-1)/2','Каждая пара классов получает свою модель.'),
    ('Сумма квадратов остатков модели равна {b}, у модели-константы она равна {n}. Найдите R².','1-b/n','R² сравнивает модель с прогнозом средним.'))
add('01.08','Робот запомнил {a} проходов. На {n} новых поворотах он ошибся {b} раз.',
    ('Сколько новых решений оказалось верными?','n-b','Уберите ошибки из числа проверенных поворотов.'),
    ('Какова доля ошибок на новых данных?','b/n','В знаменатель входят только новые наблюдения.'),
    ('После {c} дополнительных верных решений какой станет доля верных на контроле?','(n-b+c)/(n+c)','Увеличатся числитель и знаменатель.'))
add('01.02','Матрица признаков описывает объекты выборки в виде таблицы чисел.',
    ('В журнале число строк равно {n}, число числовых признаков равно {d}. Идентификатор и метка записаны отдельно. Сколько чисел в исходной числовой матрице?','n*d','Умножьте число строк на ширину.'),
    ('Число числовых столбцов в таблице равно {d}. Добавили полное кодирование one-hot для типа узла. Число категорий равно {a}. Сколько столбцов признаков получится?','d+a','Каждой категории соответствует столбец.'),
    ('Дана матрица числовых признаков X = {X} (строки — объекты, столбцы — признаки). Вычтите из каждого столбца его среднее и найдите среднюю евклидову норму центрированных строк.',
     'float(np.mean(np.linalg.norm(X - X.mean(axis=0), axis=1)))',
     'Центрируйте матрицу по столбцам и усредните L2-нормы полученных строк.',
     {'gen': {'X': ('mat_int', 4, 3, -4, 9)},
      'steps': 'Алгоритм:\n1. Вычислите среднее каждого столбца по нулевой оси.\n2. Вычтите вектор средних из матрицы X.\n3. Найдите L2-норму каждой строки по первой оси и усредните по объектам.',
      'checkpoint': [('среднее по столбцам', 'X.mean(axis=0)'), ('нормы первых двух строк', 'np.linalg.norm(X - X.mean(axis=0), axis=1)[:2]')],
      'diagnose': [
          ('float(np.mean(np.linalg.norm(X - X.mean(axis=1, keepdims=True), axis=1)))', 'Центрирование выполнено по строкам (axis=1) вместо столбцов признаков (axis=0).'),
          ('float(np.mean(np.linalg.norm(X, axis=1)))', 'Забыли вычесть среднее каждого признака перед вычислением нормы строк.'),
          ('float(np.sum(np.linalg.norm(X - X.mean(axis=0), axis=1)))', 'Вычислена сумма норм объектов вместо среднего по выборке.'),
      ]}))
add('01.04','Оцениваем качество модели по ошибкам прогноза на объектах выборки.',
    ('Для двух объектов ошибки прогноза равны +{a} и −{b}. Чему равна MAE?','(abs(a)+abs(-b))/2','Модуль ошибки превращает отрицательный промах в положительное число; сложите модули двух ошибок и разделите пополам.',
     {'diagnose': [('(a-b)/2', 'Ошибки сложены со знаком вместо взятия модулей.'), ('abs(a)+abs(-b)', 'Сложены модули без деления на число объектов.')]}),
    ('Для двух объектов ошибки прогноза равны +{a} и −{b}. Чему равна MSE?','(a*a+b*b)/2','Возведите в квадрат каждую ошибку отдельно и усредните по двум объектам.',
     {'diagnose': [('((a-b)/2)**2', 'Квадрат взят от среднего, а не усреднены квадраты ошибок.'), ('a*a+b*b', 'Найдена сумма квадратов вместо среднего (забыли разделить на 2).')]}),
    ('Даны векторы истинных ответов y = {y} и прогнозов yhat = {yhat}. Вычислите корень из средней квадратичной ошибки (RMSE).',
     'float(np.sqrt(np.mean((y - yhat) ** 2)))',
     'Вычтите прогнозы из ответов, возведите остатки в квадрат, усредните и извлеките корень.',
     {'gen': {'y': ('vec_int', 5, -5, 10), 'yhat': ('vec_diff', 5, -5, 10, 'y')},
      'steps': 'Алгоритм:\n1. Вычислите вектор остатков e = y − yhat.\n2. Найдите средний квадрат остатков (MSE).\n3. Извлеките квадратный корень из MSE.',
      'checkpoint': [('сумма квадратов остатков', 'float(np.sum((y - yhat) ** 2))'), ('MSE', 'float(np.mean((y - yhat) ** 2))')],
      'diagnose': [
          ('float(np.mean((y - yhat) ** 2))', 'Вычислена MSE вместо RMSE: забыли извлечь квадратный корень.'),
          ('float(np.mean(np.abs(y - yhat)))', 'Вычислена MAE (средний модуль) вместо RMSE.'),
          ('float(np.sqrt(np.sum((y - yhat) ** 2)))', 'Вместо среднего по объектам использована сумма квадратов ошибок.'),
      ]}))
add('01.06','Из {n} записей {b} отложены на финальный тест. По остальным выбирают одну из {d} моделей с помощью LOO.',
    ('Сколько обучающих примеров в одном разбиении LOO?','n-b-1','Исключите тест, затем один проверяемый объект.'),
    ('Сколько обучений потребует полный поиск без финального обучения?','(n-b)*d','Каждый кандидат проверяется на всех доступных объектах.'),
    ('Вместо LOO применили два блока и заново обучили победителя. Сколько раз запустили fit?','d*2+1','Добавьте одно обучение на всех доступных примерах.'))
add('01.07','Оцениваем бинарный классификатор по таблице правильных и ошибочных срабатываний.',
    ('Модель нашла {a} больных и пропустила {b}. Вычислите полноту.','a/(a+b)','Нужны все реальные больные.',
     {'diagnose': [('a/(a+b+1)', 'Проверьте знаменатель полноты: нужны только истинно положительные и пропуски.')]}),
    ('Модель нашла {a} больных и дала {c} ложных тревог. Вычислите precision.','a/(a+c)','Знаменатель — все тревоги.',
     {'diagnose': [('a/c', 'В знаменателе precision должна быть сумма TP + FP, а не только FP.')]}),
    ('Матрица ошибок cm = {cm} задана в формате [[TP, FP], [FN, TN]]. Вычислите F1-меру.',
     'float(2 * cm[0, 0] / (2 * cm[0, 0] + cm[0, 1] + cm[1, 0]))',
     'Найдите точность и полноту по элементам матрицы и возьмите их гармоническое среднее.',
     {'gen': {'cm': ('mat_cm', 3, 20)},
      'steps': 'Алгоритм:\n1. Прочитайте TP = cm[0, 0], FP = cm[0, 1], FN = cm[1, 0].\n2. Вычислите precision = TP / (TP + FP) и recall = TP / (TP + FN).\n3. Верните 2 * precision * recall / (precision + recall).',
      'checkpoint': [('TP', 'int(cm[0, 0])'), ('TP + FP', 'int(cm[0, 0] + cm[0, 1])'), ('TP + FN', 'int(cm[0, 0] + cm[1, 0])')],
      'diagnose': [
          ('float(cm[0, 0] / (cm[0, 0] + cm[0, 1]))', 'Вычислена точность (precision) вместо F1-меры.'),
          ('float(cm[0, 0] / (cm[0, 0] + cm[1, 0]))', 'Вычислена полнота (recall) вместо F1-меры.'),
          ('float((cm[0, 0] + cm[1, 1]) / np.sum(cm))', 'Вычислена общая доля верных ответов (accuracy) вместо F1-меры.'),
          ('float(cm[0, 0] / (2 * cm[0, 0] + cm[0, 1] + cm[1, 0]))', 'В числителе F1-меры пропущен множитель 2.'),
      ]}))
add('01.09','В выборке {n} пациентов, из них {a} больны миокардитом.',
    ('Какую долю верных ответов даст правило «все здоровы»?','(n-a)/n','Верны ответы на всех здоровых.',
     {'diagnose': [('a/n', 'Найдена доля больных вместо доли здоровых пациентов.')]}),
    ('Модель нашла всех больных и дала {c} ложных тревог. Найдите её точность.','a/(a+c)','Знаменатель — все тревоги.',
     {'diagnose': [('a/n', 'Точность делится на число срабатываний модели, а не на размер всей выборки.')]}),
    ('Скользящий контроль на {d} блоках сравнивает {c} моделей, затем лучшая обучается заново на всех данных. Сколько раз вызывают fit?','c*d+1','Каждая модель обучается по разу на каждый блок.'))
# 02
add('02.01','Сравниваем расстояния в пространстве признаков.',
    ('Вектор разности признаков равен ({a}, −{b}). Найдите манхэттенское расстояние.','a+b','Сложите длины проекций.'),
    ('Вектор разности признаков равен ({a}, −{b}). Найдите евклидово расстояние.','math.hypot(a,b)','Примените теорему Пифагора.',
     {'diagnose': [('a+b', 'Вычислено манхэттенское расстояние (L1) вместо евклидова.'), ('a*a+b*b', 'Найден квадрат расстояния: забыли извлечь корень.')]}),
    ('Дана матрица обучающих точек X = {X} и точка запроса q = {q}. Найдите минимальное евклидово расстояние от q до строк X.',
     'float(np.min(np.linalg.norm(X - q, axis=1)))',
     'Вычтите q из каждой строки X, вычислите норму разностей по строкам и возьмите минимум.',
     {'gen': {'X': ('mat_int', 4, 2, -6, 8), 'q': ('vec_int', 2, -5, 5)},
      'steps': 'Алгоритм:\n1. Найдите матрицу разностей X − q с помощью broadcasting.\n2. Вычислите вектор L2-норм по оси признаков (axis=1).\n3. Верните наименьшее значение в полученном векторе.',
      'checkpoint': [('расстояние до первой точки', 'float(np.linalg.norm(X[0] - q))')],
      'diagnose': [
          ('float(np.min(np.sum((X - q) ** 2, axis=1)))', 'Вычислен квадрат евклидова расстояния: забыли извлечь квадратный корень.'),
          ('float(np.min(np.sum(np.abs(X - q), axis=1)))', 'Вычислено манхэттенское расстояние (L1) вместо евклидова (L2).'),
          ('float(np.max(np.linalg.norm(X - q, axis=1)))', 'Взято максимальное расстояние вместо минимального.'),
      ]}))
add('02.02','Классифицируем объект по ближайшим соседям и их весам.',
    ('Упорядочены {a} соседей: ближайший — класса A, остальные — класса B. Сколько голосов получит B при равных весах?','a-1','Каждый сосед класса B даёт единицу.'),
    ('Упорядочены {a} соседей: ближайший — класса A, остальные — класса B. Найдите сумму весов B при линейных весах (k+1−i)/k с k={a}.','(a-1)/2','Сложите веса рангов от 2 до k.'),
    ('Даны расстояния до объектов выборки dists = {dists}, их бинарные метки y = {y} (0 или 1) и число соседей d = {d}. С весами 1/(1 + dist) найдите долю взвешенных голосов за класс 1 среди d ближайших соседей.',
     'float((lambda idx: np.sum(y[idx] / (1.0 + dists[idx])) / np.sum(1.0 / (1.0 + dists[idx])))(np.argsort(dists)[:d]))',
     'Отберите d индексов с минимальными расстояниями, вычислите веса и разделите сумму весов класса 1 на общую сумму весов.',
     {'gen': {'dists': ('vec_unique_pos', 6, 1, 15), 'y': ('vec_bin', 6)},
      'steps': 'Алгоритм:\n1. Отсортируйте индексы массива dists по возрастанию и возьмите первые d.\n2. Вычислите веса w = 1 / (1 + dists[idx]) для выбранных соседей.\n3. Разделите сумму w * y[idx] на сумму w.',
      'checkpoint': [('индексы d ближайших', 'np.argsort(dists)[:d]'), ('сумма весов выбранных', 'float(np.sum(1.0 / (1.0 + dists[np.argsort(dists)[:d]])))')],
      'diagnose': [
          ('float(np.mean(y[np.argsort(dists)[:d]]))', 'Вычислено невзвешенное голосование (среднее меток) вместо взвешивания по 1/(1 + dist).'),
          ('float(np.sum(y[np.argsort(dists)[:d]] / (1.0 + dists[np.argsort(dists)[:d]])))', 'Забыли нормировать сумму весов класса 1 на общую сумму весов выбранных соседей.'),
          ('float(np.sum(y / (1.0 + dists)) / np.sum(1.0 / (1.0 + dists)))', 'Использованы все объекты выборки вместо первых d ближайших соседей.'),
      ]}))
add('02.03','На {n} объектах полный LOO для k=1 дал {a} ошибок. При k=3 исправлены две старые ошибки и появилась одна новая.',
    ('Определите ошибку при k=1.','a/n','Разделите число ошибок на объём выборки.'),
    ('Сколько правильных прогнозов у k=3?','n-a+1','Изменение ошибок равно −1.'),
    ('Перебирают {d} значений k. Сколько объектных пар «прогноз, ответ» получат при LOO?','d*n','На один k приходится один прогноз на каждый объект.'))
add('02.04','Оцениваем веса и прогноз методом парзеновского окна с треугольным ядром K(r)=max(0,1−|r|).',
    ('Расстояние до точки {a}, ширина окна {n}. Вычислите относительное расстояние.','a/n','Масштаб задаёт ширина.'),
    ('Расстояние до точки {a}, ширина окна {n}. Определите вес объекта.','1-a/n','Точка расположена внутри окна.'),
    ('Даны расстояния до соседей dists = {dists}, их числовые ответы y = {y} и ширина треугольного окна n = {n}. Вычислите оценку Надарая — Ватсона с ядром max(0, 1 − r/n).',
     'float(np.sum(np.maximum(0.0, 1.0 - dists / n) * y) / np.sum(np.maximum(0.0, 1.0 - dists / n)))',
     'Вычислите веса ядра для всех расстояний с обнулением за окном и усредните y с этими весами.',
     {'gen': {'dists': ('dists_h', 5, 'n'), 'y': ('vec_int', 5, 1, 12)},
      'steps': 'Алгоритм:\n1. Вычислите относительные расстояния r = dists / n.\n2. Найдите веса w = max(0, 1 − r) поэлементно.\n3. Верните отношение суммы w * y к сумме w.',
      'checkpoint': [('сумма весов в окне', 'float(np.sum(np.maximum(0.0, 1.0 - dists / n)))')],
      'diagnose': [
          ('float(np.sum(np.maximum(0.0, 1.0 - dists / n) * y))', 'Забыли разделить взвешенную сумму ответов на сумму весов ядра.'),
          ('float(np.sum((1.0 - dists / n) * y) / np.sum(1.0 - dists / n))', 'Забыли обнулить отрицательные веса за границей окна (max(0, ...)).'),
          ('float(np.mean(y))', 'Вычислено простое среднее без учёта ядерных весов.'),
      ]}))
add('02.06','Оценка истинного класса {a}, конкурентов {b} и {c}. Один новый эталон истинного класса вносит {h}.',
    ('Каков исходный отступ?','a-max(b,c)','Сравнивайте с сильнейшим конкурентом.'),
    ('Каким станет отступ после добавления эталона?','a+h-max(b,c)','Меняется только оценка истинного класса.'),
    ('Какой минимальный неотрицательный суммарный вклад нужен от исходного состояния для отступа хотя бы 1?','max(0,1+max(b,c)-a)','Решите неравенство относительно добавки.'))
add('02.07','Измерения {a} и {b} имеют веса 1 и {d} соответственно.',
    ('Вычислите числитель локального среднего.','a+b*d','Каждое измерение умножается на свой вес.'),
    ('Получите прогноз.','(a+b*d)/(1+d)','Нормируйте по сумме весов.'),
    ('Добавили точку с ответом {c} и весом 2. Насколько изменится прогноз со знаком?','(a+b*d+2*c)/(3+d)-(a+b*d)/(1+d)','Вычтите прежнее среднее из нового.'))
add('02.08','Гауссово ядро лекции K(r)=e^(−2r²). Расстояние до соседа {a}, ширина окна {b}.',
    ('Найдите вес соседа без нормирующего множителя.','math.exp(-2*(a/b)**2)','Сначала r=ρ/h, затем ядро.'),
    ('Какая ширина соответствует {b} в библиотеке с ядром e^(−u²/2)?','b/2','Подставьте u=2r.'),
    ('Сколько из соседей на расстояниях {a}, {c} и {n} попадут в прямоугольное окно ширины {b} (r<1)?','(a<b)+(c<b)+(n<b)','Сравните каждое расстояние с шириной.'))
add('02.09','Остаток объекта, посчитанный без него самого, равен {a}. Робастный вес задаёт квартическое ядро (1−(ε/b)²)² с шириной {b}.',
    ('Найдите робастный вес объекта.','max(0,1-(a/b)**2)**2','Если остаток не меньше ширины, вес нулевой.'),
    ('Аддитивная модель: свободный член {c}, f₁(x₁)={a}, f₂(x₂)=−{b}. Каков прогноз?','c+a-b','Сложите свободный член и обе функции.'),
    ('В backfitting ответ y={n}, свободный член {c}, вторая функция −{b}. Какой остаток сглаживают по первому признаку?','n-c+b','Вычтите из ответа всё, кроме первой функции.'))
add('02.10','В выборке {n} объектов. Для kNN перебирают k от 1 до {a}, для окна Парзена — {c} ширин и {d} ядер.',
    ('Сколько раз классифицируется объект выборки при LOO-переборе всех k?','a','Каждое k даёт один прогноз для каждого объекта.'),
    ('Сколько пар «ядро, ширина» сравнивает перебор окна Парзена?','c*d','Каждое ядро проверяется со всеми ширинами.'),
    ('STOLP оставил {b} эталонов из {n} объектов. Какую долю выборки нужно хранить?','b/n','Разделите число эталонов на объём выборки.'))
# 03
add('03.01','Q(w)=(w−{a})²/2. Сейчас w={b}, шаг η={h}.',
    ('Вычислите производную.','b-a','Производная половины квадрата равна его основанию при единичной внутренней производной.'),
    ('Найдите следующий вес.','b-h*(b-a)','Двигайтесь против градиента.',
     {'diagnose': [('b+h*(b-a)', 'Шаг сделан по градиенту вместо антиградиента (+ вместо −).')]}),
    ('Чему равна потеря через два шага с тем же η?','(b-a)**2*(1-h)**4/2','Ошибка по весу каждый раз умножается на 1−η.'))
add('03.03','Инерция v′=βv+(1−β)g, β={p}, v={a}, g=−{b}.',
    ('Найдите v′.','p*a-(1-p)*b','Градиент отрицателен.'),
    ('При w={c} и η={h} вычислите новый вес.','c-h*(p*a-(1-p)*b)','Используйте уже обновлённую скорость.'),
    ('На следующем шаге g=0. Какой станет скорость?','p*(p*a-(1-p)*b)','Без нового сигнала прежняя скорость затухает.'))
add('03.05','Анализируем линейную разделяющую поверхность и отступ.',
    ('Для w=({a},{b}), x=(1,−1) и b₀={z} чему равна оценка s?','a-b+z','Прибавьте свободный член.'),
    ('Для w=({a},{b}), x=(1,−1), b₀={z} и метки y={u} чему равен функциональный отступ?','u*(a-b+z)','Метка задаёт правильное направление.'),
    ('Дана матрица объектов X = {X}, метки y = {y} (±1), веса w = {w} и смещение z = {z}. Найдите минимальный геометрический отступ со знаком по выборке.',
     'float(np.min(y * (X @ w + z)) / np.linalg.norm(w))',
     'Вычислите функциональные отступы y·(Xw + z), возьмите минимум и разделите на длину вектора весов.',
     {'gen': {'X': ('mat_int', 4, 2, -4, 5), 'y': ('vec_signs', 4), 'w': ('vec_pos', 2, 1, 5)},
      'steps': 'Алгоритм:\n1. Вычислите вектор линейных оценок s = X @ w + z.\n2. Умножьте оценки поэлементно на метки y и найдите минимум.\n3. Разделите минимальный функциональный отступ на L2-норму вектора w.',
      'checkpoint': [('норма w', 'float(np.linalg.norm(w))'), ('минимальный функциональный отступ', 'float(np.min(y * (X @ w + z)))')],
      'diagnose': [
          ('float(np.min(y * (X @ w + z)))', 'Вычислен функциональный отступ вместо геометрического: нужно разделить на норму вектора весов.'),
          ('float(np.min(y * (X @ w)) / np.linalg.norm(w))', 'В линейной оценке забыто смещение z.'),
          ('float(np.min(X @ w + z) / np.linalg.norm(w))', 'Забыли умножить оценку на метку класса y.'),
      ]}))
add('03.07','У объекта отступ M=−{h}, признак x={a}, метка y={u}.',
    ('Вычислите hinge.','1+h','При отрицательном отступе нарушение превышает единицу.'),
    ('Определите экспоненциальную потерю.','math.exp(h)','Показатель равен −M.'),
    ('Перцептрон использует шаг {p}. Какова прибавка к весу этого признака?','p*u*a','При ошибке прибавляется ηyx.'))
add('03.08','Вычисляем гладкую логистическую потерю с натуральным логарифмом.',
    ('При отступе M=−{d} вычислите логистическую потерю L с натуральным логарифмом.','math.log1p(math.exp(d))','В выражение входит минус отступа.',
     {'diagnose': [('math.log2(1+math.exp(d))', 'Использован двоичный логарифм log₂ вместо натурального ln.')]}),
    ('При отступе M=−{d} чему равна производная логистической потери L по M?','-1/(1+math.exp(-d))','Сигмоида от −M со знаком минус.',
     {'diagnose': [('1/(1+math.exp(-d))', 'Производная потери по отступу должна быть отрицательной.')]}),
    ('Даны признаки X = {X}, метки y = {y} (±1) и веса w = {w}. Вычислите среднюю логистическую потерю ln(1 + exp(−y·(Xw))).',
     'float(np.mean(np.logaddexp(0.0, -y * (X @ w))))',
     'Найдите отступы y·(Xw), вычислите ln(1 + exp(−M)) для каждого объекта и усредните.',
     {'gen': {'X': ('mat_int', 4, 2, -3, 4), 'y': ('vec_signs', 4), 'w': ('vec_int', 2, -3, 4)},
      'steps': 'Алгоритм:\n1. Вычислите вектор отступов M = y * (X @ w).\n2. Для каждого объекта вычислите ln(1 + exp(−M)) (удобно через logaddexp(0, −M)).\n3. Усредните потери по всем строкам выборки.',
      'checkpoint': [('средний отступ', 'float(np.mean(y * (X @ w)))')],
      'diagnose': [
          ('float(np.mean(np.logaddexp(0.0, -y * (X @ w))) / np.log(2.0))', 'Использован двоичный логарифм log₂ вместо натурального ln (лишний множитель 1/ln 2).'),
          ('float(np.mean(np.logaddexp(0.0, y * (X @ w))))', 'Перепутан знак отступа в показателе экспоненты (+ вместо −).'),
          ('float(np.sum(np.logaddexp(0.0, -y * (X @ w))))', 'Вычислена сумма потерь по выборке вместо среднего.'),
      ]}))
add('03.09','Переводим вектор логитов в вероятности классов с помощью softmax.',
    ('Три логита равны ln({a}), ln({b}) и ln({c}). Чему равен знаменатель softmax без вычитания максимума?','a+b+c','Экспонента и натуральный логарифм взаимно обратны.'),
    ('Три логита равны ln({a}), ln({b}) и ln({c}). Найдите вероятность второго класса.','b/(a+b+c)','Делить нужно после экспоненцирования.'),
    ('Дан вектор логитов logits = {logits} для 4 классов и индекс истинного класса k = {k}. Вычислите перекрёстную энтропию −ln softmax(logits)[k].',
     'float(np.log(np.sum(np.exp(logits - np.max(logits)))) - (logits[k] - np.max(logits)))',
     'Вычтите максимум для устойчивости, просуммируйте экспоненты и вычислите logsumexp − z[k].',
     {'gen': {'logits': ('vec_float', 4, -20, 30, 10), 'k': ('idx', 0, 3)},
      'steps': 'Алгоритм:\n1. Сдвиньте вектор логитов на их максимум m = max(logits).\n2. Вычислите знаменатель softmax: сумму exp(logits − m).\n3. Верните ln(знаменатель) − (logits[k] − m).',
      'checkpoint': [('максимум логитов', 'float(np.max(logits))'), ('знаменатель после сдвига', 'float(np.sum(np.exp(logits - np.max(logits))))')],
      'diagnose': [
          ('float((np.log(np.sum(np.exp(logits - np.max(logits)))) - (logits[k] - np.max(logits))) / np.log(2.0))', 'Использован двоичный логарифм log₂ вместо натурального ln (лишний множитель 1/ln 2).'),
          ('float(np.exp(logits[k] - np.max(logits)) / np.sum(np.exp(logits - np.max(logits))))', 'Найдена вероятность softmax[k], но забыли взять отрицательный натуральный логарифм.'),
      ]}))
add('03.11','Веса модели ({a},−{b}), смещение {c} не штрафуется, λ={h}.',
    ('Вычислите λ‖w‖₁.','h*(a+b)','Сложите модули только весов.'),
    ('Вычислите λ‖w‖²/2.','h*(a*a+b*b)/2','Смещение не входит в сумму.'),
    ('Вычислите производную штрафа λ‖w‖²/2 по второму весу.','-h*b','После дифференцирования знак веса сохраняется.',
     {'diagnose': [('h*b', 'Вторая координата веса отрицательна (−b), поэтому производная должна быть отрицательной.')]}))
add('03.06','Отступ объекта равен M={z}.',
    ('Найдите потерю SVM (1−M)₊.','max(0,1-z)','Если M не меньше 1, потеря нулевая.'),
    ('Найдите экспоненциальную потерю e^(−M).','math.exp(-z)','Подставьте отступ со знаком минус в показатель.'),
    ('Найдите логистическую потерю log₂(1+e^(−M)).','math.log2(1+math.exp(-z))','Сначала e^(−M), затем логарифм по основанию 2.',
     {'diagnose': [('math.log1p(math.exp(-z))', 'Использован натуральный логарифм ln вместо log₂ (не хватает множителя 1/ln 2).')]}))
add('03.13','Сингулярные числа матрицы признаков равны {a} и {b}. Проекция ответа на первое левое сингулярное направление uᵀy={c}.',
    ('Каков вес решения МНК вдоль первого правого сингулярного направления?','c/a','Проекция ответа делится на сингулярное число.'),
    ('Во сколько раз Ridge с τ={d} сжимает второе направление? Найдите множитель λ/(λ+τ).','b*b/(b*b+d)','Собственное число λ — квадрат сингулярного.'),
    ('Найдите эффективную размерность при τ={d}.','a*a/(a*a+d)+b*b/(b*b+d)','Сложите множители сжатия по обоим направлениям.'))
add('03.14','В логистической регрессии для объекта с ответом y=1 вероятность p={p}, линейная оценка s≈{z}. В расчёте используйте приведённые значения.',
    ('Найдите вес объекта в шаге IRLS.','p*(1-p)','Вес равен дисперсии распределения Бернулли.'),
    ('Найдите рабочий ответ z=s+(y−p)/(p(1−p)).','z+(1-p)/(p*(1-p))','Подставьте y=1.'),
    ('Для одного параметра Jᵀr={a}, JᵀJ={b}. Найдите шаг Гаусса — Ньютона.','-a/b','Шаг решает (JᵀJ)Δ=−Jᵀr.'))
add('03.15','Перцептрон меняет веса при ошибке или нулевом отступе. Логистическая регрессия учитывает каждый объект с силой σ(−M).',
    ('Отступ объекта M={z}. С какой силой его учтёт логистическая регрессия?','1/(1+math.exp(z))','σ(−M)=1/(1+e^M).'),
    ('L2-регуляризация умножает веса на 1−hτ. Найдите множитель при h={h} и τ={p}.','1-h*p','Перемножьте темп и коэффициент.'),
    ('Сколько методов можно собрать из {a} потерь, {c} регуляризаторов и {d} способов оптимизации?','a*c*d','Выборы независимы.'))
# 04
add('04.01','Прямая задана нормалью ({a}, {b}). Ограничения нормированы по отступу 1.',
    ('Найдите длину нормали.','math.hypot(a,b)','Примените евклидову норму.'),
    ('Какова полная ширина полосы?','2/math.hypot(a,b)','Учитывайте обе стороны от центральной плоскости.',
     {'diagnose': [('1/math.hypot(a,b)', 'Найдена полуширина 1/‖w‖ вместо полной ширины полосы 2/‖w‖.')]}),
    ('Обе компоненты веса удвоили при прежнем уровне ±1. Какова новая ширина?','1/math.hypot(a,b)','Ширина обратно пропорциональна норме.'))
add('04.02','Оцениваем целевой функционал SVM с мягким отступом.',
    ('У точки отступ M₁={p}. Найдите её нарушение ξ.','max(0,1-p)','Вычтите отступ из единицы. Если разность отрицательна, нарушение равно нулю.'),
    ('У двух точек отступы M₁={p}, M₂=−{h}, константа C={d}. Найдите сумму штрафов CΣξ.','d*(2-p+h)','У второй точки нарушение больше 1.'),
    ('Даны отступы выборки m = {m}, вектор весов w = {w} и параметр d = {d} (C = d). Вычислите функционал мягкого отступа ½‖w‖² + d·Σmax(0, 1 − m).',
     'float(0.5 * np.dot(w, w) + d * np.sum(np.maximum(0.0, 1.0 - m)))',
     'Сложите половину квадрата нормы весов и умноженную на d сумму нарушений отступа.',
     {'gen': {'m': ('vec_float', 5, -15, 20, 10), 'w': ('vec_int', 3, -4, 5)},
      'steps': 'Алгоритм:\n1. Вычислите 0.5 * (w · w).\n2. Вычислите вектор нарушений xi = maximum(0, 1 − m).\n3. Верните сумму слагаемого регуляризации и d * sum(xi).',
      'checkpoint': [('квадрат нормы весов', 'float(np.dot(w, w))'), ('сумма нарушений', 'float(np.sum(np.maximum(0.0, 1.0 - m)))')],
      'diagnose': [
          ('float(np.dot(w, w) + d * np.sum(np.maximum(0.0, 1.0 - m)))', 'Пропущен множитель ½ перед квадратом нормы весов ‖w‖².'),
          ('float(0.5 * np.dot(w, w) + d * np.mean(np.maximum(0.0, 1.0 - m)))', 'Взято среднее нарушений вместо суммы по выборке.'),
          ('float(0.5 * np.dot(w, w) + d * np.sum(1.0 - m))', 'Забыли ограничить нарушения снизу нулём (max(0, 1 − m)).'),
      ]}))
add('04.03','У свободной опоры y=+1, 0<α={h}<C={a}. Без свободного члена оценка равна {b}.',
    ('Найдите b₀ в записи s=wᵀx+b₀.','1-b','У свободной опоры M=1.'),
    ('Среди остальных объектов сумма α для класса +1 равна {d}. Какова суммарная α всего класса −1?','d+h','Используйте условие Σαy=0.'),
    ('В другой точке ξ={p} при α=C. Найдите M при выполнении дополняющей нежёсткости.','1-p','При положительном α выполняется M−1+ξ=0.'))
add('04.04','Работаем с квадратичным ядром в двойственной форме SVM.',
    ('Для x=({a},1) и z=(1,{b}) вычислите исходное скалярное произведение xᵀz до возведения в квадрат.','a+b','Перемножьте соответствующие координаты.'),
    ('Для x=({a},1) и z=(1,{b}) чему равно ядро K(x,z)=(xᵀz)²?','(a+b)**2','Возведите в квадрат всё скалярное произведение.'),
    ('Для проверки отдельной суммы даны три вектора X = {X}, их метки y = {y} (±1), коэффициенты alpha = {alpha} и запрос q = {q}. Вычислите сумму Σ alphaᵢ·yᵢ·(xᵢᵀq)² для квадратичного ядра.',
     'float(np.sum(alpha * y * (X @ q) ** 2))',
     'Найдите скалярные произведения X @ q, возведите их в квадрат, умножьте на alpha * y и просуммируйте.',
     {'gen': {'X': ('mat_int', 3, 2, -3, 5), 'y': ('vec_signs', 3), 'alpha': ('vec_float', 3, 1, 9, 10), 'q': ('vec_int', 2, -3, 5)},
      'steps': 'Алгоритм:\n1. Вычислите вектор скалярных произведений s = X @ q.\n2. Возведите элементы s в квадрат для получения значений ядра.\n3. Умножьте на alpha * y и просуммируйте по опорам.',
      'checkpoint': [('скалярные произведения', 'X @ q')],
      'diagnose': [
          ('float(np.sum(alpha * (X @ q) ** 2))', 'Забыли умножить слагаемые на метки классов y.'),
          ('float(np.sum(alpha * y * (X @ q)))', 'Забыли возвести скалярное произведение в квадрат для полиномиального ядра степени 2.'),
      ]}))
add('04.05','Рассчитываем значения гауссова RBF-ядра.',
    ('У двух точек квадрат расстояния равен {d}, параметр RBF γ={h}. Найдите показатель экспоненты.','-d*h','Показатель неположительный.',
     {'diagnose': [('d*h', 'В показателе RBF-ядра должен стоять знак минус.')]}),
    ('У двух точек квадрат расстояния равен {d}, параметр RBF γ={h}. Вычислите значение RBF-ядра K.','math.exp(-d*h)','Не возводите готовый квадрат расстояния в квадрат ещё раз.'),
    ('Даны матрицы объектов X = {X} и Z = {Z}, а также параметр ширины h = {h} (γ = h). Вычислите матрицу RBF-ядра Kᵢⱼ = exp(−h‖xᵢ − zⱼ‖²) и верните среднее её элементов.',
     'float(np.mean(np.exp(-h * np.sum((X[:, None, :] - Z[None, :, :]) ** 2, axis=2))))',
     'Постройте матрицу попарных квадратов расстояний между строками X и Z, примените exp(−h·d²) и усредните.',
     {'gen': {'X': ('mat_int', 3, 2, -3, 4), 'Z': ('mat_int', 2, 2, -3, 4)},
      'steps': 'Алгоритм:\n1. Вычислите попарные разности X[:, None, :] − Z[None, :, :].\n2. Просуммируйте квадраты разностей по оси координат (axis=2).\n3. Вычислите exp(−h * dist2) и найдите среднее по всей матрице.',
      'checkpoint': [('сумма квадратов расстояний', 'float(np.sum((X[:, None, :] - Z[None, :, :]) ** 2))')],
      'diagnose': [
          ('float(np.mean(np.exp(-h * np.linalg.norm(X[:, None, :] - Z[None, :, :], axis=2))))', 'В показателе RBF-ядра использовано обычное расстояние вместо квадрата расстояния.'),
          ('float(np.mean(np.exp(-np.sum((X[:, None, :] - Z[None, :, :]) ** 2, axis=2))))', 'В показателе RBF-ядра забыт параметр ширины h.'),
          ('float(np.sum(np.exp(-h * np.sum((X[:, None, :] - Z[None, :, :]) ** 2, axis=2))))', 'Найдена сумма элементов матрицы ядра вместо среднего.'),
      ]}))
add('04.08','Прогноз {a}, ответ {b}, полуширина ε={h}.',
    ('Абсолютный остаток?','abs(a-b)','Знак отклонения не важен.'),
    ('Потеря SVR?','max(0,abs(a-b)-h)','Внутри трубки штрафа нет.'),
    ('При C={d} и новой ε={p} вычислите вклад в штраф.','d*max(0,abs(a-b)-p)','Используйте новую полуширину.'))
# 05
add('04.06','В RVM коэффициент объекта равен λ={h}, а его дисперсия α={p}.',
    ('Найдите слагаемое регуляризатора ½(ln α + λ²/α).','(math.log(p)+h*h/p)/2','Сложите логарифм дисперсии и отношение квадрата коэффициента к дисперсии.'),
    ('Если менять дисперсию при том же λ, при какой α слагаемое ½(ln α + λ²/α) минимально?','h*h','Приравняйте нулю производную по α.'),
    ('У SVM {a} опорных объектов, у RVM {b} релевантных. Найдите отношение числа опорных к числу релевантных объектов.','a/b','Разделите число опорных на число релевантных.'))
add('04.09','Цена завышенного прогноза C₊={a}, заниженного C₋={b}. Ошибка прогноза ε={z}.',
    ('Найдите уровень квантили q=C₋/(C₋+C₊).','b/(a+b)','Доля цены нехватки в сумме цен.',
     {'diagnose': [('a/(a+b)', 'Перепутаны числители: уровень квантили равен C₋/(C₋+C₊), а не C₊/(C₋+C₊).')]}),
    ('Найдите потерю ℒ(ε) с весами C₊ и C₋.','a*z if z>0 else -b*z','При положительной ошибке прогноз завышен.',
     {'diagnose': [('-a*z if z>0 else b*z', 'Знак потери должен быть неотрицательным.')]}),
    ('Найдите функцию Мешалкина b(1−e^(−ε²/b)) при b={d}.','d*(1-math.exp(-z*z/d))','Подставьте квадрат ошибки в показатель.'))
add('04.10','Объект имеет отступ M={z}.',
    ('Найдите потерю SVM (1−M)₊.','max(0,1-z)','При M ≥ 1 потеря нулевая.'),
    ('Найдите логистическую потерю log₂(1+e^(−M)).','math.log2(1+math.exp(-z))','Сначала экспонента, затем логарифм по основанию 2.',
     {'diagnose': [('math.log1p(math.exp(-z))', 'Использован натуральный логарифм ln вместо log₂ (не хватает множителя 1/ln 2).')]}),
    ('При C={d} ширина полосы SVM равна 2/‖w‖ и ‖w‖={a}. Найдите ширину.','2/a','Ширина обратно пропорциональна норме.'))
add('05.01','Правило охватило {a} положительных и {b} отрицательных объектов. Ещё {c} положительных оно не охватило.',
    ('Сколько объектов покрыто?','a+b','Учитывайте оба класса.'),
    ('Вычислите долю покрытых положительных среди всех положительных.','a/(a+c)','В знаменателе все объекты целевого класса.',
     {'diagnose': [('a/(a+b)', 'Вычислена точность покрытия (доля среди покрытых) вместо полноты.')]}),
    ('После добавления условия потеряли один положительный и два отрицательных объекта. Найдите новую точность правила.','(a-1)/(a+b-3)','Конъюнкция сужает покрытие.'))
add('05.02','Сравниваем логические правила по числам покрытых положительных (p) и отрицательных (n) объектов.',
    ('Правило A покрывает ({a},{b}) объектов классов + и −. Найдите p−2n для A.','a-2*b','Штраф применяется к отрицательным.'),
    ('Правило B покрывает на {d} положительных и на 1 отрицательный больше, чем A. При каком C правила равны по p−Cn?','d','Сравните приращение положительных и отрицательных.'),
    ('Для набора правил заданы векторы положительных p_vec = {p_vec} и отрицательных n_vec = {n_vec} покрытий. Найдите максимум линейного критерия p − c·n при штрафе c = {c}.',
     'float(np.max(p_vec - c * n_vec))',
     'Вычислите разность p_vec − c * n_vec для каждого правила и выберите максимум.',
     {'gen': {'p_vec': ('vec_pos', 4, 2, 18), 'n_vec': ('vec_pos', 4, 1, 10)},
      'steps': 'Алгоритм:\n1. Умножьте вектор отрицательных покрытий n_vec на штраф c.\n2. Вычтите полученный вектор из p_vec.\n3. Возьмите максимальное значение по всем правилам.',
      'checkpoint': [('среднее критерия', 'float(np.mean(p_vec - c * n_vec))')],
      'diagnose': [
          ('float(np.max(p_vec + c * n_vec))', 'Отрицательные объекты должны вычитаться со штрафом c, а не прибавляться.'),
          ('float(np.max(p_vec - n_vec))', 'Штраф за отрицательные объекты не умножен на коэффициент c.'),
          ('float(np.mean(p_vec - c * n_vec))', 'Вычислено среднее критерия вместо максимума по правилам.'),
      ]}))
add('05.04','Количественный признак принимает {n} различных значений. Из элементарных предикатов строят конъюнкции.',
    ('Сколько различных разбиений выборки дают пороги вида [f(x) ≤ d]?','n-1','Порог между двумя соседними значениями даёт одно разбиение.'),
    ('Соседние значения признака равны {a} и {b}. Какой порог выбирают?','(a+b)/2','Берут середину между соседями вариационного ряда.'),
    ('Сколько конъюнкций из одного или двух различных предикатов можно составить из {c} предикатов?','c+c*(c-1)/2','Сложите число одиночных предикатов и число пар.'))
add('05.05','Полное двоичное дерево имеет {n} листьев. Внутренние узлы делят данные на две непустые части.',
    ('Сколько внутренних узлов?','n-1','Каждое ветвление увеличивает число листьев на один.'),
    ('Узел с {a} листьями заменили одним листом. Сколько листьев осталось?','n-a+1','Удалите поддерево и верните один ответ.'),
    ('Поддерево с {a} листьями заменили одним листом. Сколько теперь всего узлов?','2*(n-a+1)-1','Сложите число листьев и внутренних вершин.'))
add('05.06','Оцениваем качество разбиения в узле дерева решений по критерию Джини.',
    ('В узле {n} объектов: {a} класса A и {b} класса B. Найдите неопределённость Джини 4q(1−q) родителя.','4*a*b/(n*n)','В двухклассовом узле Φ=4q(1−q).',
     {'diagnose': [('a*b/(n*n)', 'Пропущен нормирующий множитель 4 в формуле 4q(1−q).'), ('2*a*b/(n*n)', 'Использован множитель 2 вместо 4 в формуле 4q(1−q).')]}),
    ('Из {n} объектов ({a} класса A и {b} класса B) слева после разбиения остался один A. Какова неопределённость Джини правого узла?','4*(a-1)*b/(n-1)**2','Справа на один объект меньше.'),
    ('Разбиение дало 2×2 матрицу счётчиков классов counts = {counts} (строка 0 — левый узел, строка 1 — правый; столбцы — классы). Для примеси Джини Φ = 1 − Σ qₖ² вычислите взвешенную примесь после разбиения.',
     'float(np.sum((counts.sum(axis=1) / counts.sum()) * (1.0 - np.sum((counts / counts.sum(axis=1, keepdims=True)) ** 2, axis=1))))',
     'Найдите доли классов в каждом узле, примесь каждого узла и усредните с весами размеров узлов.',
     {'gen': {'counts': ('mat_cm', 2, 15)},
      'steps': 'Алгоритм:\n1. Вычислите размеры узлов n_child = counts.sum(axis=1) и общий размер N.\n2. Найдите матрицу вероятностей классов по строкам p = counts / n_child[:, None].\n3. Вычислите примеси узлов g = 1 − sum(p², axis=1) и усредните с весами n_child / N.',
      'checkpoint': [('размеры узлов', 'counts.sum(axis=1)'), ('доля левого узла', 'float(counts[0].sum() / counts.sum())')],
      'diagnose': [
          ('float(np.mean(1.0 - np.sum((counts / counts.sum(axis=1, keepdims=True)) ** 2, axis=1)))', 'Взято простое среднее примесей потомков без взвешивания по долям объектов в узлах.'),
          ('float(1.0 - np.sum((counts.sum(axis=0) / counts.sum()) ** 2))', 'Вычислена примесь родительского узла до разбиения вместо взвешенной примеси потомков.'),
      ]}))
add('05.07','Риск дерева R(T)={h}, листьев {n}, штраф за лист α={p}.',
    ('Найдите C_α(T)=R(T)+α|V_лист|.','h+p*n','Добавьте к риску штраф за каждый лист.'),
    ('Ветвь из {a} листьев заменили одним листом. Сколько штрафа сэкономлено?','p*(a-1)','Листьев стало на a−1 меньше.'),
    ('Сколько ячеек в таблице решений небрежного дерева глубины {d}?','2**d','Каждый уровень удваивает число ячеек.'))
add('05.08','Из {n} строк сделали {n} независимых выборов с возвращением.',
    ('Какова вероятность пропустить строку №1 за один выбор?','1-1/n','У каждой строки одинаковая вероятность.'),
    ('Какова вероятность ни разу не выбрать строку №1 за весь бутстрэп?','(1-1/n)**n','События независимы.'),
    ('Найдите ожидаемое число различных строк в подвыборке.','n*(1-(1-1/n)**n)','Просуммируйте вероятности включения по всем строкам.'))
add('05.09','Лес усредняет {n} деревьев. Дисперсия ответа одного дерева равна 1, корреляция между деревьями ρ={p}.',
    ('Найдите дисперсию среднего.','p+(1-p)/n','Используйте σ²(ρ+(1−ρ)/T).'),
    ('К какой дисперсии стремится среднее при бесконечном числе деревьев?','p','Второе слагаемое исчезает.'),
    ('Признаков {a}·{a}. Сколько из них рассматривается в узле при правиле √d?','a','Извлеките корень из числа признаков.'))
# 06
add('06.01','Применяем формулу Байеса для вычисления апостериорных вероятностей.',
    ('P(B)={p}, P(сигнал|B)=0,8. Найдите вероятность B и сигнала одновременно.','p*.8','Используйте правило произведения.'),
    ('P(B)={p}, P(сигнал|B)=0,8, P(сигнал|A)=0,2 (A и B исчерпывают случаи). Найдите полную вероятность сигнала.','p*.8+(1-p)*.2','Сложите вклады обеих причин.'),
    ('Заданы априорные вероятности трёх классов priors = {priors} и правдоподобия наблюдения lik = {lik}. Вычислите апостериорную вероятность первого класса (индекс 0) по формуле Байеса.',
     'float((priors * lik)[0] / np.sum(priors * lik))',
     'Перемножьте априорные вероятности и правдоподобия и нормируйте на сумму по всем классам.',
     {'gen': {'priors': ('vec_prob', 3), 'lik': ('vec_float', 3, 1, 9, 10)},
      'steps': 'Алгоритм:\n1. Вычислите вектор совместных вкладов joint = priors * lik.\n2. Найдите полную вероятность наблюдения sum(joint).\n3. Разделите joint[0] на полную вероятность.',
      'checkpoint': [('совместный вклад класса 0', 'float((priors * lik)[0])'), ('полная вероятность', 'float(np.sum(priors * lik))')],
      'diagnose': [
          ('float((priors * lik)[0])', 'Вычислена совместная вероятность без нормировки на полную вероятность события.'),
          ('float(lik[0] / np.sum(lik))', 'Проигнорированы априорные вероятности классов priors.'),
          ('float(priors[0])', 'Взята априорная вероятность без учёта правдоподобия наблюдения.'),
      ]}))
add('06.02','Апостериорная вероятность отказа {p}. Пропуск стоит {a}, ложная тревога {b}, верные решения бесплатны.',
    ('Риск решения «исправен»?','p*a','Платим только при отказе.'),
    ('Риск решения «отказ»?','(1-p)*b','Ложная тревога возникает при исправном состоянии.'),
    ('При какой вероятности отказа стоимость решений сравняется?','b/(a+b)','Приравняйте риски и выразите вероятность.',
     {'diagnose': [('a/(a+b)', 'Перепутаны цены ошибок в числителе: порог равен b/(a+b), а не a/(a+b).')]}))
add('06.03','В классе {n} строк, бинарный признак встретился {a} раз. Сглаживание α={d}.',
    ('Какова частотная оценка без сглаживания?','a/n','Частоту считают внутри класса.'),
    ('Какова сглаженная вероятность единицы?','(a+d)/(n+2*d)','Псевдонаблюдения прибавляются к обоим исходам.'),
    ('Какой множитель для правдоподобия класса получится после сглаживания, если ошибочно учесть наблюдение единицы дважды?','((a+d)/(n+2*d))**2','Наивная модель перемножает условные вероятности.'))
add('06.04','В одномерной выборке {n} объектов. В окно радиуса {h} попали {a} объектов. Ядро равно 1/2 внутри окна и 0 вне.',
    ('Чему равна сумма значений ядра?','a/2','Каждое ненулевое значение равно половине.'),
    ('Вычислите плотность в центре.','a/(2*n*h)','Разделите сумму на nh.'),
    ('Ширина удвоилась, внутрь попал ещё один объект. Найдите новую плотность.','(a+1)/(4*n*h)','Измените и количество точек, и нормировку.'))
add('06.05','В точке запроса сумма ядер по {a} объектам класса A равна {p}, по {b} объектам класса B равна {h}. Классы оцениваются частотами.',
    ('Найдите оценку P(A)·p̂(x|A) с точностью до общего множителя 1/(nV(h)).','p','Множитель ℓ_A сокращается с частотой класса.'),
    ('Цена ошибки на классе B в {d} раз больше. Найдите λ_B·Γ_B.','d*h','Умножьте сумму ядер класса на цену.'),
    ('Сколько раз нужно обучить классификатор для LOO по выборке из a+b объектов при одном значении h?','a+b','По одному разу на каждый исключённый объект.'))
add('06.10','В выборке {n} значений: {a} из N(0, 1) и {b} выбросов, каждый равен {c}.',
    ('Найдите ожидаемое смещение среднего выборки.','b*c/n','Выбросы вносят свою долю в сумму.'),
    ('Правдоподобия по убыванию заканчиваются значениями {p}, {h}. Найдите скачок между ними.','abs(p-h)','Скачок — разность соседних значений.'),
    ('После отсева выбросов осталось {a} значений. Сколько объектов удалено?','n-a','Вычтите оставшиеся из исходного числа.'))
add('06.08','Два нормальных класса имеют центры {a} и {b}, общую дисперсию {d}, равные доли.',
    ('Где порог LDA?','(a+b)/2','Расстояния до средних равны.'),
    ('Найдите квадрат расстояния Махаланобиса от точки {c} до первого центра.','(c-a)**2/d','Делите на дисперсию.'),
    ('Чему равна разность оценок g₁−g₂ в точке {c}?','((c-b)**2-(c-a)**2)/(2*d)','При равных дисперсиях логарифмы определителей сокращаются.',
     {'diagnose': [('((c-a)**2-(c-b)**2)/(2*d)', 'Перепутан порядок вычитания квадратов расстояний в g₁ − g₂.')]}))
add('06.09','Улучшаем обусловленность ковариационной матрицы диагональной регуляризацией.',
    ('Ковариационная матрица имеет собственные значения {n} и {h}. Чему равно исходное число обусловленности?','n/h','Используйте λmax/λmin.'),
    ('К матрице с собственными значениями {n} и {h} прибавляют {d}I. Найдите новое минимальное собственное значение.','h+d','Диагональная добавка сдвигает весь спектр.'),
    ('Дана 2×2 ковариационная матрица Sigma = {Sigma} и регуляризатор p = {p}. Вычислите число обусловленности матрицы Sigma + p·I (λmax / λmin).',
     'float(np.linalg.cond(Sigma + p * np.eye(len(Sigma))))',
     'Прибавьте p·I к Sigma и найдите отношение наибольшего и наименьшего собственных значений.',
     {'gen': {'Sigma': ('mat_spd2',)},
      'steps': 'Алгоритм:\n1. Сформируйте единичную матрицу I того же размера, что и Sigma.\n2. Постройте регуляризованную матрицу Sigma_reg = Sigma + p * I.\n3. Вычислите число обусловленности матрицы Sigma_reg (или λmax / λmin через собственные значения).',
      'checkpoint': [('след регуляризованной матрицы', 'float(np.trace(Sigma + p * np.eye(len(Sigma))))')],
      'diagnose': [
          ('float(np.linalg.cond(Sigma))', 'Забыли добавить диагональную регуляризацию p·I к матрице Sigma.'),
          ('float(1.0 / np.linalg.cond(Sigma + p * np.eye(len(Sigma))))', 'Перевёрнуто отношение собственных значений: нужно λmax / λmin, а не λmin / λmax.'),
      ]}))
add('06.11','Два класса с долями P(A)={p} и P(B)=1−P(A). В точке x плотности p(x|A)={a} и p(x|B)={b}.',
    ('Найдите P(A)·p(x|A).','p*a','Перемножьте долю класса и правдоподобие.'),
    ('Найдите апостериорную вероятность класса A.','p*a/(p*a+(1-p)*b)','Разделите вклад класса A на сумму вкладов.'),
    ('Цена ошибки на классе A равна {d}. Найдите λ_A·P(A)·p(x|A).','d*p*a','Умножьте вклад класса на цену.'))
# 07
add('07.01','Две группы размеров {a} и {b}. Считаем неупорядоченные пары разных объектов.',
    ('Сколько пар внутри первой группы?','a*(a-1)/2','Пара не зависит от порядка выбора.'),
    ('Сколько межгрупповых пар?','a*b','Один объект берётся из каждой группы.'),
    ('Сколько пар внутри обеих групп суммарно?','(a*(a-1)+b*(b-1))/2','Сложите два числа сочетаний.'))
add('07.02','Считаем центры и внутрикластерный разброс в методе k-средних.',
    ('Кластер из {a} объектов имеет центр {b} на прямой. Найдите сумму исходных координат.','a*b','Среднее умножается на мощность.'),
    ('Кластер из {a} объектов с центром {b} пополнился объектом {c}. Чему равен новый центр?','(a*b+c)/(a+1)','Сначала восстановите сумму.'),
    ('Даны точки X = {X} и два центра кластеров C = {C}. Отнесите каждую точку к ближайшему центру и вычислите суммарную внутрикластерную сумму квадратов расстояний.',
     'float(np.sum(np.min(np.sum((X[:, None, :] - C[None, :, :]) ** 2, axis=2), axis=1)))',
     'Найдите квадраты расстояний до каждого центра, выберите минимум по центрам и просуммируйте по точкам.',
     {'gen': {'X': ('mat_int', 5, 2, -5, 6), 'C': ('mat_int', 2, 2, -4, 5)},
      'steps': 'Алгоритм:\n1. Вычислите матрицу квадратов расстояний D2 размера (N, K) между X и C.\n2. Для каждой точки найдите минимум по оси кластеров (axis=1).\n3. Просуммируйте минимальные квадраты расстояний по всем точкам.',
      'checkpoint': [('квадрат расстояния от первой точки до центра 0', 'float(np.sum((X[0] - C[0]) ** 2))')],
      'diagnose': [
          ('float(np.sum(np.min(np.linalg.norm(X[:, None, :] - C[None, :, :], axis=2), axis=1)))', 'Суммированы сами евклидовы расстояния вместо квадратов расстояний.'),
          ('float(np.mean(np.min(np.sum((X[:, None, :] - C[None, :, :]) ** 2, axis=2), axis=1)))', 'Вычислено среднее квадратов расстояний вместо суммы.'),
      ]}))
add('07.03','Выполняем вычисления E-шага и M-шага в EM-алгоритме.',
    ('В смеси с весом первого кластера w₁={p} плотность p₁(x)={a}. Найдите w₁p₁(x).','p*a','Умножьте вес кластера на его плотность.'),
    ('Веса кластеров w₁={p} и w₂=1−w₁, плотности p₁(x)={a} и p₂(x)={b}. Найдите g₁ — вероятность первого кластера на Е-шаге.','p*a/(p*a+(1-p)*b)','Это формула Байеса: вклад кластера, делённый на сумму вкладов.'),
    ('На E-шаге получена матрица вероятностей кластеров gamma = {gamma} для одномерных точек x = {x}. На M-шаге найдите обновлённый центр первого кластера (столбец 0).',
     'float(np.dot(gamma[:, 0], x) / np.sum(gamma[:, 0]))',
     'Усредните координаты x с весами из нулевого столбца матрицы gamma.',
     {'gen': {'gamma': ('mat_resp', 4), 'x': ('vec_int', 4, -4, 10)},
      'steps': 'Алгоритм:\n1. Выберите веса первого кластера g0 = gamma[:, 0].\n2. Вычислите взвешенную сумму g0 · x.\n3. Разделите её на сумму весов sum(g0).',
      'checkpoint': [('сумма вероятностей первого кластера', 'float(np.sum(gamma[:, 0]))')],
      'diagnose': [
          ('float(np.dot(gamma[:, 0], x) / len(x))', 'В знаменателе использовано общее число точек N вместо суммы вероятностей принадлежности кластеру.'),
          ('float(np.dot(gamma[:, 1], x) / np.sum(gamma[:, 1]))', 'Использован второй столбец матрицы gamma (кластер 1) вместо первого (кластер 0).'),
      ]}))
add('07.04','У объекта DBSCAN в ε-окрестности {a} других точек. Сам объект учитывается.',
    ('Какова мощность окрестности?','a+1','Добавьте сам объект.'),
    ('При min_samples={n} сколько соседей ещё нужно, чтобы стать ядром?','n-a-1','Вычтите текущую мощность из порога.'),
    ('Ушли две соседние точки. При каком максимальном min_samples объект ещё останется ядром?','a-1','Проверяется нестрогое неравенство.'))
add('07.05','Расстояния от A и B до C равны {a} и {b}. В A одна точка, в B — {d}. Для каждого пункта исходные расстояния рассчитаны по тому же правилу связи, что и требуемый ответ.',
    ('Найдите связь single после объединения.','min(a,b)','Выберите ближайшую пару.'),
    ('Найдите связь complete.','max(a,b)','Выберите самую далёкую пару.'),
    ('Найдите среднее расстояние между объектами объединённой группы и C.','(a+d*b)/(1+d)','Вклад B пропорционален размеру B.'))
add('07.06','Два кластера U и V размеров |U|={a} и |V|={b} сливаются; третий S имеет размер |S|={c}.',
    ('Найдите α_U для группового среднего.','a/(a+b)','α_U = |U|/|W|, где W = U ∪ V.'),
    ('Найдите β для расстояния между центрами.','-a*b/(a+b)**2','β = −α_U·α_V.',
     {'diagnose': [('a*b/(a+b)**2', 'Коэффициент β в формуле расстояния между центрами должен быть отрицательным.')]}),
    ('Найдите α_U+α_V+β для расстояния между центрами. Выполнено ли условие монотонности (больше или равно 1)? Введите сумму.','1-a*b/(a+b)**2','α_U+α_V = 1, вычтите α_U·α_V.'))
add('07.07','Центр w={a} на прямой, объект x={b}, темп обучения η={h}.',
    ('Центр победил. Найдите новое положение по правилу WTA.','a+h*(b-a)','Сдвиньте центр на долю η к объекту.'),
    ('Центр не победил. Где он окажется по правилу WTA?','a','WTA двигает только победителя.'),
    ('По правилу WTM ядро равно {p}. Найдите новое положение.','a+h*p*(b-a)','Шаг умножается на значение ядра.'))
add('07.08','Из {n} строк размечены {a}. В закреплённой группе все {a} известных точек имеют среднее {d}.',
    ('Какова исходная доля меток?','a/n','Разделите известную часть на всё множество.'),
    ('Сколько объектов могут сменить группу?','n-a','Метки известных объектов фиксированы.'),
    ('Все остальные объекты со средним {c} добавлены в эту группу. Найдите центр.','(a*d+(n-a)*c)/n','Средние объединяйте с учётом размеров.'))
add('07.09','Два класса получили баллы {a} и {b}. Псевдометку принимают по модулю разности нормированных баллов.',
    ('Чему равна сумма исходных баллов?','a+b','Нормировка общая для классов.'),
    ('Чему равен нормированный перевес?','abs(a-b)/(a+b)','Нужен модуль разности долей.'),
    ('К обоим баллам добавили {d}. Найдите новый нормированный перевес.','abs(a-b)/(a+b+2*d)','Разность не изменилась, сумма увеличилась.'))
add('07.10','У неразмеченного объекта s=−{h}, сила TSVM {d}.',
    ('Найдите невзвешенный штраф TSVM.','1-h','Используйте модуль оценки.'),
    ('Какова взвешенная потеря TSVM?','d*(1-h)','Примените коэффициент после hinge.'),
    ('Оценку удвоили. Чему равен новый штраф без множителя?','max(0,1-2*h)','Вычтите удвоенный модуль из единицы и ограничьте снизу нулём.'))
add('07.12','Оцениваем долю объяснённой и потерянной дисперсии в методе главных компонент.',
    ('Собственные значения матрицы FᵀF равны λ₁={n}, λ₂={d}, λ₃=1, остальные нулевые. Чему равна ошибка восстановления ‖GUᵀ−F‖² при m=1?','d+1','Сложите отброшенные собственные значения.'),
    ('Собственные значения матрицы FᵀF равны λ₁={n}, λ₂={d}, λ₃=1, остальные нулевые. Найдите E₁ — долю необъяснённой дисперсии при m=1.','(d+1)/(n+d+1)','Разделите отброшенное на сумму всех λ.'),
    ('Собственные значения матрицы FᵀF заданы массивом eigvals = {eigvals} в произвольном порядке. Найдите долю объяснённой дисперсии при выборе 2 главных компонент.',
     'float(np.sum(np.sort(eigvals)[-2:]) / np.sum(eigvals))',
     'Отсортируйте собственные значения, возьмите два наибольших и разделите их сумму на полную сумму.',
     {'gen': {'eigvals': ('vec_pos', 5, 1, 20)},
      'steps': 'Алгоритм:\n1. Отсортируйте массив eigvals и выберите 2 наибольших значения.\n2. Разделите сумму выбранных 2 компонент на общую сумму массива eigvals.',
      'checkpoint': [('общая сумма собственных значений', 'float(np.sum(eigvals))')],
      'diagnose': [
          ('float(1.0 - np.sum(np.sort(eigvals)[-2:]) / np.sum(eigvals))', 'Вычислена доля необъяснённой дисперсии вместо доли объяснённой.'),
          ('float(np.sum(eigvals[:2]) / np.sum(eigvals))', 'Взяты первые два элемента массива без предварительной сортировки по убыванию.'),
      ]}))
add('07.13','После кластеризации {n} объектов получились группы по одному или два объекта. Число пар внутри кластеров — {a}. В {b} из этих пар оба объекта принадлежат одной исходной группе.',
    ('Какая доля пар внутри кластеров согласована с исходными группами?','b/a','Разделите согласованные пары на все пары внутри кластеров.'),
    ('Сколько всего неупорядоченных пар объектов?','n*(n-1)/2','Число сочетаний из n по 2.'),
    ('Сколько пар объектов попали в разные кластеры?','n*(n-1)/2-a','Вычтите пары внутри кластеров из всех пар.'))
# 08
add('08.01','Объединяем прогнозы базовых алгоритмов с заданными весами.',
    ('Три алгоритма выдали +1, −1 и +1 с весами {a}, {b} и {c}. Найдите взвешенную сумму.','a-b+c','У второго голоса знак минус.'),
    ('Три алгоритма выдали +1, −1 и +1 с весами {a}, {b} и {c}. Найдите нормированную оценку.','(a-b+c)/(a+b+c)','Разделите сумму голосов на сумму весов.'),
    ('Три алгоритма выдали прогнозы (строки матрицы preds = {preds}) с весами w = {w}, истинные ответы y = {y}. Вычислите MSE взвешенного среднего прогноза.',
     'float(np.mean(((w @ preds) / np.sum(w) - y) ** 2))',
     'Усредните строки preds с нормированными весами w и найдите средний квадрат отклонения от y.',
     {'gen': {'preds': ('mat_float', 3, 4, -20, 30, 10), 'w': ('vec_pos', 3, 1, 6), 'y': ('vec_float', 4, -20, 30, 10)},
      'steps': 'Алгоритм:\n1. Нормируйте вектор весов w_norm = w / sum(w).\n2. Вычислите вектор ансамблевых прогнозов p_ens = w_norm @ preds.\n3. Верните среднее квадратов разностей p_ens − y.',
      'checkpoint': [('сумма весов', 'float(np.sum(w))')],
      'diagnose': [
          ('float(np.mean((w @ preds - y) ** 2))', 'Веса алгоритмов w не нормированы на их сумму.'),
          ('float(np.mean((np.mean(preds, axis=0) - y) ** 2))', 'Использовано простое среднее вместо взвешенного среднего с весами w.'),
      ]}))
add('08.02','Отступ объекта M = −{a}. Сравним штрафы гладких аппроксимаций.',
    ('Найдите штраф по кусочно-линейной потере V(M) = (1 − M)₊.','1+a','При отрицательном отступе (1 − M)₊ = 1 + |M|.'),
    ('Найдите штраф по квадратичной потере Q(M) = (1 − M)².','(1+a)**2','Возведите 1 + |M| в квадрат.'),
    ('Найдите натуральный логарифм штрафа экспоненциальной потери E(M) = e^(−M).','a','ln e^(−M) = −M.'))
add('08.03','У слабой модели ошибка ε=1/({d}+1). Ответы ±1, отказов нет.',
    ('Чему равно отношение массы верных к массе неверных?','(1-1/(d+1))/(1/(d+1))','Используйте (1−ε)/ε.'),
    ('Найдите коэффициент AdaBoost.','math.log(d)/2','Нужна половина натурального логарифма.'),
    ('На один из ошибочных объектов приходится доля {h} всей массы ошибок ε. Каким будет вес этого объекта после умножения, до нормировки?','h*math.sqrt(d)/(d+1)','До шага вес равен доле от ε. Для ошибки множитель равен exp(α).'))
add('08.04','После T шагов AdaBoost сумма неотрицательных весов алгоритмов A = {b}. Отступ объекта y·Σαₜbₜ(x) = {c}.',
    ('Найдите нормированный отступ.','c/b','Разделите отступ на сумму весов.'),
    ('Объект учитывается в ν_θ при θ = {h}? Введите 1, если нормированный отступ не больше θ, иначе 0.','1 if c/b<=h else 0','Сравните нормированный отступ с порогом.'),
    ('Найдите сглаженный вес α при N = 0 и n = {n}.','0.5*math.log((1+1/n)/(1/n))','α = ½ ln((1 − N + 1/n)/(N + 1/n)).'))
add('08.05','На шаге градиентного бустинга новая модель приближает антиградиент и уточняет текущий прогноз.',
    ('Для L=(y−F)²/2 при y={a}, F={b} чему равен антиградиент по F?','a-b','Берите производную по F и меняйте знак.',
     {'diagnose': [('b-a', 'Вычислен градиент ∂L/∂F вместо антиградиента −∂L/∂F.')]}),
    ('При L=(y−F)²/2, y={a}, F={b} каков новый прогноз после шага вдоль антиградиента с темпом η={h}?','b+h*(a-b)','Прибавьте часть остатка.',
     {'diagnose': [('b-h*(a-b)', 'Поправка должна прибавляться вдоль антиградиента, а не вычитаться.')]}),
    ('Для квадратичной потери L = ½(y − F)² даны ответы y = {y}, текущий прогноз f = {f}, поправка дерева tree = {tree} и шаг h = {h}. Вычислите среднюю потерю после обновления f + h·tree.',
     'float(0.5 * np.mean((y - (f + h * tree)) ** 2))',
     'Обновите прогнозы f_new = f + h * tree и найдите половину среднего квадрата новых остатков.',
     {'gen': {'y': ('vec_float', 4, -20, 30, 10), 'f': ('vec_float', 4, -20, 30, 10), 'tree': ('vec_float', 4, -15, 15, 10)},
      'steps': 'Алгоритм:\n1. Вычислите обновлённый прогноз f_new = f + h * tree.\n2. Найдите вектор остатков y − f_new.\n3. Верните 0.5 * mean(остатки²).',
      'checkpoint': [('исходная потеря', 'float(0.5 * np.mean((y - f) ** 2))')],
      'diagnose': [
          ('float(np.mean((y - (f + h * tree)) ** 2))', 'Забыт множитель ½ в квадратичной функции потерь.'),
          ('float(0.5 * np.mean((y - (f - h * tree)) ** 2))', 'Перепутан знак при обновлении прогноза (вычитание h·tree вместо сложения).'),
          ('float(0.5 * np.mean((y - (f + tree)) ** 2))', 'Поправка дерева добавлена без умножения на темп обучения h.'),
      ]}))
add('08.06','По одному объекту на каждый целочисленный отступ от −{a} до {b}. Интервал отбора M₀ < M ≤ M₁.',
    ('Сколько всего объектов?','a+b+1','Не забудьте нулевой отступ.'),
    ('Сколько попадёт в интервал −{a} < M ≤ 0?','a','Левая граница исключена.'),
    ('Сколько попадёт в интервал −1 < M ≤ {b}?','b+1','Включите ноль и правую границу.'))
add('08.07','Прогноз в точке x по десяти выборкам имеет среднее ā = {a}, истинное значение a* = {b}, дисперсия прогнозов {h}, дисперсия шума {p}.',
    ('Найдите квадрат смещения.','(a-b)**2','Возведите разность среднего прогноза и истины в квадрат.'),
    ('Найдите ожидаемую ошибку в этой точке.','p+(a-b)**2+h','Сложите шум, смещение и разброс.'),
    ('Голосуют T = {n} независимых таких алгоритмов. Найдите разброс композиции.','h/n','При некоррелированных алгоритмах разброс делится на T.'))
add('08.08','Размер таблицы в строках и столбцах равен {n} × {c}. В каждом подпространстве оставляют один случайный признак.',
    ('Сколько разных одномерных подпространств доступно?','math.comb(c,1)','Выбор производится по столбцам.'),
    ('Какова вероятность использовать заданный признак хотя бы раз, если число независимых построений равно {d}?','1-(1-1/c)**d','Удобнее вычислить вероятность ни разу не выбрать его.'),
    ('Без замены отобраны {a} строк и один столбец. Какова вероятность совместного попадания заданной строки и признака при независимом отборе?','a/(n*c)','Перемножьте две вероятности.'))
add('08.09','Смешиваем предсказания экспертов с помощью функции компетентности.',
    ('При g(x) = {p} и ответах экспертов b₁ = {a}, b₂ = {b} найдите ответ смеси.','p*a+(1-p)*b','Сложите ответы с весами g и 1 − g.'),
    ('При g(x) = {p}, ответах b₁ = {a}, b₂ = {b} и цели y = {c} найдите квадратичную потерю смеси.','(p*a+(1-p)*b-c)**2','Возведите отклонение от y в квадрат.'),
    ('Два эксперта дали прогнозы (строки матрицы B = {B}), шлюз выдал веса первого эксперта g = {g}, истинные ответы y = {y}. Вычислите MSE смеси g·b₁ + (1 − g)·b₂.',
     'float(np.mean((g * B[0] + (1.0 - g) * B[1] - y) ** 2))',
     'Сначала смешайте прогнозы двух строк B с весами g и 1 − g, затем вычислите MSE к y.',
     {'gen': {'B': ('mat_float', 2, 4, -20, 30, 10), 'g': ('vec_float', 4, 1, 9, 10), 'y': ('vec_float', 4, -20, 30, 10)},
      'steps': 'Алгоритм:\n1. Вычислите прогноз смеси pred = g * B[0] + (1 − g) * B[1].\n2. Найдите разности pred − y.\n3. Усредните квадраты разностей по всем объектам.',
      'checkpoint': [('средний вес первого эксперта', 'float(np.mean(g))')],
      'diagnose': [
          ('float(np.mean(g * (B[0] - y) ** 2 + (1.0 - g) * (B[1] - y) ** 2))', 'Вычислена взвешенная сумма потерь экспертов (правая часть неравенства выпуклости) вместо потери прогноза смеси.'),
          ('float(np.mean(((1.0 - g) * B[0] + g * B[1] - y) ** 2))', 'Веса g и (1 − g) применены к экспертам в обратном порядке.'),
      ]}))
add('08.10','Композиция из T = {n} базовых алгоритмов с дисперсией ответа {h}; попарная ковариация ответов {p}·{h}.',
    ('Найдите разброс простого голосования.','h/n+(n-1)/n*p*h','var/T + (T − 1)/T · cov.'),
    ('Найдите предел разброса при T → ∞.','p*h','Первое слагаемое стремится к нулю.'),
    ('Во сколько раз разброс композиции меньше разброса одного алгоритма?','h/(h/n+(n-1)/n*p*h)','Разделите var на разброс голосования.'))
# 11
add('11.01','Входы (1,0), веса ({a},{b}), смещение {z}. Активация — порог s>0.',
    ('Найдите s до активации.','a+z','Второй вход обнулён.'),
    ('Второй вход стал единицей. Каков новый s?','a+b+z','Добавьте второй вклад.'),
    ('При обоих единичных входах какое максимальное целое смещение оставляет выход выключенным?','-a-b','Нулевой вход в порог не вызывает активации.'))
add('11.02','Подсчитываем число обучаемых параметров в многослойной полносвязной сети.',
    ('В сети {a} → {b} → {d} сколько весов без смещений в первом слое?','a*b','В каждом из b нейронов по a весов.'),
    ('В сети {a} → {b} → {d} сколько параметров у выходного слоя с учётом смещений?','(b+1)*d','Каждый выход получает все b активаций.'),
    ('Полносвязная сеть задана размерами слоёв layers = {layers} (вход и выходы всех слоёв). У каждого нейрона скрытых и выходного слоёв есть смещение. Найдите общее число обучаемых параметров.',
     'float(np.sum((layers[:-1] + 1) * layers[1:]))',
     'Для каждой пары соседних слоёв умножьте (входы + 1) на число выходов и просуммируйте по слоям.',
     {'gen': {'layers': ('vec_layers',)},
      'steps': 'Алгоритм:\n1. Сформируйте массив входных размерностей layers[:-1] и выходных layers[1:].\n2. Для каждого слоя посчитайте (in_dim + 1) * out_dim.\n3. Сложите количества параметров по всем слоям.',
      'checkpoint': [('параметры первого слоя', 'int((layers[0] + 1) * layers[1])')],
      'diagnose': [
          ('float(np.sum(layers[:-1] * layers[1:]))', 'Посчитаны только веса связей без учёта параметров смещения (bias).'),
          ('float(np.sum(layers[:-1] * (layers[1:] + 1)))', 'Смещение прибавлено не к входной размерности слоя (in + 1), а к выходной.'),
      ]}))
add('11.03','Вычисляем градиенты методом обратного распространения ошибки для квадратичной потери L=(p−y)²/2.',
    ('Выход сигмоиды p={p}, цель y=1, потеря L=(p−y)²/2. Найдите ∂L/∂p.','p-1','Производная по выходу до учёта активации.',
     {'diagnose': [('1-p', 'Знак производной (p − y) при y = 1 отрицателен, так как p < 1.')]}),
    ('Выход сигмоиды p={p}, цель y=1, потеря L=(p−y)²/2. Вычислите δ=∂L/∂s, где s — вход сигмоиды.','(p-1)*p*(1-p)','Используйте σ′=p(1−p).'),
    ('Для батча объектов даны входы X = {X}, выходы сигмоиды p_vec = {p_vec} и цели y_vec = {y_vec}. Найдите евклидову норму среднего градиента по вектору весов.',
     'float(np.linalg.norm(((p_vec - y_vec) * p_vec * (1.0 - p_vec)) @ X / len(y_vec)))',
     'Вычислите локальные ошибки delta = (p − y)·p·(1 − p), умножьте на X, усредните по батчу и возьмите L2-норму.',
     {'gen': {'X': ('mat_int', 4, 2, -3, 5), 'p_vec': ('vec_float', 4, 1, 9, 10), 'y_vec': ('vec_bin', 4)},
      'steps': 'Алгоритм:\n1. Найдите вектор ошибок delta = (p_vec − y_vec) * p_vec * (1 − p_vec).\n2. Вычислите средний градиент по весам: (delta @ X) / len(y_vec).\n3. Возьмите евклидову норму полученного градиента.',
      'checkpoint': [('среднее delta', 'float(np.mean((p_vec - y_vec) * p_vec * (1.0 - p_vec)))')],
      'diagnose': [
          ('float(np.linalg.norm((p_vec - y_vec) @ X / len(y_vec)))', 'В правиле цепочки пропущена производная сигмоиды p·(1 − p).'),
          ('float(np.linalg.norm(((p_vec - y_vec) * p_vec * (1.0 - p_vec)) @ X))', 'Вычислен суммарный градиент по батчу вместо среднего (забыли деление на размер батча).'),
      ]}))
add('11.05','У связи вес w = {a}/10, вторая производная Q по этому весу {b}, первая производная в минимуме равна нулю. У второй связи вес {c}/10 и вторая производная {h}.',
    ('Найдите значимость S первой связи.','.5*b*(a/10)**2','S = ½·Q″·w².'),
    ('Найдите значимость второй связи.','.5*h*(c/10)**2','Та же формула для второй связи.'),
    ('Значимость признака равна сумме значимостей его связей. Найдите её, если обе связи выходят из одного признака.','.5*b*(a/10)**2+.5*h*(c/10)**2','Сложите значимости.'))
add('11.06','При inverted dropout вероятность отключения {p}. Активация до маски {a}.',
    ('Какова вероятность сохранить нейрон?','1-p','Маска бинарная.'),
    ('Чему равен выход сохранённого нейрона при обучении?','a/(1-p)','Нормировка компенсирует прореживание.',
     {'diagnose': [('a*(1-p)', 'Выход нужно делить на (1 − p), а не умножать на него.')]}),
    ('Найдите дисперсию выхода после маски при фиксированном входе.','a*a*p/(1-p)','Из второго момента вычтите квадрат среднего.'))
add('11.07','Выполняем двумерную свёртку без дополнения границ.',
    ('Квадратное изображение со стороной {n}, ядро 3×3. Какова сторона карты при шаге 1?','n-2','Последнее окно должно поместиться целиком.'),
    ('Квадратное изображение со стороной {n}, ядро 3×3. Сколько чисел в карте при шаге 1?','(n-2)**2','Площадь квадрата равна квадрату стороны.'),
    ('Дано изображение img = {img} (4×4) и ядро ker = {ker} (3×3), шаг 1, без дополнения границ. Вычислите карту признаков (2×2) и найдите её максимальный элемент.',
     'float(np.max(np.einsum("ijkl,kl->ij", np.lib.stride_tricks.sliding_window_view(img, ker.shape), ker)))',
     'Постройте скользящие окна 3×3 по img, сверните их с ядром ker и верните максимум карты.',
     {'gen': {'img': ('mat_int', 4, 4, 0, 5), 'ker': ('mat_int', 3, 3, -2, 3)},
      'steps': 'Алгоритм:\n1. Извлеките все окна 3×3 из матрицы img (например, через sliding_window_view).\n2. Вычислите поэлементное произведение каждого окна с ker и сумму (или einsum).\n3. Верните максимальное значение в полученной 2×2 карте признаков.',
      'checkpoint': [('значение левого верхнего элемента карты', 'float(np.sum(img[:3, :3] * ker))')],
      'diagnose': [
          ('float(np.sum(np.einsum("ijkl,kl->ij", np.lib.stride_tricks.sliding_window_view(img, ker.shape), ker)))', 'Найдена сумма карты признаков вместо максимального элемента.'),
          ('float(np.mean(np.einsum("ijkl,kl->ij", np.lib.stride_tricks.sliding_window_view(img, ker.shape), ker)))', 'Найдено среднее карты признаков вместо максимального элемента.'),
      ]}))
add('11.08','Число соседей узла равно {a}, среднее их значений равно {b}. Сам узел имеет значение {c}.',
    ('Найдите сумму соседних значений.','a*b','Восстановите сумму из среднего.'),
    ('Усредните соседей вместе с самим узлом.','(a*b+c)/(a+1)','Учитывается петля.'),
    ('Вклад самого узла удвоен. Найдите среднее с новой нормировкой.','(a*b+2*c)/(a+2)','Изменяется и суммарный вес.'))
add('11.10','Изначально c₀={a}, вентиль забывания f={p}, новых записей нет.',
    ('Чему равно c₁?','a*p','Сохраните долю f.'),
    ('Чему равно состояние через {d} тактов?','a*p**d','Каждый такт умножает состояние на f.'),
    ('Найдите производную c после T = {d} шагов по общему для всех шагов параметру f.','a*d*p**(d-1)','Дифференцируйте степень с общим для всех тактов параметром.'))
add('11.11','Длина строки в токенах равна {n}. Окно симметрично и имеет радиус 1, край не дополняется. Рассматриваем упорядоченные пары.',
    ('Возьмите первые токены в каждой копии строки. Сколько пар они дадут как центры, если копий {d}?','d','Каждый левый край имеет одного соседа.'),
    ('Сколько упорядоченных пар в одной строке?','2*(n-1)','Каждый стык порождает два направления.'),
    ('При радиусе 2 сколько упорядоченных пар в строке?','4*n-6','Добавьте пары через один токен в обоих направлениях.'))
add('11.12','Полносвязная сеть: {d} входа, два скрытых слоя по {a} нейронов, один выход. У каждого нейрона своё смещение.',
    ('Сколько параметров у первого скрытого слоя?','(d+1)*a','Каждый из a нейронов получает d входов и смещение.'),
    ('Сколько параметров у второго скрытого слоя?','(a+1)*a','Входами служат a выходов первого слоя.'),
    ('Сколько параметров во всей сети?','(d+1)*a+(a+1)*a+a+1','Добавьте выходной нейрон с a весами и смещением.'))

def harness(key, seed):
    inputs = []
    for i in range(500):
        q, expected, _, _ = problem(key, seed + i, 2)
        if any(matches(expected, y) for _, y in inputs):
            continue
        inputs.append((q['variables'], expected))
        if len(inputs) == 4:
            break
    if len(inputs) < 4:
        raise ValueError('Мало разных вариантов')
    inputs = inputs[1:] + inputs[:1]
    return f'''from solution import solve
import math
import numpy as np
for values, expected in {inputs!r}:
    call_values = {{k: np.array(v) if isinstance(v, list) else v for k, v in values.items()}}
    result = solve(**call_values)
    if isinstance(result, bool) or not isinstance(result, (int, float, np.number)) or not math.isfinite(float(result)) or not math.isclose(float(result), expected, abs_tol=5.1e-5, rel_tol=1e-6):
        raise ValueError(f"Проверьте формулу при {{values}}. Функция вернула {{result}}.")
print("Проверены четыре набора. Ответ для вашего варианта")
print(float(result))
'''


add('01.05','Полином степени {a} включает свободный член. На обучении MSE={h}, на проверке MSE={b}.',
    ('Сколько коэффициентов подбирают?','a+1','Считайте и нулевую степень.'),
    ('На сколько проверочная ошибка выше обучающей?','b-h','Сравните ошибки в одинаковых единицах.'),
    ('Степень повысили до {n}. Сколько коэффициентов добавилось?','n-a','Свободный член есть в обеих моделях.'))

add('02.05','У объекта сила {a}, отклик ядра {h}, у конкурента суммарный голос {b}.',
    ('Найдите вклад объекта.','a*h','Умножьте силу на отклик.'),
    ('Вычислите отступ с учётом только этих голосов.','a*h-b','Вычтите голос конкурента.'),
    ('Силу увеличили на {d}. Какова прибавка к отступу?','d*h','Меняется только сила объекта.'))

add('03.02','Градиент строки равновероятно равен {a} или {b}. Размер независимого пакета {d}.',
    ('Чему равно ожидание одной компоненты?','.5*(a+b)','Два равных веса.'),
    ('Чему равна дисперсия среднего пакета?','(a-b)**2/(4*d)','Дисперсию одного значения разделите на размер пакета.'),
    ('Размер пакета удвоили. Сколько теперь обращений для {c} шагов?','2*d*c','При каждом шаге читается новый пакет.'))

add('03.04','Потеря ax²/2 с a={a}. Старт x={b}, шаг η={h}.',
    ('Чему равна производная в начале?','a*b','Производная квадрата даёт 2x.'),
    ('На какое число умножается координата за шаг?','1-a*h','Вынесите x за скобки.'),
    ('Укажите верхнюю границу устойчивого положительного шага, сама граница исключена.','2/a','На границе множитель равен −1.'))

add('03.10','Из {n} исправных устройств тревога у {a}. Из {b} неисправных пропущено одно.',
    ('Найдите FPR.','a/n','Знаменатель — все исправные.'),
    ('Найдите TPR.','(b-1)/b','Исключите пропуск.'),
    ('Порог стал строже и убрал одну ложную тревогу. Найдите новую FPR.','(a-1)/n','Состав отрицательного класса прежний.'))

add('03.12','Нормальное априорное распределение веса имеет центр 0 и стандартное отклонение {a}. Кандидат w={b}.',
    ('Чему равна дисперсия?','a*a','Возведите отклонение в квадрат.'),
    ('Чему равен штраф в отрицательном логарифме без константы?','.5*(b/a)**2','Разделите квадрат веса на две дисперсии.'),
    ('Теперь заменили распределение на Лапласа с масштабом {d}. Чему равен штраф?','b/d','Разделите модуль веса на масштаб.'))

add('04.07','Два одинаковых признака имеют веса {a} и {b}.',
    ('Чему равна L1-норма?','abs(a)+abs(b)','Сложите модули весов.'),
    ('Чему равен квадрат L2-нормы?','a*a+b*b','Сложите квадраты.'),
    ('Сохранили сумму, разделив поровну. На сколько уменьшился квадрат L2-нормы?','(a-b)**2/2','Вычтите удвоенный квадрат среднего.'))

add('05.03','Измеряем информацию и энтропию распределений в битах.',
    ('Вероятность события равна 2 в степени −{a}. Сколько бит сообщает событие?','-math.log2(2**(-a))','Возьмите отрицательный двоичный логарифм.',
     {'diagnose': [('-math.log(2**(-a))', 'Использован натуральный логарифм ln вместо двоичного log₂ (не хватает множителя 1/ln 2).')]}),
    ('Классы равновероятны; вопрос выделяет две чистые группы, поровну делящие долю {p}, а в остатке классы равновероятны. Какова условная энтропия в битах?','1-p','Чистая группа даёт ноль.'),
    ('Задано распределение вероятностей четырёх классов probs = {probs}. Вычислите энтропию Шеннона в битах −Σ p·log₂(p).',
     'float(-np.sum(probs * np.log2(probs)))',
     'Умножьте каждую вероятность на её двоичный логарифм, сложите и смените знак.',
     {'gen': {'probs': ('vec_prob', 4)},
      'steps': 'Алгоритм:\n1. Вычислите двоичный логарифм log2(probs) для каждой вероятности.\n2. Перемножьте probs и log2(probs) поэлементно.\n3. Просуммируйте и возьмите с обратным знаком.',
      'checkpoint': [('максимальная вероятность', 'float(np.max(probs))')],
      'diagnose': [
          ('float(-np.sum(probs * np.log(probs)))', 'Использован натуральный логарифм ln вместо двоичного log₂ (не хватает множителя 1/ln 2).'),
          ('float(np.sum(probs * np.log2(probs)))', 'Потерян знак минус перед суммой энтропии.'),
      ]}))

add('06.06','Оцениваем параметры многомерного нормального распределения методом максимального правдоподобия.',
    ('В одном классе две точки ({a}, 0) и ({b}, {c}). Найдите среднее по первой координате.','(a+b)/2','Центр — среднее двух значений.'),
    ('В одном классе две точки ({a}, 0) и ({b}, {c}). Найдите дисперсию первой координаты с делителем 2.','(a-b)**2/4','Отклонения от центра противоположны.'),
    ('Дана матрица выборки X = {X} (строки — объекты, столбцы — признаки). Вычислите выборочную ковариационную матрицу методом максимального правдоподобия (делитель n, bias=True) и найдите её след.',
     'float(np.trace(np.cov(X, rowvar=False, bias=True)))',
     'Постройте ковариационную матрицу признаков с bias=True и сложите её диагональные элементы.',
     {'gen': {'X': ('mat_int', 5, 2, -5, 8)},
      'steps': 'Алгоритм:\n1. Вычислите ковариационную матрицу по столбцам-признакам (rowvar=False) с делителем n (bias=True).\n2. Возьмите сумму диагональных элементов (след матрицы).',
      'checkpoint': [('среднее признаков', 'X.mean(axis=0)')],
      'diagnose': [
          ('float(np.trace(np.cov(X, rowvar=False, bias=False)))', 'Использован делитель n − 1 (bias=False) вместо оценки максимального правдоподобия с делителем n (bias=True).'),
          ('float(np.trace(np.cov(X, rowvar=True, bias=True)))', 'Перепутана ось признаков (rowvar=True вместо rowvar=False).'),
      ]}))

add('06.07','Два нормальных класса имеют нулевые центры, равные доли и стандартные отклонения 1 и {a}. Рассмотрим x={b}.',
    ('Квадрат расстояния Махаланобиса до второго центра?','(b/a)**2','Нормируйте координату на отклонение.'),
    ('Теперь возьмите x=0. Чему равно отношение плотности первого класса к плотности второго?','a','Высота обратно пропорциональна масштабу.'),
    ('Найдите логарифм отношения плотностей второго к первому при данном x.','.5*b*b*(1-1/a**2)-math.log(a)','Сложите разность квадратичных вкладов и поправку масштаба.'))

add('07.11','Для класса B задана доля {h}. Средняя вероятность B по модели равна {p}. Для энтропии используйте натуральный логарифм.',
    ('Чему равна средняя вероятность класса A?','1-p','Сумма равна единице.'),
    ('Какова перекрёстная энтропия?','-h*math.log(p)-(1-h)*math.log(1-p)','Используйте целевые доли как веса.',
     {'diagnose': [('-h*math.log2(p)-(1-h)*math.log2(1-p)', 'По условию требуется натуральный логарифм ln, а не двоичный log₂.')]}),
    ('Модель стала равномерной. Найдите KL от цели к новой модели.','h*math.log(2*h)+(1-h)*math.log(2*(1-h))','Сложите взвешенные логарифмы отношений.'))


add('11.04','Входы независимы с единичным вторым моментом, центрированные независимые веса имеют дисперсию {h}. Число входов {a}. Смещения нет. Распределение суммы симметрично.',
    ('Второй момент до активации?','a*h','Сложите моменты вкладов.'),
    ('Второй момент после ReLU?','.5*a*h','Остаётся положительная половина.'),
    ('Какую дисперсию весов выбрать для единичного второго момента после ReLU, если изменить число входов на {n}?','2/n','Решите уравнение для масштаба.'))

add('11.09','Рассмотрим упрощённую рекурсию без tanh. Пусть hₜ = w hₜ₋₁, w = {p}, h₀ = {a}.',
    ('Чему равно первое состояние?','a*p','Умножьте на вес.'),
    ('Найдите производную hₜ по h₀ для t = {d}.','p**d','Перемножьте локальные множители.'),
    ('Найдите производную hₜ по общему весу w для t = {d}.','a*d*p**(d-1)','Вес повторяется во всех переходах.'))


