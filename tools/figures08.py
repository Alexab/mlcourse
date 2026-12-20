"""Draw the static SVG figures of lecture 08 into mlcourse/ui/fig. Run: python -m tools.figures08"""
import numpy as np
from xml.sax.saxutils import escape as _esc
from tools.figures01 import OUT, INK, MUTED, GREEN, SKY, ORANGE, GOLD, LINE, svg, box as _box, arrow, text as _text

box = lambda x, y, w, h, label, *a, **kw: _box(x, y, w, h, _esc(label), *a, **kw)
text = lambda x, y, s, *a, **kw: _text(x, y, _esc(s), *a, **kw)


def poly(points, color=GREEN, width=2, dash=False, fill='none', close=False, opacity=None):
    d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in points) + ('Z' if close else '')
    s = ' stroke-dasharray="5 4"' if dash else ''
    op = f' fill-opacity="{opacity}"' if opacity is not None else ''
    return f'<path d="{d}" stroke="{color}" stroke-width="{width}" fill="{fill}"{s}{op}/>'


def bootstrap_rsm():
    """Bagging (bootstrap rows), RSM (random feature subspaces), and Random Forest."""
    b = [
        box(16, 62, 130, 122, 'Выборка X\nn объектов\nd признаков', '#fff', INK, 12.5),
        # Top branch: Bagging
        arrow(146, 95, 206, 56, color=GREEN),
        box(208, 22, 224, 68, 'Бэггинг (бутстрэп строк)\nn с возвращением (~63,2 % уник.)\nоценка OOB на оставшихся 36,8 %', SKY, GREEN, 11.5),
        # Middle branch: RSM
        arrow(146, 123, 206, 123, color=ORANGE),
        box(208, 102, 224, 58, 'RSM (случайные подпространства)\nd′ ≪ d столбцов на дерево\nуменьшает корреляцию при d ≫ n', GOLD, ORANGE, 11.5),
        # Bottom branch: Random Forest
        arrow(146, 152, 206, 198, color=INK),
        box(208, 172, 224, 62, 'Случайный лес\nбутстрэп строк + √d случайных\nпризнаков в каждом узле', SKY, INK, 11.5),
        # Arrows to ensemble vote
        arrow(432, 56, 488, 106),
        arrow(432, 131, 488, 124),
        arrow(432, 203, 488, 142),
        box(490, 78, 194, 92, 'Композиция b₁, …, b_T\nнезависимые ветви\nпараллельное обучение\na(x) = C( 1/T Σ b_t(x) )', GOLD, ORANGE, 12),
        text(587, 198, 'снижение разброса Var(f̄) = σ²(ρ + (1−ρ)/T)', 11, MUTED),
    ]
    return svg(720, 248, b)


