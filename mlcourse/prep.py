"""Independent, optional Python preparation. No reference solution is sent to the editor."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True)
class Exercise:
    unit: str
    item: str
    title: str
    purpose: str
    args: str
    hint: str
    sample: str
    expected: str
    required: bool = True
    check_version: int = 1

    def template(self, variant):
        n = variant - 1
        setup, call = self.sample.format(n=n, x=n+1, y=n+3, z=n+5, t=n+10).split('|')
        imports = {'00.03': 'import numpy as np\n\n', '00.04': 'import pandas as pd\n\n'}
        start = imports.get(self.unit, '')
        if self.item == 'py_lines':
            start = 'from pathlib import Path\n\n'
        body = {'py_ratio': 'round(errors // total, 2)', 'py_pairs': 'a - b'}.get(self.item, 'None')
        setup = ''.join('    '+s+'\n' for s in setup.splitlines())
        return (f"{start}def solve({self.args}):\n    return {body}\n\n"
                f"if __name__ == '__main__':\n{setup}    print(solve({call}))\n")

    @property
    def revision(self):
        # The hint is editorial. The task, template, variant generator and tests
        # form the assessment contract. Bump check_version when changing inputs.
        fields = (self.item, self.purpose, self.required, self.sample, self.template(1), self.check_version)
        return sha256(repr(fields).encode()).hexdigest()[:16]

    def show(self, variant):
        return dict(id=self.item, title=self.title, required=self.required, purpose=self.purpose,
                    expected=self.expected.format(x=variant, y=variant+2, z=variant+4, t=variant+9,
                                                  ratio=round(variant/(variant+9),2),
                                                  left=variant+2, right=variant+3, length=variant+1, n=variant-1),
                    hint=self.hint, template=self.template(variant), variant=variant,
                    revision=self.revision)


TASKS = {q.item: q for q in (
    Exercise('00.01','py_read','Показание прибора',
        'Дана строка с числом и единицей C. Между ними один пробел. По краям возможны пробелы. Верните число типа float, сохранив знак.',
        'raw','Сначала удалите пробелы по краям методом strip(). Срез [:-2] оставит всё до пробела и C. Преобразуйте эту часть с помощью float.',
        "|'  {x}.5 C '",'{x}.5'),
    Exercise('00.01','py_interval','В рабочем диапазоне',
        'Верните True, если число value не меньше low и строго меньше high. Верните False в остальных случаях.',
        'value, low, high','Два сравнения можно записать цепочкой. Проверьте отдельно равенство каждой границе.',
        '|{x}, {x}, {t}','True'),
    Exercise('00.01','py_ratio','Ошибка в доле',
        'Исправьте функцию. При total > 0 она должна вернуть долю ошибок errors / total, округлённую вызовом round до двух знаков.',
        'errors, total','Сравните 5 // 8 и 5 / 8. Если отбросить дробную часть до округления, восстановить её уже не получится.',
        '|{x}, {t}','{ratio}',False),
    Exercise('00.02','py_lengths','Длины строк',
        'Верните список длин всех строк текста text без символов перевода строки. Пустая строка имеет длину 0, пустой текст даёт пустой список.',
        'text','Сравните "".splitlines() и "\\n".splitlines(). Для каждой полученной строки вычислите len.',
        r"|'A\n\nx' + 'x' * {x} + '\n'",'[1, 0, {length}]'),
    Exercise('00.02','py_lines','Номера длинных строк',
        'Параметр path — путь Path к файлу UTF-8. Верните список номеров строк, чья длина строго больше limit. Нумерация с 1. Переводы строк не считаются.',
        'path, limit','Прочитайте path.read_text(encoding="utf-8"). Для нумерации используйте enumerate(строки, start=1), затем отберите номера по условию.',
        "path = Path('data.txt')\npath.write_text('a\\n' + 'b' * {y} + '\\nx', encoding='utf-8')|path, {x}",'[2]'),
    Exercise('00.02','py_zip','Измерения по датчикам',
        'Объедините два списка одной длины в словарь «имя → значение». При повторе имени оставьте его последнее показание.',
        'names, values','Вызов zip(names, values) даст пары в исходном порядке. Преобразуйте пары в dict.',
        "|['A', 'B', 'A'], [{x}, {y}, {z}]","{{'A': {z}, 'B': {y}}}",False),
    Exercise('00.03','py_means','Средние столбцов',
        'В прямоугольной матрице X строки соответствуют объектам. Верните одномерный массив NumPy со средним каждого столбца. Здесь и далее сохраняйте входные данные.',
        'X','Нужно убрать ось строк, сохранив столбцы. Для X.shape == (3, 2) результат X.mean(axis=0) имеет форму (2,).',
        '|np.array([[{x}, 10], [{y}, 20], [{z}, 30]])','[{y}. 20.]'),
    Exercise('00.03','py_center','Центрирование матрицы',
        'Вычтите из каждого столбца X его среднее. Верните новый массив NumPy той же формы. Исходную матрицу не изменяйте.',
        'X','Сначала получите вектор из одного числа на столбец. При вычитании вектора из матрицы NumPy использует его для каждой строки. Избегайте изменения X через -=.',
        '|np.array([[{x}, 6, 9], [{z}, 2, 3]])','две строки [−2, 2, 3] и [2, −2, −3]'),
    Exercise('00.03','py_pairs','Попарные разности',
        'Исправьте вычитание. Даны вектор a формы (n,) и столбец b формы (n, 1). Верните одномерный массив разностей a[i] − b[i, 0] без изменения входов.',
        'a, b','Выражение b[:, 0] выбирает все строки единственного столбца и возвращает вектор. Сравните формы до вычитания.',
        '|np.array([{x}, {y}, {z}]), np.array([[1], [2], [3]])','[{n}, {x}, {length}]',False),
    Exercise('00.04','py_columns','Порядок признаков',
        'Из таблицы pandas df выберите столбцы списка names в заданном порядке. Верните DataFrame с исходным индексом, даже когда нужен один столбец. Входные объекты оставьте без изменений.',
        'df, names','Передайте список имён в квадратные скобки. Для одного признака список всё равно содержит одно имя.',
        "df = pd.DataFrame({{'a': [{x}, {y}], 'b': [2, 5], 'c': [8, 7]}}, index=[30, 10])|df, ['b', 'a']",
        'столбцы b, a и строки 30 → (2, {x}), 10 → (5, {y})'),
    Exercise('00.04','py_order','Общая перестановка',
        'X — DataFrame, y — Series с теми же индексами и порядком строк. Верните пару (таблица, серия), применив к обеим один список позиций order. Сохраните исходные идентификаторы и не меняйте входы.',
        'X, y, order','Метод выбора по позиции записывают X.iloc[order]. Верните два результата через запятую. Проверьте, что индексы совпадают попарно.',
        "X = pd.DataFrame({{'a': [{x}, {y}, {z}]}}, index=[30, 10, 20])\ny = pd.Series([1, 1, 0], index=X.index)|X, y, [2, 0, 1]",
        'общий порядок индексов 20, 30, 10. У объекта 20 признак {z} и метка 0'),
    Exercise('00.04','py_ids','Где нарушена связь',
        'Индексы X и y — идентификаторы объектов. Длины совпадают, но порядок мог измениться. Верните список позиций с нуля, где идентификаторы различаются. Сами данные оставьте без изменений.',
        'X, y','Переберите zip(X.index, y.index) с помощью enumerate. Для разных идентификаторов сохраните позицию пары.',
        "X = pd.DataFrame({{'a': [{x}, 9, 6]}}, index=[30, 10, 20])\ny = pd.Series([1, 1, 0], index=[10, 30, 20])|X, y",
        '[0, 1]',False)
)}


def exercises(unit):
    return [q for q in TASKS.values() if q.unit == unit]


def harness(item, seed, variant):
    return ("from mlcourse.prep_check import run\n"
            f"run({item!r}, {seed}, {variant})\n")
