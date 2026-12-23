"""Independent numeric answers to the short examples, in print order.

Each input pair is declared in tests/example_values.json. Literal solutions are
for small hand calculations. Larger examples use a different derivation or an
independent library primitive. Do not execute lesson source in this module.
"""

import re
from math import comb, exp, log, log2, sqrt, tanh

import numpy as np
from scipy.special import expit, softmax
from scipy.stats import entropy, norm


def polynomial(seed):
    # Fit the same generated data in a Legendre basis.
    rng = np.random.default_rng(seed)
    x = np.arange(10) / 9
    u = (np.arange(200) + 0.5) / 200

    def target(x):
        return np.sin(2 * np.pi * x) + 0.3 * rng.standard_normal(len(x))

    y, v = target(x), target(u)
    for degree in (0, 1, 3, 9):
        fit = np.polynomial.Legendre.fit(x, y, degree)
        yield from [degree, np.linalg.norm(fit(x) - y) ** 2 / 10, np.linalg.norm(fit(u) - v) ** 2 / 200]


def loo(seed):
    rng = np.random.default_rng(seed)
    x = np.sort(rng.uniform(-5, 5, 100))
    y = np.sin(x) + 0.3 * np.sin(3 * x) + 0.25 * rng.standard_normal(len(x))
    for h in (0.1, 0.3, 1, 3):
        errors = []
        for i, q in enumerate(x):
            keep = np.arange(len(x)) != i
            weights = softmax(-2 * ((q - x[keep]) / h) ** 2)
            errors.append((np.dot(weights, y[keep]) - y[i]) ** 2)
        yield from [h, sum(errors) / len(x)]


def local_line(value):
    x = np.arange(-1.0, 3.0)
    y = [2, 3, value, 4]
    w = norm.pdf(x)
    slope, intercept = np.linalg.solve([[w @ (x * x), w @ x], [w @ x, w.sum()]], [w @ (x * y), w @ y])
    return intercept


def draws(seed):
    # Index of a draw of 6 rather than 2. A batch average is 2 + count(6).
    hits = np.random.default_rng(seed).integers(0, 2, (10000, 4)).sum(axis=1)
    assert abs(hits.mean() - 2) < 0.05 and abs(hits.var() - 1) < 0.05
    return [2 + hits.mean(), (hits**2).mean() - hits.mean() ** 2]


def rank_one(value):
    x = np.array([[1.0, 1], [2, value], [3, 3]])
    eigen, vectors = np.linalg.eigh(x.T @ x)
    u = vectors[:, -1]
    return [*np.sqrt(eigen[::-1]), *(x @ np.outer(u, u)).ravel()]


