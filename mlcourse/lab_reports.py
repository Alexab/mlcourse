"""Versioned forms for lab reports. Tests of solve and reported measurements are distinct."""
import math
import re

VERSION = 1


def field(key, label, kind="number", low=None, high=None, *, example="", optional=False):
    return dict(key=key, label=label, kind=kind, low=low, high=high,
                example=example, optional=optional)


def count(key, label, minimum=0):
    return field(key, label, "integer", minimum)


def text(key, label, example=""):
    return field(key, label, "text", example=example)


def metric(key, label):
    return field(key, label, low=0, high=1)


def positive(key, label):
    return field(key, label, "positive", low=0)


def lab(prompt, *fields):
    return dict(version=VERSION, prompt=prompt, fields=fields, source="student")


SCHEMAS = {
    "P.01": lab("Сопоставьте пустой файл и файл с пустой строкой. Как это влияет на статистику?",
                count("rows", "Число строк во всех файлах"),
                count("minimum", "Минимум длины"),
                count("maximum", "Максимум длины"),
                field("mean", "Средняя длина", low=0),
                count("letters", "Число латинских строчных a")),
    "P.02": lab("Сравните свой результат с библиотечным. Что изменили веса и выбор k? "
                "Две доли ниже измеряйте на одних блоках Iris при одном k.",
                count("folds", "Блоков кросс-валидации на Iris", 2),
                count("train", "Строк в наименьшей обучающей части", 1),
                count("k", "Число соседей k", 1),
                metric("uniform", "Доля верных, равные голоса"),
                metric("distance", "Доля верных, веса по расстоянию")),
    "P.03": lab("Сравните шаг с SGDClassifier и объясните изменение нормы весов при изменении C.",
                positive("eta", "Шаг η"), field("before", "Средняя потеря до шага", low=0),
                field("after", "Средняя потеря после шага", low=0),
                positive("c1", "Первое C"), field("norm1", "Норма весов при первом C", low=0),
                positive("c2", "Второе C"), field("norm2", "Норма весов при втором C", low=0)),
    "P.04": lab("Сравните готовое ядро и RBF на Iris, затем полиномиальное ядро. "
                "Опишите ошибку на изображении или укажите, что ошибок не было.",
                positive("c", "C для RBF на Iris"), positive("gamma", "γ для RBF"),
                field("fit", "Время обучения RBF, мс", low=0),
                field("predict", "Время прогноза RBF, мс", low=0),
                text("shapes", "Размеры матриц изображений", "80×64 и 60×64"),
                field("noise", "Уровень шума", low=0),
                metric("linear", "Доля верных, LinearSVC"), metric("constant", "Доля верных, константа")),
    "P.05": lab("При каком ограничении дерево стало проще? Сопоставьте глубину и число узлов на Iris.",
                field("threshold", "Граница бинарного разбиения"),
                field("gain", "Выигрыш Джини для двух классов", low=0, high=.5),
                count("depth1", "Глубина первого дерева"), count("nodes1", "Узлов в первом дереве", 1),
                count("depth2", "Глубина второго дерева"), count("nodes2", "Узлов во втором дереве", 1)),
    "P.06": lab("Сравните с GaussianNB. Объясните, почему дублирование признака может повлиять на решение.",
                metric("iris", "Доля совпавших с GaussianNB меток на Iris"),
                metric("synthetic", "Доля совпавших меток на синтетике"),
                count("queries", "Сравниваемых строк при дублировании", 1),
                count("changed", "Изменившихся прогнозов")),
    "P.07": lab("Сравните палитры и разбиения digits. Если силуэт не определён, "
                "оставьте его пустым и поясните причину в выводе.",
                count("colors1", "Цветов в первой палитре", 1), field("mse1", "MSE первой палитры", low=0),
                count("colors2", "Цветов во второй палитре", 1), field("mse2", "MSE второй палитры", low=0),
                *(f for i in range(1, 5) for f in (
                    text(f"method{i}", f"Метод {i} на digits", "k-means" if i == 1 else ""),
                    field(f"ari{i}", f"ARI метода {i}", low=-.5, high=1),
                    field(f"sil{i}", f"Силуэт метода {i}", low=-1, high=1, optional=True)))),
    "P.08": lab("Почему на зависимых столбцах решений может быть несколько? "
                "Сравните регрессоры на одном разбиении power.",
                count("rank", "Ранг матрицы"), field("residual", "Норма остатка", low=0),
                text("split", "Общее разбиение", "Первые 80 % строк для обучения"),
                *(f for i in range(1, 4) for f in (
                    text(f"method{i}", f"Регрессор {i}"), field(f"mse{i}", f"MSE модели {i}", low=0),
                    field(f"r2_{i}", f"R² модели {i}", high=1)))),
    "P.09": lab("Для одной матрицы с известными метками сравните три возрастающих порога. "
                "Считайте ошибки только на принятых строках.",
                count("rows", "Строк в матрице", 1),
                *(f for i in range(1, 4) for f in (
                    field(f"tau{i}", f"Порог {i}", low=0, high=1),
                    count(f"accepted{i}", f"Принято при пороге {i}"),
                    count(f"errors{i}", f"Ошибок при пороге {i}")))),
    "P.10": lab("Почему меняется суммарный вес ошибочных объектов? Сравните с бэггингом на том же контроле.",
                field("error", "Взвешенная ошибка пня до шага", low=0, high=.5),
                field("total", "Сумма весов после шага", low=0),
                metric("mass", "Вес ошибок этого пня после шага"),
                metric("boost", "Доля верных, AdaBoost"), metric("bag", "Доля верных, бэггинг")),
    "P.11": lab("Сравните одну компоненту градиента с численным приближением и объясните результаты на XOR.",
                text("index", "Индексы компоненты W", "0, 1"), positive("step", "Шаг разности"),
                field("analytic", "Производная по формуле"), field("numeric", "Центральная разность"),
                field("delta", "Абсолютное расхождение", low=0),
                text("xor", "Предсказанные классы XOR для 00, 01, 10, 11", "0 1 1 0")),
    "P.12": lab("Сравните карты двух фильтров на digits и качество по одним блокам кросс-валидации.",
                count("h", "Высота первого фильтра", 1), count("w", "Ширина первого фильтра", 1),
                count("height", "Высота карты для изображения 8×8", 1),
                count("width", "Ширина карты", 1),
                text("filters", "Какие фильтры сравнивали", "Границы по горизонтали и вертикали"),
                count("folds", "Число блоков", 2), metric("raw", "Доля верных на исходных признаках"),
                metric("mapped", "Доля верных на откликах")),
}