def gbdt_residuals():
    """Three sequential stages of gradient boosting fitting residuals with trees."""
    xs = np.array([0.08, 0.20, 0.34, 0.50, 0.66, 0.80, 0.92])
    ys = np.array([0.22, 0.18, 0.42, 0.78, 0.84, 0.60, 0.32])
    f0 = np.full_like(xs, np.mean(ys))
    # Tree 1 split at 0.42: left mean, right mean
    b1 = np.where(xs < 0.42, np.mean(ys[:3] - f0[:3]), np.mean(ys[3:] - f0[3:]))
    eta = 0.8
    f1 = f0 + eta * b1
    # Tree 2 split at 0.73
    b2 = np.where(xs < 0.73, np.mean(ys[:5] - f1[:5]), np.mean(ys[5:] - f1[5:]))
    f2 = f1 + eta * b2

    stages = [
        ('Шаг 0: константа F₀', f0, 'остатки r = y − F₀ велики'),
        ('Шаг 1: + η b₁(x)', f1, 'первое дерево гасит сдвиг'),
        ('Шаг 2: + η b₂(x)', f2, 'остатки r = y − F₂ малы'),
    ]
    b = []
    for idx, (title, pred, sub) in enumerate(stages):
        ox = 14 + idx * 242
        pw, ph = 200, 145
        X = lambda u: ox + 14 + u * pw
        Y = lambda v: 196 - v * ph
        b.append(f'<rect x="{ox}" y="12" width="228" height="222" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(ox + 114, 32, title, 13, INK, weight='600'))
        b.append(f'<line x1="{ox + 14}" y1="196" x2="{ox + 214}" y2="196" stroke="{LINE}" stroke-width="1.2"/>')

        # Stepwise piecewise-constant line for pred
        step_pts = []
        for k in range(len(xs)):
            x_l = 0.0 if k == 0 else 0.5 * (xs[k - 1] + xs[k])
            x_r = 1.0 if k == len(xs) - 1 else 0.5 * (xs[k] + xs[k + 1])
            step_pts.extend([(X(x_l), Y(pred[k])), (X(x_r), Y(pred[k]))])
        b.append(poly(step_pts, GREEN, 2.3))

        # Residual arrows from pred to y
        for xi, yi, pi in zip(xs, ys, pred):
            if abs(yi - pi) > 0.03:
                b.append(f'<line x1="{X(xi):.1f}" y1="{Y(pi):.1f}" x2="{X(xi):.1f}" y2="{Y(yi):.1f}" stroke="{ORANGE}" stroke-width="1.6"/>')
            b.append(f'<circle cx="{X(xi):.1f}" cy="{Y(yi):.1f}" r="3.8" fill="{INK}"/>')
        b.append(text(ox + 114, 218, sub, 11, ORANGE if idx == 0 else GREEN))
    return svg(740, 246, b)


def bias_variance_target():
    """2x2 bullseye targets illustrating Bias^2 and Variance."""
    rng = np.random.default_rng(42)
    configs = [
        ('Низкое смещение, низкий разброс', (0.0, 0.0), 0.14, GREEN, 'идеал'),
        ('Низкое смещение, высокий разброс', (0.0, 0.0), 0.44, ORANGE, 'бэггинг сжимает разброс'),
        ('Высокое смещение, низкий разброс', (0.45, -0.35), 0.14, ORANGE, 'бустинг уменьшает смещение'),
        ('Высокое смещение, высокий разброс', (0.42, -0.38), 0.42, ORANGE, 'переобученная слабая модель'),
    ]
    b = []
    for idx, (title, (dx, dy), spread, col, sub) in enumerate(configs):
        col_i, row_i = idx % 2, idx // 2
        ox = 16 + col_i * 336
        oy = 12 + row_i * 150
        cx, cy = ox + 86, oy + 76
        b.append(f'<rect x="{ox}" y="{oy}" width="320" height="138" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(ox + 160, oy + 20, title, 12, INK, weight='600'))
        for r, fill in [(42, SKY), (28, '#fff'), (14, GOLD)]:
            b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" fill-opacity=".65" stroke="{GREEN}" stroke-width="1.2"/>')
        b.append(f'<circle cx="{cx}" cy="{cy}" r="3.2" fill="{INK}"/>')
        pts = rng.normal([dx, dy], spread, (10, 2))
        for px, py in pts:
            px_c = np.clip(px, -0.95, 0.95)
            py_c = np.clip(py, -0.95, 0.95)
            b.append(f'<circle cx="{cx + px_c * 38:.1f}" cy="{cy - py_c * 38:.1f}" r="3.5" fill="{col}" stroke="#fff" stroke-width="0.9"/>')
        b.append(text(ox + 144, oy + 68, 'центр = a*(x)', 11, MUTED, 'start'))
        b.append(text(ox + 144, oy + 88, sub, 11.5, col if idx > 0 else GREEN, 'start', '600'))
    b.append(text(342, 316, 'Q(μ) = шум + смещение² + разброс', 12.5, INK, weight='600'))
    return svg(685, 326, b)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = [
        ('bootstrap-rsm', bootstrap_rsm),
        ('gbdt-residuals', gbdt_residuals),
        ('bias-variance-target', bias_variance_target),
    ]
    for name, fn in items:
        (OUT / f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