def early(b):
    n = 15 if b else 12
    rate = 0.05 if b else 0.22
    momentum = 0.3 if b else 0.8
    margin = -1.5 if b else 0.2
    logits = np.array([2 if b else 0.4, 1, -0.5])
    mass = expit(3 if b else 1)
    penalty = 2 if b else 1
    d = [9, 1] if b else [4, 0]
    width = 5 if b else 9
    grid = np.arange(width) * 2 / (width - 1)
    high = 6 if b else 10
    return {
        "01.01r": [0.2 if b else 0.385, 0.105, 1.9 if b else 3.67],
        "01.02w": [2, 1, 2.2361, 4.1231, 2.8284, 3.0625] if b else [1, 1, 1.4142, 2.2361, 2.2361, 1.9621],
        "01.03r": [1 - b],
        "01.04w": [-1, 15, 3.873] if b else [0, 6, 2.4495],
        "01.05r": list(polynomial(19 if b else 2)),
        "01.06r": [
            j
            for i in range(3)
            for group in (False, True)
            for j in range(1, n + 1)
            if ((j - 1) // (n // 3) == i) == group
        ],
        "01.07w": [6 / 7, 3 / 4] if b else [3 / 4, 3 / 5],
        "01.07r": [1 + b],
        "01.08r": [1 - b / 4],
        "01.09r": [0.8, 2] if b else [0.4, 1],
        "02.01w": [1, sqrt(5 if b else 13), 0],
        "02.02w": [0, 1, 2 / 3, 0.5] if b else [1, 2, 0.5, 1 / 3],
        "02.03r": [0 if b else 2],
        "02.04w": [1, 0, 0, 1] if b else [1, 0.5, 0, 1.5],
        "02.05r": [exp(-1.125 if b else -0.125), 2 / sqrt(exp(1))],
        "02.06r": [1 / 9 if b else -3 / 5, 1 / 3, 3 / 5],
        "02.07r": [1, 0.75, 0.25, 3.75] if b else [1, 0.5, 0, 8 / 3],
        "02.08r": list(loo(20 if b else 41)),
        "02.09r": [local_line(8 if b else 5)],
        "02.10r": [8 / 3 if b else 4 / 3, 5 / 3],
        "03.01r": [x for i in range(1, 7) for x in (-2 * (1 - rate) ** i, 2 * (1 - 8 * rate) ** i)],
        "03.02r": draws(23 if b else 20),
        "03.03r": [2 * sum((-1) ** j * momentum ** (i - j) for j in range(i + 1)) for i in range(4)],
        "03.04r": [0.7 * (b - 2), -2.8, 0.8 * (b - 2), 2 * 6.1 / 8.5],
        "03.05w": [3 + 3 * b, 4, 5],
        "03.06r": [b, 1 - margin, -log2(expit(margin))],
        "03.07r": [2, 1, 0, 2] if b else [-2, 0, -0.5, 0.5],
        "03.08w": -np.log(expit([-b, 2])),
        "03.09w": [1 - mass, mass],
        "03.09r": [*softmax(logits), *expit(logits)],
        "03.10r": [1 if b else 7 / 8],
        "03.11r": [0, 20, 200] if b else [1, 21, 221],
        "03.12r": [2 * penalty**2 / (1 + penalty**2)],
        "03.13r": rank_one(2.1 if b else 2.01),
        "03.14r": [13 / 6, 54 / 23] if b else [2.5, -2],
        "03.15r": [3, 1.5, 2, 0.3 if b else 0.1],
        "04.01r": [0.5, 8] if b else [0.4, 12.5],
        "04.02w": [2 + b, 0.5, 0],
        "04.03r": [-0.7 * b, 0],
        "04.04w": [16 if b else 4, 1],
        "04.05w": [*d, *np.exp(-0.5 * np.array(d))],
        "04.06r": [3, 0.33, 0.33] if b else [2, 0.2902, 0.29],
        "04.07r": [*grid, *([2] * width), *(2 + 2 * (grid - 1) ** 2)],
        "04.08r": [0.4, 0, 0, 0.4] if b else [0.9, 0, 0.1, 1],
        "04.09r": [1, 4 * high, 0, 1 / 3, 2, 4 * high - 7, 1 / 3, 2 / 3, high, 2 * high - 3, 2 / 3, 1, high],
        "04.10r": [3, 2.5, 1, 1.1] if b else [2, 0.3, 1, 1.1],
    }


def middle(b):
    def tail(size, k):
        return sum(comb(6, i) * comb(6, size - i) for i in range(k, min(6, size) + 1)) / comb(12, size)

    def H(p):
        return entropy([p, 1 - p], base=2)

    p = 0.5 if b else 0.25
    g = [H(0.1 if b else 0.25), 1, H(0.75)]
    after = (3 * H(2 / 3) + 5 * H(2 / 5)) / 8 if b else 5 * H(0.2) / 8
    n = 10 if b else 100
    unseen = exp(n * np.log1p(-1 / n))
    q = 0.1 if b else 1
    kernel = norm.pdf([0, 0.5, 2, 3], q, 0.8) / norm.pdf(0, 0, 0.8)
    a, c = kernel[:2].sum(), kernel[2:].sum()
    points = np.array([[0 if b else 1, 2], [3, 4], [4, 3]])
    co = np.cov(points.T, ddof=0)
    x = 0.5 if b else 1.5
    grid = np.arange(-2, 2.1, 1 if b else 0.5)
    prior = [0.5, 0.5] if b else [0.3, 0.7]
    loss = [[m, exp(-m), -log2(expit(m))] for m in (-3 if b else -2, 0, 2)]
    return {
        "05.01r": [2, 1 + b],
        "05.02w": [4 + 2 * b, 1],
        "05.03w": [p * log2(1 / p), (1 - p) * log2(1 / (1 - p))],
        "05.03r": [*g, *(1 - v for v in g)],
        "05.04r": [tail(4, 4 - b), tail(7, 5)],
        "05.05r": [1 - after],
        "05.06w": [0.5 * b, 0.5],
        "05.07r": [0.13, 0.17] if b else [0.22, 0.2],
        "05.08r": [unseen, n - n * unseen],
        "05.09r": [2, 4 / (20 + 20 * b), 5, 3 / (20 + 20 * b), 5],
        "06.01w": [0.4, 0.6] if b else [0.5, 0.5],
        "06.02r": [0.7, 1.5] if b else [0.88, 0.6],
        "06.03r": [64 / (64 + (9 if b else 1.5) * 9)],
        "06.04r": norm.pdf([0, 1], scale=1 - 0.5 * b),
        "06.05r": [a, c, c / (a + c)],
        "06.06w": [1, 1 - b, 1 - b, 1 - b],
        "06.06r": [*points.mean(axis=0), *co.ravel()],
        "06.07r": [norm.logpdf(x, mu, sd) - norm.logpdf(0) for mu, sd in ((0, 1), (3, 2))],
        "06.08r": [7 / 15, 4 / 15] if b else [1, 0],
        "06.09w": [21 if b else 5],
        "06.10r": [3, 1 - b],
        "06.11r": [9 / 10 if b else 3 / 5],
        "07.01r": [14 if b else 1],
        "07.02w": [1, 16, 25, 0, 1, 0] if b else [1, 16, 9, 4, 1, 4],
        "07.03w": [1 + b / 2],
        "07.04r": [2, 2, 1, 1] if b else [2, 3, 2, 1],
        "07.05r": [4, 8, 6] if b else [1, 6, 3.5],
        "07.06r": [1, 3, 1, 2] if b else [1, 0.5, 3.5, 3],
        "07.07r": [1.4, 3.6 + 1.6 * b],
        "07.08r": [1.6, 2.4, 0] if b else [2.2, 1.8, 1],
        "07.09r": [] if b else [0.02, 0, 0.84, 1, 0.96, 1],
        "07.10r": [*grid, *(1 - np.minimum(1, abs(grid)))],
        "07.11r": [entropy(prior, [p, 1 - p]) for p in (0.1, 0.3, 0.5)],
        "07.12w": [5, 9, 15] if b else [4, 5, 10],
        "07.13r": [1 - b],
        "08.01w": [10 / 3 if b else 2, 3],
        "08.02r": np.ravel(loss),
        "08.03r": [log(3) if b else log(3) / 2, 0.5],
        "08.04r": [-1 if b else -0.1, 1 / 3],
        "08.05w": [1 + 2 * b, 0.5],
        "08.06r": [-2, -2, 0, 1] if b else [0, 1],
        "08.07r": [1, 4, 5, 5] if b else [4, 1, 5, 5],
        "08.08r": [2, 1 - ((3 - b) / 4) ** 2, 10, 1 - ((3 - b) / 4) ** 10],
        "08.09w": [4 if b else 5.6, 2.8],
        "08.10r": [0.25, 2.5] if b else [0, 4],
    }


def late(b):
    a, d = expit([0.5, 0.2] if b else [0.9, -0.8])
    # Edge filter: only rows 1 and 2 contribute and the sign is right minus left.
    row = [0, 0, 1, 1, 1, 1, 0] if b else [0, 0, 0, 1, 1, 1, 0]
    graph = np.zeros(8)
    graph[3 * b] = 1
    messages = []
    for _ in range(2):
        graph = np.array([graph[max(0, i - 1) : i + 2].mean() for i in range(8)])
        messages.extend(graph)
    hidden = tanh(1)
    recurrence = []
    cells = []
    for i in range(1, 11):
        hidden = tanh(hidden * (0.2 if b else 0.5))
        recurrence.append(hidden)
        cell = 0.9 * tanh(1) * (0.6 if b else 0.9) ** i
        cells.extend([cell, 0.8 * tanh(cell)])
    p = expit(0.5 + b)
    n = np.array([10 if b else 100, 10000])
    mass = softmax([-0.5, -0.7, -2])
    prob = 0.001 if b else 0.01
    neglog = -log(prob * 0.45)
    s = np.array([-2 + b, 0, 2])
    code = [0, 2, 0, 2, 0, 3, 1, 3] if b else [0, 2, 0, 3, 1, 3, 1, 3]
    influence = norm.pdf(range(4), scale=1 + b) / norm.pdf(0, scale=1 + b)
    scale = 3 / sqrt(5) if b else sqrt(5)
    return {
        "11.01r": [0, 0, -0.5, 0, 0, 1, 0.5, 1, 1, 0, 0.5, 1, 1, 1, 1.5 - 2 * b, 1 - b],
        "11.02w": [9 + 6 * b, 4 + 2 * b],
        "11.02r": [a, d, expit(0.7 * a - 0.5 * d + 0.15)],
        "11.03w": [0.125 if b else 0.032, -0.063],
        "11.04r": [sqrt(0.02) if b else 0.2, 1 / 1024],
        "11.05r": [4.9 if b else 0.1, 0.045],
        "11.06r": [12 * b, 12, 0, 12, 6 + 3 * b],
        "11.07w": [-4 * (b + 1)],
        "11.07r": [v for j in range(5) for v in [j, 2 * (row[j + 2] - row[j])]],
        "11.08r": messages,
        "11.09r": recurrence,
        "11.10r": cells,
        "11.11r": [],
        "11.12r": [p, 1 - p, 0, -log(1 - p)],
        "00.01e": [4.5, 4.5] if b else [18.5, 18.5],
        "00.02e": [1, 2, 2, 0, 3, 3 - b],
        "00.03e": [3, 2, 3, 70 / 3, -2, -10 / 3, 0, -10 / 3, 2, 20 / 3]
        if b
        else [3, 2, 3, 20, -2, -10, 0, 0, 2, 10],
        "00.04e": [20, 30, 5, 30, 10, 1 + b, 10, 20, 3, 20, 0, 30, 1, 10, 1],
        "X.25r": [10 if b else 2],
        "X.01r": [1.73, 1.64, 2, 1.75, 2.14, 1] if b else [1.94, 1.64, 2, 2.065, 2.14, 1],
        "X.02r": [*np.exp(-0.3 * np.log(n)), *np.exp(0.7 * np.log(n))],
        "X.03r": [0.5 - b, -0.7, -2, *mass, *(1 / 3 / mass)],
        "X.04r": [-log(prob), log(2), -log(0.9), neglog, neglog],
        "X.05r": [0.18, 0.42] if b else [0.5, 0.5],
        "X.06r": [*expit(s), *expit(s - 1)],
        "X.07r": [],
        "X.08r": [0.75 - 0.25 * b],
        "X.10r": [*code, *(code.count(i) for i in range(4))],
        "X.11r": [0.5 if b else 1 / 12],
        "X.12r": [0.2, 1 / 4] if b else [0, 1 / 12],
        "X.13r": [2 + 4 * b, 1.8],
        "X.14r": [(4 + 9 * (3 + b)) / 14],
        "X.15r": 0.45 * influence,
        "X.16r": [0.4 - 0.1 * b, 0.4 - 0.1 * b, 0.5, 0.5],
        "X.19r": [1, 1, b, 900 / 901, 0.5, 1 / 10001],
        "X.23r": spikes(0.25 if b else 0.85),
        "X.24r": [scale, -sqrt(5), *np.outer([scale, -sqrt(5)], [1 / sqrt(5), 2 / sqrt(5)]).ravel()],
    }


def spikes(leak):
    # Sum all unexpired pulses since the most recent reset.
    start = 0
    values = []
    for t in range(10):
        total = 0.55 * sum(leak ** (t - i) for i in range(start, t + 1) if i % 2 == 0)
        if total >= 1:
            start = t + 1
        values.extend(
            [
                t,
                0.55 if t % 2 == 0 else 0,
                round(total, 4),
                0 if total >= 1 else round(total, 4),
                int(total >= 1),
            ]
        )
    return values


def verify(values):
    for b in (0, 1):
        solutions = {**early(b), **middle(b), **late(b)}
        assert values.keys() == solutions.keys(), values.keys() ^ solutions.keys()
        for key, want in solutions.items():
            text = values[key][2 + b]
            tokens = re.findall(r"[-+]?\d+\.?\d*(?:[eE][+-]?\d+)?", text.replace("int64", ""))
            np.testing.assert_allclose(
                [float(x) for x in tokens], want, atol=1e-8, rtol=1e-6, err_msg=f"{key}, input {b}"
            )
        words = ["новый"] * b + ["датчик", "передаёт", "сигнал"]
        pairs = [pair for i, j in zip(words, words[1:]) for pair in [(i, j), (j, i)]]
        assert values["11.11r"][2 + b] == repr(pairs)
        for key, want in {
            "00.01e": [not b],
            "00.04e": [False],
            "07.04r": [False, not b, False, False],
            "07.06r": [False],
            "X.07r": [bool(b), True, False],
        }.items():
            assert re.findall("True|False", values[key][2 + b]) == list(map(str, want)), key
        assert values["06.02r"][2 + b].endswith("тревога" if b else "ожидание")
        assert values["02.10r"][2 + b].endswith("Окно" if b else "kNN")
