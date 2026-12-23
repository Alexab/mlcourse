"""Independent examples and invariants from the course review, one per dynamic page.

The default tolerance covers rounded display values. Wider tolerances are
explicit for fitted classifiers, rounded probabilities and numerical integration.
"""

from math import exp, hypot, log, log1p, log2, pi, sqrt, tanh

import numpy as np
import pytest
from scipy.special import expit
from scipy.stats import hypergeom

from mlcourse import courseware as c


@pytest.mark.parametrize("k", [key for key, unit in c.UNITS.items() if unit.get("interactive", True)])
def test_lesson_math(k):
    checks = []
    m = c.model(k)
    st = m.create({}, seed=0)
    zz = m.evaluate(st)
    end = min(m.steps, zz.get("stepLimit", m.steps))
    data = [zz] + [m.evaluate(m.apply(st, {"t": i})) for i in sorted({end // 2, end} - {0})]
    for a in data:
        i = a["state"]["t"]
        b = data[-1]
        p = a["state"]["params"]
        r = a["rows"]
        w = b.get("rows", [])
        v = a["metrics"]
        f = b["metrics"]
        first = r[0] if r else []

        def eq(name, x, y, tol=2e-6):
            checks.append(name)
            np.testing.assert_allclose(
                x, y, atol=tol, rtol=tol, err_msg=f"{k} · step {a['state']['t']} · {name}"
            )

        def prop(name, v):
            eq(name, True, bool(v))

        def H(j, n):
            return -sum(q * log2(q) for q in (j / n, 1 - j / n) if q)

        def G(j, n):
            return 4 * j * (n - j) / n**2

        if k == "01.01":
            for d in data:
                i, n = map(int, d["metrics"]["Ошибок на графике"].split(" из "))
                eq("Доля ошибок", i / n, d["metrics"]["Доля ошибок на графике"])
        elif k == "01.02":
            eq("Интерполяция", 0, v["MSE на известных точках"])
            eq("Квадрат ошибки по строке", (w[0][2] - w[0][3]) ** 2, w[0][-1])
        elif k == "01.03":
            eq("Ложные и пропущенные", v["Пропусков B"] + v["Ложных B"], v["Ошибок"])
        elif k == "01.04":
            eq("Остаток", [(first[1] - first[2]) ** 2, abs(first[1] - first[2])], [first[4], first[3]])
            prop("MAE² ≤ MSE", v["MAE"] ** 2 <= v["MSE"])
        elif k == "01.05":
            eq("Ошибки выбранной степени", r[i][1:], [v["MSE обучения"], v["MSE валидации"]])
            if not i:
                prop(
                    "Рост сложности",
                    f["MSE обучения"] < v["MSE обучения"] and f["MSE валидации"] > v["MSE валидации"],
                )
        elif k == "01.06":
            eq(
                "Проверено один раз и усреднено",
                [sum(t[2] for t in w), np.mean([t[3] for t in w])],
                [f["Проверено"], f["Средняя MSE"]],
            )
        elif k == "01.07":
            _, tp, fp, fn, tn, _ = next(row for row in r if abs(row[0] - p["p"]) < 1e-6)
            eq("Стоимость тревоги", fp + p["cost"] * fn, v["Цена"])
            eq("Accuracy", (tp + tn) / (tp + tn + fp + fn), v["Accuracy"])
            if not i:
                eq("F1 при всех тревогах", 10 / 17, f["F1"])
        elif k == "01.08":
            eq("Один вопрос на глубину", i + 1, v["Глубина"])
            eq("Фиксированное правило", v["Правило на контроле"], f["Правило на контроле"])
        elif k in ("02.01", "X.01"):
            eq("Взвешенное евклидово расстояние", [hypot(i[1], i[2]) for i in r], [i[3] for i in r])
        elif k in ("02.02", "P.02"):
            for d in data:
                h = d["metrics"]
                t = min(3, d["state"]["t"])
                eq(
                    "Открытые голоса до шага " + str(t),
                    [int(t >= 1), max(0, t - 1)],
                    [h["Открыто A"], h["Открыто B"]],
                )
        elif k == "02.03":
            eq("Доля несовпадений", sum(t[2] != t[3] for t in r) / len(r), v["Ошибка"])
        elif k == "02.04":
            eq("Биквадратное ядро", [(15 / 16) * max(0, 1 - t[2] ** 2) ** 2 for t in r], [i[3] for i in r])
        elif k == "02.05":
            eq("Суммарный заряд", sum(i[2] for i in w), f["Сумма зарядов"])
        elif k == "02.06":
            eq("Число выбранных эталонов", sum(i[3] > 0 for i in w), f["Эталонов"])
        elif k in ("02.07", "X.02"):
            eq(
                "Взвешенное среднее",
                sum(i[1] * i[2] for i in r) / sum(i[2] for i in r),
                v["Надарая — Ватсон"],
            )
        elif k == "02.08":
            eq("Размах минимума контроля", np.ptp([t[2] for t in r]), v["Разброс минимумов по ядрам"])
        elif k == "02.09":
            prop(
                "Неравенство среднего и RMS",
                all(d["metrics"]["MAE"] ** 2 <= d["metrics"]["MSE"] + 1e-7 for d in data),
            )
        elif k == "02.10":
            eq("Минимум по методам", min(t[2] for t in r), v["Ошибка лучшего"])
        elif k == "03.01":
            eq("Норма градиента", hypot(*w[i][3:5]), v["Норма градиента"])
            if i + 1 < len(w):
                eq("Следующий шаг", [w[i][j] - p["eta"] * w[i][j + 2] for j in (1, 2)], w[i + 1][1:3])
        elif k == "03.02":
            eq("Бюджет на объекты", p["batch"] * f["Шаг SG"], f["Обработано объектов"])
        elif k in ("03.03", "03.04"):
            eq("Квадратичная форма", (first[1] ** 2 + 8 * first[2] ** 2) / 2, first[5])
            eq("Компоненты производной", [first[1], 8 * first[2]], first[3:5])
        elif k in ("03.05", "X.03"):
            eq("Геометрический отступ", first[2] / hypot(1, 0.7), first[3])
        elif k in ("03.06", "03.07"):
            eq("Экспоненциальная потеря", exp(-p["m"]), f.get("Экспоненциальная", f.get("Значение")))
        elif k == "03.08":
            eq("Веса ошибочных классификаций", expit(-first[2]), first[3])
        elif k == "03.09":
            eq("Нормировка softmax", np.exp([i[1] for i in r]) / sum(exp(i[1]) for i in r), [i[3] for i in r])
        elif k == "03.10":
            pos = [i[0] for i in r if i[1]]
            neg = [i[0] for i in r if not i[1]]
            eq(
                "AUC по порядку пар",
                np.mean([float(x > y) + 0.5 * (x == y) for x in pos for y in neg]),
                v["AUC"],
            )
        elif k == "03.11":
            eq("Число ненулевых весов на старте", sum(abs(x) > 1e-6 for x in first[1:6]), v["Ненулевых"])
        elif k == "03.12":
            eq("Минимум квадратичной суммы", p["obs"] / (1 + p["scale"] ** -2), v["Минимум по w"])
        elif k == "03.13":
            eq(
                "Остаток ортогонален смещению и x",
                [0, 0],
                [sum(i[4] for i in r), sum(i[0] * i[4] for i in r)],
            )
        elif k == "03.14":
            eq("RSS и критерий", v["RSS"] / 2, v["Q"])
        elif k == "03.15":
            eq("Длина весов", hypot(*r[i][1:3]), v["‖w‖"])
        elif k in ("04.01", "04.03", "X.05"):
            eq(
                "Штраф и ширина",
                2 / v["Ширина"] ** 2 + p["C"] * sum(max(0, 1 - t[1]) for t in r),
                v["Функционал"],
                1e-4,
            )
            if k != "04.01":
                eq("Равенство двойственной и прямой целей", v["Функционал"], v["Двойственная цель"], 1e-4)
        elif k in ("04.02", "04.05", "P.04"):
            eq(
                "Минимум CV",
                min(r, key=lambda x: x[-1])[0],
                v["Лучшее C по CV" if k == "04.02" else "Лучшее γ по CV"],
            )
        elif k == "04.04":
            eq("Явное квадратичное отображение", 2 * first[1] * first[3], first[2] ** 2)
            eq("Сумма вкладов", sum(i[-1] for i in r) + v["b"], v["f"])
        elif k == "04.06":
            eq("Размер базиса", r[i][1], v["Релевантных (RVM)"])
            if not i:
                prop("Прореживание", 0 < f["Релевантных (RVM)"] < v["Релевантных (RVM)"])
        elif k == "04.07":
            eq("Квадрат нормы при одинаковой сумме", first[0] ** 2 + first[1] ** 2, first[3])
        elif k == "04.08":
            eq("Вне трубки", p["C"] * sum(max(0, abs(t[2]) - p["epsilon"]) for t in r), v["Сумма штрафов"])
        elif k == "04.09":
            eq("Уровень квантили", p["cminus"] / (p["cplus"] + p["cminus"]), v["Квантиль q"])
        elif k == "04.10":
            eq("Различение обучения и контроля", first[2], v["Ошибка CV SVM"])
        elif k in ("05.01", "X.07"):
            assert a["columns"][4:8] == ["p−Cn", "J", "p-value", "Ровно p"]
            for row in r:
                pos, neg = row[1:3]
                eq("Точный состав", hypergeom.pmf(pos, 28, 14, pos + neg), row[7])
                eq("Цена ошибки", pos - p["c"] * neg, row[4])
                eq("Доля своих минус доля чужих", (pos - neg) / 14, row[5])
            eq("Точность правила", first[1] / (first[1] + first[2]), first[3])
            eq(
                "Правый хвост гипергеометрического закона",
                hypergeom.sf(first[1] - 1, 28, 14, first[1] + first[2]),
                first[6],
            )
        elif k == "05.02":
            for j in (1, 2):
                positive, negative = map(int, v[f"Правило {j} (p, n)"].split(","))
                assert r[5][0] == "−ln h"
                eq(
                    "Натуральный логарифм",
                    -hypergeom.logpmf(positive, 300, 200, positive + negative),
                    r[5][j],
                )
                eq("Точность правила", positive / (positive + negative), first[j])
        elif k == "05.03":
            eq(
                "Взвешенный выигрыш",
                1 - sum((t[1] + t[2]) * H(t[1], t[1] + t[2]) / 8 for t in r),
                v["Выигрыш"],
            )
        elif k == "05.04":
            prop(
                "Конъюнкция монотонно сужает покрытие",
                all(b[2] <= a[2] and b[3] <= a[3] for a, b in zip(w, w[1:])),
            )
        elif k == "05.05":
            eq("Состав листьев", [t[2] for t in r], [sum(t[3:]) for t in r])
            eq("Ошибки меньшинства в листьях", sum(t[2] - max(t[3:]) for t in w), f["Ошибок на обучении"])
        elif k in ("05.06", "P.05"):
            for fun, j in [(H, 5), (G, 6)]:
                gains = [fun(9, 20) - t[2] / 20 * fun(t[1], t[2]) - t[4] / 20 * fun(t[3], t[4]) for t in r]
                eq("Выигрыш " + fun.__name__, gains[0], r[0][j])
                eq("Лучший порог " + fun.__name__, r[int(np.argmax(gains))][0], 13.5)
        elif k == "05.07":
            eq("Суммарная нечистота листьев", sum(t[3] for t in r), v["R"])
        elif k == "05.08":
            eq("Валидация выбранного дерева", r[i][3], v["Валидация дерева"])
        elif k == "05.09":
            prop("Доли верных", all(0 <= t[j] <= 1 for t in r for j in [1, 2]))
        elif k in ("06.01", "06.02", "X.11"):
            for d in data:
                t = d["rows"]
                mass = [i[1] * i[2] for i in t]
                eq("Полная вероятность и Байес", mass[1] / sum(mass), d["metrics"]["P(B|x)"], 1e-5)
        elif k in ("06.03", "X.12"):
            eq("Нормировка логарифмов", expit(first[4] - first[3]), first[5])
        elif k == "06.04":
            eq("Интеграл на широком окне", 1, v["Площадь на экране"], 0.01)
        elif k == "06.05":
            prop("Доля ошибок LOO", all(0 <= i[1] <= 1 for i in r))
        elif k == "06.06":
            prop("Ковариация удовлетворяет Коши", all(i[4] ** 2 <= i[3] * i[5] + 1e-6 for i in r))
        elif k == "06.07":
            eq("Нормировка приоров", 1, v["P(A)"] + v["P(B)"])
            if not i:
                prop("Одинаковые сферы", v["Граница"] == "прямая")
        elif k in ("06.08", "06.09"):
            prop(
                "Максимальный дискриминант",
                all(
                    d["metrics"]["Прогноз"] == ("A" if d["metrics"]["g(A)"] > d["metrics"]["g(B)"] else "B")
                    for d in data
                ),
            )
        elif k == "06.10":
            prop("После отсева исходная оценка неизменна", v["Среднее"] == f["Среднее"] and f["Удалено"] > 0)
        elif k in ("06.11", "08.10", "11.12"):
            prop("Пределы долей на контроле", all(0 <= i[-1] <= 1 for i in r))
        elif k == "07.01":
            eq("Разбиение по меткам кластеров", len(r), v["Кластеров"])
        elif k in ("07.02", "07.08", "P.07"):
            prop(
                "Невозрастание SSE",
                all(a[1] + 1e-7 >= b[1] for a, b in zip(w, w[1:])) and f["SSE"] <= v["SSE"],
            )
        elif k == "07.03":
            prop("Возрастание логарифма правдоподобия", v["log L"] <= f["log L"])
            eq("Сумма весов смеси", 1, sum(i[1] for i in w))
        elif k == "07.04":
            eq("Ядра по числу соседей", sum(i[1] >= p["m"] for i in r), v["Ядер"])
        elif k == "07.05":
            prop(
                "Высоты слияний single без инверсий",
                all(x[-2] <= y[-2] for x, y in zip(w, w[1:])) and f["Кластеров"] == 1,
            )
        elif k == "07.06":
            eq("Отсутствие инверсий Уорда", 0, v["Инверсий R_t"])
        elif k == "07.07":
            eq("Один победитель на объект", sum(i[1] for i in w), f["Объектов подано"])
        elif k in ("07.09", "P.09"):
            prop(
                "Число меток не уменьшается",
                all(x[1] <= y[1] for x, y in zip(w, w[1:])) and w[-1][1] >= w[0][1],
            )
        elif k == "07.10":
            eq("Аддитивный штраф TSVM", v["По меткам"] + p["gamma"] * v["Штраф неразмеченных"], v["Критерий"])
        elif k == "07.11":
            eq("Функционал XR", first[1] + p["strength"] * first[2], first[3])
        elif k == "07.12":
            eq("Отброшенная доля", 1 - sum(row[2] for row in r[: v["m"]]), v["E_m"])
            eq("Ошибка проекции", sum(row[1] for row in r[v["m"] :]), v["Ошибка восстановления"])
        elif k == "07.13":
            prop("Допустимые ARI", all(-1 <= q <= 1 for t in r for q in t[1:]))
        elif k == "08.01":
            eq("Голосование по строке", sum(first[1:4]), first[-1])
        elif k == "08.02":
            eq("Экспоненциальная оценка", exp(-p["noise"]), first[1])
            eq("Цена шума", r[i][1], v["Штраф шумового объекта"])
        elif k in ("08.03", "X.16", "P.10"):
            err = f["Взвешенная ошибка"]
            eq("Вес пня из ошибки", 0.5 * log((1 - err) / err), f["Последний α"])
            eq("Нормированная масса промахов", 0.5, f["Масса ошибок пня"])
        elif k == "08.04":
            prop("Ошибки при нулевом пороге входят в малые отступы", all(i[1] <= i[3] + 1e-7 for i in r))
        elif k == "08.05":
            eq("Обновление предсказания", first[2] + p["eta"] * v["α_t"] * first[4], first[5])
            eq("Антиградиент квадрата", first[1] - first[2], first[3])
        elif k == "08.06":
            eq("Знаковый отступ пня", w[0][1] * w[0][2], w[0][3])
        elif k == "08.07":
            eq("Разложение MSE", v["Смещение²"] + v["Разброс"] + p["sigma"] ** 2, v["Прямой расчёт"])
        elif k == "08.08":
            prop("Одиночное дерево не зависит от числа участников", np.ptp(first[1:]) == 0)
        elif k == "08.09":
            eq("Доли ответственности", 1, sum(t[-1] for t in r))
        elif k == "11.01":
            eq("Взвешенная сумма", first[0] + first[1] - 0.5, first[3])
        elif k == "11.02":
            eq("Число параметров с порогами", 3 * p["width"] + p["width"] + 1, v["Параметров"])
        elif k in ("11.03", "11.05"):
            eq("Квадратичная потеря XOR", 0.5 * (v["p"] - v["Цель XOR"]) ** 2, v["L"])
        elif k in ("11.04", "11.06"):
            prop("Доля нулей и неотрицательность отклонения", all(0 <= t[3] <= 1 and t[2] >= 0 for t in r))
        elif k in ("11.07", "P.12"):
            eq(
                "Сумма произведений фильтра",
                sum(i[0] * i[1] for i in r),
                v["Ответ" if k == "11.07" else "Отклик"],
            )
        elif k == "11.08":
            prop("Усреднение остаётся в выпуклой оболочке входов", all(0 <= t[2] <= 1 for t in r))
        elif k == "11.09":
            h = 0
            der = 1
            for step in range(i + 1):
                h = tanh(p["w"] * h + int(step == 0))
                der *= (1 - h * h) * (p["w"] if step else 1)
            eq("Состояние и производная", [h, der], [v["Состояние"], v["∂h/∂x₀"]])
        elif k == "11.10":
            eq("Выход LSTM", p["output"] * tanh(v["Состояние"]), v["Выход"])
        elif k == "11.11":
            eq("Сумма вероятностей softmax", 1, sum(t[2] for t in r))
        elif k == "00.01":
            eq("Число после преобразования", float(p["value"]) * p["mul"], float(f["Значение"]))
        elif k == "00.02":
            eq("Длина среза", len(r[2:5]), f["Длина среза"])
        elif k == "00.03":
            eq("Центрирование", first[2] - first[3], first[4])
        elif k == "00.04":
            eq("Несовпадение ID", sum(t[1] != t[4] for t in r), v["Несовпадений"])
        elif k == "X.25":
            eq(
                "Отрицательный логарифм правдоподобия",
                len(r) * log(p["sigma"] * sqrt(2 * pi)) + v["RSS"] / (2 * p["sigma"] ** 2),
                v["−log L"],
            )
        elif k in ("X.04", "P.03"):
            eq("Логистическая потеря", log1p(exp(-first[4])), first[5])
        elif k == "X.06":
            eq("Сигмоида исходного балла", expit(first[0]), first[1])
        elif k == "X.08":
            prop("Суррогат при пропуске", all(t[3] == int(t[1] > 0) for t in r if t[2]))
        elif k == "X.10":
            eq("Выигрыш первого кандидата", 1 - 7 * G(3, 7) / 8, first[5])
        elif k == "X.13":
            lo = r[i - 1][3] if i else 0
            hi = r[i][3] if i < len(r) else lo + max(0.04, 0.12 * lo)
            eq("Высота между слияниями", (hi + lo) / 2, v["Срез"])
        elif k == "X.14":
            prop("Правдоподобие не убывает", all(x[3] <= y[3] + 1e-7 for x, y in zip(w, w[1:])))
        elif k == "X.15":
            prop("Победитель имеет максимум влияния", any(t[3] == 0 and t[4] == 1 for t in w))
        elif k in ("X.19", "X.24"):
            eq(
                "Доля по квадратам сингулярных чисел",
                first[1] ** 2 / sum(i[1] ** 2 for i in r),
                v["Доля дисперсии"],
            )
        elif k == "X.23":
            eq("Сброс нейрона", (1 - first[-1]) * first[2], first[3])
        elif k == "P.01":
            eq("Счётчик букв в первом файле", sum(t.count("a") for t in ["a1", "beta"]), first[-1])
        elif k == "P.06":
            eq("Вероятность из логарифмов", expit(first[4] - first[3]), first[5])
        elif k == "P.08":
            eq("Квадрат нормы дубликатов", first[0] ** 2 + first[1] ** 2, first[-1])
        elif k == "P.11":
            eq("Сигмоида скрытого нейрона", expit(1), v["h₁"])

    assert checks, f"No numeric example for {k}"
    # Exercise the scene contract at the other end of the controls as well.
    for edge in (False, True):
        params = {
            name: (len(field[2]) - 1 if edge else 0) if len(field) == 3 else field[3 if edge else 2]
            for name, field in m.controls.items()
        }
        edge_state = m.create(params, seed=12)
        # A sweep can start at its maximum. Some algorithms discover the
        # last valid iteration only upon reaching convergence or a divergent step.
        last = m.evaluate(m.apply(edge_state, {"t": m.steps}))
        limit = last.get("stepLimit", m.steps)
        assert last["state"]["t"] == limit, (k, params, last["state"], limit)
        for step in sorted({0, limit // 2, limit}):
            z = last if step == limit else m.evaluate(m.apply(edge_state, {"t": step}))
            assert z["state"]["t"] == step and z["formula"] and z["metrics"], (k, params, step)
            for label, value in z["metrics"].items():
                if isinstance(value, (int, float)):
                    assert np.isfinite(value), (k, label, step, value)
            if z["rows"] and z["columns"]:
                assert all(len(row) == len(z["columns"]) for row in z["rows"]), (k, params, step)


@pytest.mark.parametrize(
    "key,field,change,reason",
    [
        ("01.04", "metrics", "result", "MAE"),
        ("02.02", "metrics", "class", "Открытые голоса"),
        ("03.01", "rows", "columns", "Норма градиента"),
        ("08.03", "metrics", "weight", "Вес пня"),
        ("08.05", "rows", "sign", "Антиградиент"),
    ],
)
def test_oracle_detects_mutation(key, field, change, reason, monkeypatch):
    # The scene is freshly computed. Only this test sees the corrupted copy.
    experiment = c.model(key)
    original = experiment.evaluate

    def corrupt(state):
        scene = original(state)
        values = scene[field]
        if change == "result":
            values["MAE"] += 100
        elif change == "class":
            values["Открыто A"] += 1
        elif change == "columns":
            values[0][1], values[0][3] = values[0][3], values[0][1]
        elif change == "weight":
            if values["Последний α"] is not None:
                values["Последний α"] *= 2
        elif change == "sign":
            values[0][3] *= -1
        return scene

    monkeypatch.setattr(experiment, "evaluate", corrupt)
    with pytest.raises(AssertionError, match=reason):
        test_lesson_math(key)


def test_margin_scale():
    # The controls are bounded by 3. Exercise the underlying plane on the same points.
    from mlcourse.experiments.linear import boundary

    def scene(scale):
        return boundary(np.random.default_rng(16), 0, {}, scale, 0.7 * scale, 0.4 * scale)

    a, b = scene(1), scene(100)
    assert a["metrics"]["M"] * 100 == pytest.approx(b["metrics"]["M"])
    np.testing.assert_allclose(a["links"], b["links"])
    np.testing.assert_array_equal(a["heat"]["z"], b["heat"]["z"])
    assert a["metrics"]["M / ‖w‖"] == pytest.approx(b["metrics"]["M / ‖w‖"])


def test_bandwidth_curves():
    m = c.model("02.08")
    scene = m.evaluate(m.apply(m.create(), {"t": 2}))
    x, y, _ = np.array(scene["points"]).T
    # Compare one prediction on all three curves and two kernels.
    for kind in (4, 2):
        z = m.evaluate(m.apply(m.create({"kind": kind}), {"t": 2}))
        assert len(z["lines"]) == 3
        for line, width in zip(z["lines"], (0.1, 1, 3)):
            q, estimate = line["xy"][150]
            dsq = ((x - q) / width) ** 2
            weights = np.exp(-2 * dsq) if kind == 4 else np.maximum(0, 1 - dsq)
            assert estimate == pytest.approx(np.average(y, weights=weights), abs=1e-6)
        assert z["metrics"]["Лучшая h для ядра"] == {4: 0.592, 2: 0.663}[kind]
    # Rectangular windows with even a single missing prediction have no mean over n.
    distances = abs(x[:, None] - x)
    np.fill_diagonal(distances, np.inf)
    lo = distances.min(axis=1).max()
    first = scene["comparison"]["lines"][0]["xy"][0]
    h = round(10 ** first[0], 3)
    assert h > lo
    fitted = [y[d < h].mean() for d in distances]
    assert first[1] == pytest.approx(np.mean((fitted - y) ** 2), abs=1e-7)
    adaptive = m.evaluate(m.apply(m.create({"adapt": 1, "k": 3}), {"t": 2}))
    assert adaptive["state"]["t"] == adaptive["stepLimit"] == 0
    assert len(adaptive["lines"]) == 1
    assert "номером 4" in adaptive["summary"]