def validate(unit, summary):
    """Return typed measurements or a label-specific error. Drafts bypass validation."""
    form = SCHEMAS[unit]
    fields = {f["key"]: f for f in form["fields"]}

    def require(ok, name, reason):
        if not ok:
            raise ValueError(f'{fields[name]["label"]} — {reason}')

    if not isinstance(summary, dict) or type(summary.get("_version")) is not int or summary["_version"] != VERSION:
        raise ValueError("Откройте актуальную форму отчёта и заполните результаты.")
    data = {"_version": VERSION}
    for name, f in fields.items():
        raw = summary.get(name)
        value = "" if raw is None else str(raw).strip()
        require(isinstance(raw, (str, int, float, type(None))) and not isinstance(raw, bool)
                and len(value) <= 300, name, "проверьте формат поля.")
        if not value and f["optional"]:
            continue
        require(value, name, "заполните поле.")
        if f["kind"] == "text":
            data[name] = value
            continue
        value = value.replace(",", ".").replace("−", "-")
        require(re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", value),
                name, "введите число без единиц измерения.")
        x = float(value)
        require(math.isfinite(x), name, "нужно конечное число.")
        if f["kind"] == "integer":
            require(x.is_integer() and abs(x) < 2**53, name, "нужно целое число.")
            x = int(x)
        if f["kind"] == "positive":
            require(x > 0, name, "значение должно быть положительным.")
        if f["low"] is not None:
            require(x >= f["low"], name, f'минимум {f["low"]}.')
        if f["high"] is not None:
            require(x <= f["high"], name, f'максимум {f["high"]}.')
        data[name] = x

    d = data
    if unit == "P.01":
        if not d["rows"]:
            for key in ("minimum", "maximum", "mean", "letters"):
                require(d[key] == 0, key, "для файла без строк функция возвращает нули.")
        require(d["maximum"] >= d["minimum"], "maximum", "максимум меньше минимума.")
        require(d["minimum"] <= d["mean"] <= d["maximum"], "mean", "среднее должно лежать между минимумом и максимумом.")
        require(d["rows"] != 1 or d["minimum"] == d["maximum"], "maximum", "для одной строки границы совпадают.")
        if d["rows"]:
            # At least one row attains each extremum. Allow a rounded mean.
            span = d["maximum"] - d["minimum"]
            require(d["minimum"] + span/d["rows"] - .000051 <= d["mean"] <=
                    d["maximum"] - span/d["rows"] + .000051,
                    "mean", "учтите обе крайние длины при подсчёте среднего.")
        require(d["letters"] <= d["rows"] * (d["mean"] + .000051), "letters", "букв больше, чем символов во всех строках.")
    elif unit == "P.02":
        require(d["folds"] <= 150, "folds", "в Iris всего 150 объектов.")
        require(d["train"] <= 150 - math.ceil(150 / d["folds"]), "train",
                "в самом большом проверочном блоке не меньше 150 / числа блоков объектов Iris.")
        require(d["k"] <= d["train"], "k", "соседей больше, чем доступных объектов обучения.")
    elif unit == "P.03":
        require(d["c1"] != d["c2"], "c2", "выберите другое значение C для сравнения.")
    elif unit == "P.04":
        require(re.fullmatch(r"\s*[1-9]\d*\s*[×xх*]\s*64(?:\s*(?:и|[,;/])\s*|\s+)[1-9]\d*\s*[×xх*]\s*64", d["shapes"]),
                "shapes", "укажите две формы для изображений 8×8, например 80×64 и 60×64.")
    elif unit == "P.05":
        for i in ("1", "2"):
            depth, nodes = d["depth"+i], d["nodes"+i]
            require(nodes % 2 == 1 and 2*depth+1 <= nodes <= 299 and nodes.bit_length() <= depth+1,
                    "nodes"+i, "проверьте глубину и число узлов бинарного дерева на 150 объектах Iris.")
    elif unit == "P.06":
        require(d["changed"] <= d["queries"], "changed", "изменений больше, чем строк.")
    elif unit == "P.09":
        for i in range(1, 4):
            prev = "rows" if i == 1 else f"accepted{i-1}"
            if i > 1:
                require(d[f"tau{i}"] > d[f"tau{i-1}"], f"tau{i}", "расположите пороги по возрастанию.")
            require(d[f"accepted{i}"] <= d[prev], f"accepted{i}", "проверьте число строк. Рост порога не добавляет принятых объектов.")
            require(d[f"tau{i}"] < 1 or not d[f"accepted{i}"], f"accepted{i}", "разность вероятностей не превышает единицу.")
            require(d[f"errors{i}"] <= d[f"accepted{i}"], f"errors{i}", "ошибок больше, чем принятых меток.")
            if i > 1:
                lost = d[f"accepted{i-1}"] - d[f"accepted{i}"]
                require(0 <= d[f"errors{i-1}"] - d[f"errors{i}"] <= lost, f"errors{i}",
                        "на тех же данных исчезнуть могут только ошибки среди отсеянных объектов.")
    elif unit == "P.10":
        require(0 < d["error"] < .5, "error", "для этого шага требуется 0 < ε < 0,5.")
        require(abs(d["total"] - 1) <= .000051, "total", "проверьте нормировку.")
        require(abs(d["mass"] - .5) <= .000051, "mass", "суммируйте новые веса на ошибках прежнего пня.")
    elif unit == "P.11":
        require(re.fullmatch(r"\d+\s*[,;]\s*\d+", d["index"]), "index", "укажите строку и столбец через запятую.")
        require(abs(abs(d["analytic"]-d["numeric"])-d["delta"]) <= .000151, "delta", "сверьте модуль разности двух оценок.")
        require(re.fullmatch(r"[01](?:[\s,;]+[01]){3}", d["xor"]), "xor", "нужны четыре класса 0 или 1 через пробел.")
    elif unit == "P.12":
        require(d["height"] == 9-d["h"], "height", "проверьте число вертикальных позиций без дополнения границ.")
        require(d["width"] == 9-d["w"], "width", "проверьте число горизонтальных позиций без дополнения границ.")
    return data
