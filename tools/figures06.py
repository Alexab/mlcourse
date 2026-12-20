"""Draw the static SVG figures of lecture 06 into mlcourse/ui/fig. Run: python -m tools.figures06"""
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


def bayes_threshold_shift():
    """Decision threshold shifts left as λ_B P(B) increases relative to λ_A P(A)."""
    x = np.linspace(-3.2, 4.2, 260)
    norm = lambda u, m, s: np.exp(-0.5 * ((u - m) / s) ** 2) / (s * np.sqrt(2 * np.pi))
    pA = 0.5 * norm(x, -0.5, 0.9)
    pB_eq = 0.5 * norm(x, 1.3, 0.9)
    pB_hi = 0.92 * norm(x, 1.3, 0.9)

    X = lambda u: 215 + u * 54
    Y = lambda v: 222 - v * 410
    # Equal intersection: midpoint = 0.4; scaled intersection: solve exp(-((x+0.5)^2-(x-1.3)^2)/(2*0.81)) = 0.92/0.5
    # => (3.6*(x - 0.4))/(1.62) = ln(1.84) => x0_shift = 0.4 - 1.62/3.6 * ln(1.84) ≈ 0.126
    x_eq = 0.4
    x_sh = 0.4 - (1.62 / 3.6) * np.log(0.92 / 0.5)

    b = [
        f'<rect x="18" y="12" width="435" height="236" rx="8" fill="#fff" stroke="{LINE}"/>',
        f'<rect x="{X(x_sh):.1f}" y="22" width="{X(x_eq) - X(x_sh):.1f}" height="200" fill="{GOLD}" fill-opacity=".42"/>',
        arrow(30, Y(0), 442, Y(0)),
        text(438, Y(0) + 17, 'x', 11.5, INK, 'end'),
        poly([(X(u), Y(v)) for u, v in zip(x, pA)], GREEN, 2.4),
        poly([(X(u), Y(v)) for u, v in zip(x, pB_eq)], MUTED, 1.8, True),
        poly([(X(u), Y(v)) for u, v in zip(x, pB_hi)], ORANGE, 2.5),
        f'<line x1="{X(x_eq):.1f}" y1="32" x2="{X(x_eq):.1f}" y2="{Y(0)}" stroke="{MUTED}" stroke-dasharray="4 3" stroke-width="1.4"/>',
        f'<line x1="{X(x_sh):.1f}" y1="32" x2="{X(x_sh):.1f}" y2="{Y(0)}" stroke="{ORANGE}" stroke-width="1.8"/>',
        arrow(X(x_eq) - 2, 54, X(x_sh) + 2, 54, color=ORANGE),
        text(X(x_eq) + 6, 34, 'порог при равных ценах', 10.5, MUTED, 'start'),
        text(X(x_sh) - 4, 240, 'новый порог', 10.5, ORANGE, 'end', '600'),
        text(X(-1.3), Y(0.21), 'λ_A P(A) p(x|A)', 11.5, GREEN, 'end'),
        text(X(2.0), Y(0.36), 'λ_B P(B) p(x|B)', 11.5, ORANGE, 'start'),
        text(X(2.15), Y(0.18), 'равные λP', 10.5, MUTED, 'start'),
        box(468, 28, 232, 66, 'Оптимальное правило:\na(x) = arg max_y λ_y P(y) p(x|y)\nграница — пересечение взвешенных кривых', SKY, GREEN, 11.5),
        box(468, 108, 232, 64, 'Рост цены ошибки λ_B\nили априорной доли P(B)\nрасширяет область класса B', GOLD, ORANGE, 11.5),
        box(468, 186, 232, 54, 'Смена порога меняет баланс\nпропусков (FN) и ложных тревог (FP)', '#fff', LINE, 11.5),
    ]
    return svg(715, 260, b)


def parzen_density_sum():
    """Sum of m scaled kernel bumps (each area 1/m) produces smooth KDE p_hat(x)."""
    samples = np.array([-1.75, -1.25, -0.95, 0.35, 0.72, 1.05, 1.48])
    h = 0.45
    x = np.linspace(-2.8, 2.7, 260)
    bumps = [np.exp(-0.5 * ((x - xi) / h) ** 2) / (len(samples) * h * np.sqrt(2 * np.pi)) for xi in samples]
    total = np.sum(bumps, axis=0)

    X = lambda u: 250 + u * 75
    Y = lambda v: 215 - v * 390
    fill_poly = [(X(x[0]), Y(0))] + [(X(u), Y(v)) for u, v in zip(x, total)] + [(X(x[-1]), Y(0))]

    b = [
        f'<rect x="18" y="12" width="445" height="236" rx="8" fill="#fff" stroke="{LINE}"/>',
        poly(fill_poly, 'none', 0, fill=SKY, close=True, opacity=0.75),
        arrow(32, Y(0), 452, Y(0)),
        text(448, Y(0) + 18, 'x', 11.5, INK, 'end'),
    ]
    for bump in bumps:
        b.append(poly([(X(u), Y(v)) for u, v in zip(x, bump)], GREEN, 1.3, True))
    b.append(poly([(X(u), Y(v)) for u, v in zip(x, total)], ORANGE, 2.6))
    for i, xi in enumerate(samples):
        b.append(f'<circle cx="{X(xi):.1f}" cy="{Y(0):.1f}" r="4.2" fill="{INK}"/>')
        if i in (0, 3, 6):
            b.append(text(X(xi), Y(0) + 16, f'x{"₁₄₇"[0 if i==0 else 1 if i==3 else 2]}', 11, INK))
    # Show width h bracket around x_2 = -1.25
    b.append(f'<line x1="{X(-1.25):.1f}" y1="100" x2="{X(-1.25 + h):.1f}" y2="100" stroke="{INK}" stroke-width="1.4"/>')
    b.append(text(X(-1.25 + 0.5 * h), 94, 'h', 11.5, INK, weight='600'))
    b += [
        text(X(0.95), Y(np.max(total)) - 12, 'p̂_h(x) = сумма вкладов', 12, ORANGE, 'middle', '600'),
        box(478, 28, 206, 68, 'Каждая точка xᵢ даёт вклад\n(1/(nh)) · K((x − xᵢ)/h)\nплощадь под каждым колоколом 1/n', SKY, GREEN, 11.5),
        box(478, 110, 206, 64, 'Сумма по выборке —\nнеотрицательная плотность\nс интегралом ∫p̂_h(x)dx = 1', GOLD, ORANGE, 11.5),
        box(478, 188, 206, 52, 'Малое h → острые пики у точек\nБольшое h → сглаженный силуэт', '#fff', LINE, 11.5),
    ]
    return svg(700, 260, b)


def _contour_segments(fn, xmin, xmax, ymin, ymax, n=32):
    """Extract zero-level segments of fn(x, y) = 0 on an n x n grid."""
    xs = np.linspace(xmin, xmax, n + 1)
    ys = np.linspace(ymin, ymax, n + 1)
    X, Y = np.meshgrid(xs, ys)
    Z = fn(X, Y)
    segs = []
    for j in range(n):
        for i in range(n):
            vals = [Z[j, i], Z[j, i + 1], Z[j + 1, i + 1], Z[j + 1, i]]
            pts_c = [(xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])]
            cross = []
            for k in range(4):
                v1, v2 = vals[k], vals[(k + 1) % 4]
                if (v1 <= 0 < v2) or (v2 <= 0 < v1):
                    t = abs(v1) / (abs(v1) + abs(v2))
                    p1, p2 = pts_c[k], pts_c[(k + 1) % 4]
                    cross.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
            if len(cross) >= 2:
                segs.append((cross[0], cross[1]))
                if len(cross) == 4:
                    segs.append((cross[2], cross[3]))
    return segs


def qda_six_cases():
    """Six configurations of Gaussian classes and resulting QDA decision boundaries."""
    cases = [
        ('1. Сферы с равными Σ', 'перпендикулярная прямая',
         np.array([-0.8, 0.0]), np.array([[0.32, 0.0], [0.0, 0.32]]), 0.5,
         np.array([0.8, 0.0]), np.array([[0.32, 0.0], [0.0, 0.32]]), 0.5),
        ('2. Эллипсы одной формы', 'наклонная прямая (LDA)',
         np.array([-0.8, -0.2]), np.array([[0.55, 0.38], [0.38, 0.36]]), 0.5,
         np.array([0.8, 0.2]), np.array([[0.55, 0.38], [0.38, 0.36]]), 0.5),
        ('3. Разные доли P(y)', 'прямая смещена к редкому',
         np.array([-0.8, 0.0]), np.array([[0.34, 0.0], [0.0, 0.34]]), 0.85,
         np.array([0.8, 0.0]), np.array([[0.34, 0.0], [0.0, 0.34]]), 0.15),
        ('4. Разные дисперсии', 'парабола',
         np.array([-0.7, 0.0]), np.array([[0.22, 0.0], [0.0, 0.22]]), 0.5,
         np.array([0.7, 0.0]), np.array([[0.22, 0.0], [0.0, 0.72]]), 0.5),
        ('5. Разные оси эллипсов', 'гипербола',
         np.array([-0.7, 0.0]), np.array([[0.65, 0.35], [0.35, 0.26]]), 0.5,
         np.array([0.7, 0.0]), np.array([[0.26, -0.28], [-0.28, 0.65]]), 0.5),
        ('6. Вложенные классы', 'эллипс вокруг узкого',
         np.array([0.0, 0.0]), np.array([[0.18, 0.0], [0.0, 0.14]]), 0.5,
         np.array([0.1, 0.0]), np.array([[0.95, 0.15], [0.15, 0.80]]), 0.5),
    ]
    t = np.linspace(0, 2 * np.pi, 72)
    b = []
    for idx, (title, sub, m1, S1, p1, m2, S2, p2) in enumerate(cases):
        col_i, row_i = idx % 3, idx // 3
        ox = 15 + col_i * 242
        oy = 12 + row_i * 165
        w_box, h_box = 228, 152
        cx, cy = ox + w_box / 2, oy + 82
        sc = 42.0
        X = lambda u: cx + u * sc
        Y = lambda v: cy - v * sc

        b.append(f'<rect x="{ox}" y="{oy}" width="{w_box}" height="{h_box}" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(ox + w_box / 2, oy + 19, title, 12, INK, weight='600'))

        # Draw 1.3-sigma ellipses for both classes
        for m, S, stroke, fill in [(m1, S1, GREEN, SKY), (m2, S2, ORANGE, GOLD)]:
            vals, vecs = np.linalg.eigh(S)
            radii = 1.25 * np.sqrt(vals)
            pts = []
            for ang in t:
                v_loc = np.array([radii[0] * np.cos(ang), radii[1] * np.sin(ang)])
                pt = m + vecs @ v_loc
                pts.append((X(pt[0]), Y(pt[1])))
            b.append(poly(pts, stroke, 1.5, fill=fill, close=True, opacity=0.45))
            b.append(f'<circle cx="{X(m[0]):.1f}" cy="{Y(m[1]):.1f}" r="3" fill="{stroke}"/>')

        # Exact QDA boundary g1(x) - g2(x) = 0
        iS1, iS2 = np.linalg.inv(S1), np.linalg.inv(S2)
        ld1, ld2 = np.log(np.linalg.det(S1)), np.log(np.linalg.det(S2))

        def diff(gx, gy):
            dx1, dy1 = gx - m1[0], gy - m1[1]
            dx2, dy2 = gx - m2[0], gy - m2[1]
            q1 = iS1[0, 0] * dx1 ** 2 + 2 * iS1[0, 1] * dx1 * dy1 + iS1[1, 1] * dy1 ** 2
            q2 = iS2[0, 0] * dx2 ** 2 + 2 * iS2[0, 1] * dx2 * dy2 + iS2[1, 1] * dy2 ** 2
            return (np.log(p1) - 0.5 * q1 - 0.5 * ld1) - (np.log(p2) - 0.5 * q2 - 0.5 * ld2)

        segs = _contour_segments(diff, -2.4, 2.4, -1.25, 1.25, n=34)
        for (x1, y1), (x2, y2) in segs:
            b.append(f'<line x1="{X(x1):.1f}" y1="{Y(y1):.1f}" x2="{X(x2):.1f}" y2="{Y(y2):.1f}" stroke="{INK}" stroke-width="2" stroke-linecap="round"/>')
        b.append(text(ox + w_box / 2, oy + h_box - 10, sub, 11, MUTED))
    return svg(740, 342, b)


def lda_normal_rotation():
    """LDA normal w = Σ⁻¹(μ_B - μ_A) is rotated away from μ_B - μ_A along narrow variance."""
    mA = np.array([-0.85, -0.35])
    mB = np.array([0.85, 0.35])
    S = np.array([[0.70, 0.54], [0.54, 0.48]])
    iS = np.linalg.inv(S)
    d = mB - mA
    w = iS @ d
    w_unit = w / np.linalg.norm(w)
    d_unit = d / np.linalg.norm(d)
    mid = 0.5 * (mA + mB)

    cx, cy = 225, 138
    sc = 88.0
    X = lambda u: cx + u * sc
    Y = lambda v: cy - v * sc

    t = np.linspace(0, 2 * np.pi, 90)
    vals, vecs = np.linalg.eigh(S)
    radii = 1.15 * np.sqrt(vals)

    b = [f'<rect x="18" y="12" width="420" height="244" rx="8" fill="#fff" stroke="{LINE}"/>']
    for m, stroke, fill, lab in [(mA, GREEN, SKY, 'μ_A'), (mB, ORANGE, GOLD, 'μ_B')]:
        pts = [(X((m + vecs @ np.array([radii[0] * np.cos(a), radii[1] * np.sin(a)]))[0]),
                Y((m + vecs @ np.array([radii[0] * np.cos(a), radii[1] * np.sin(a)]))[1])) for a in t]
        b.append(poly(pts, stroke, 1.7, fill=fill, close=True, opacity=0.48))
        b.append(f'<circle cx="{X(m[0]):.1f}" cy="{Y(m[1]):.1f}" r="4" fill="{stroke}"/>')
        b.append(text(X(m[0]) + ( -10 if lab == 'μ_A' else 10), Y(m[1]) + (14 if lab == 'μ_A' else -8), lab, 12, stroke, 'end' if lab == 'μ_A' else 'start', '600'))

    # Segment between centers and naive perpendicular bisector
    b.append(f'<line x1="{X(mA[0]):.1f}" y1="{Y(mA[1]):.1f}" x2="{X(mB[0]):.1f}" y2="{Y(mB[1]):.1f}" stroke="{MUTED}" stroke-dasharray="4 4" stroke-width="1.3"/>')
    perp_d = np.array([-d_unit[1], d_unit[0]])
    b.append(f'<line x1="{X(mid[0] - 1.1*perp_d[0]):.1f}" y1="{Y(mid[1] - 1.1*perp_d[1]):.1f}" x2="{X(mid[0] + 1.1*perp_d[0]):.1f}" y2="{Y(mid[1] + 1.1*perp_d[1]):.1f}" stroke="{MUTED}" stroke-dasharray="5 4" stroke-width="1.5"/>')

    # Actual LDA boundary perpendicular to w
    perp_w = np.array([-w_unit[1], w_unit[0]])
    b.append(f'<line x1="{X(mid[0] - 1.18*perp_w[0]):.1f}" y1="{Y(mid[1] - 1.18*perp_w[1]):.1f}" x2="{X(mid[0] + 1.18*perp_w[0]):.1f}" y2="{Y(mid[1] + 1.18*perp_w[1]):.1f}" stroke="{INK}" stroke-width="2.4"/>')
    # Vector w from mid
    w_tip = mid + 0.95 * w_unit
    b.append(arrow(X(mid[0]), Y(mid[1]), X(w_tip[0]), Y(w_tip[1]), color=INK))
    b.append(text(X(w_tip[0]) + 8, Y(w_tip[1]) + 4, 'w = Σ⁻¹(μ_B − μ_A)', 11.5, INK, 'start', '600'))
    b.append(text(X(mid[0] + 1.05 * perp_w[0]) - 6, Y(mid[1] + 1.05 * perp_w[1]) + 14, 'граница LDA', 11.5, INK, 'end', '600'))
    b.append(text(X(mid[0] + 0.92 * perp_d[0]) - 6, Y(mid[1] + 0.92 * perp_d[1]) + 14, 'наивный перпендикуляр', 10.5, MUTED, 'end'))

    b += [
        box(454, 24, 212, 64, 'Общая ковариация Σ:\nразность средних μ_B − μ_A\nумножается на Σ⁻¹', SKY, GREEN, 11.5),
        box(454, 102, 212, 68, 'Поворот нормали:\nузкая ось облака весит больше,\nпоэтому нормаль уходит\nвперёд поперёк вытягивания', GOLD, ORANGE, 11.5),
        box(454, 184, 212, 58, 'Обычный перпендикуляр верен\nтолько при сферической\nматрице Σ = σ²I', '#fff', LINE, 11.5),
    ]
    return svg(680, 268, b)


def cov_regularization():
    """Effect of Σ_τ = Σ + τI on ill-conditioned covariance ellipse and κ_2."""
    t = np.linspace(0, 2 * np.pi, 100)
    th = 0.55
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    specs = [
        ('До регуляризации: Σ (τ = 0)', (1.25, 0.12), 'λ_min ≈ 0 → κ₂ = λ_max/λ_min ≫ 1', ORANGE, GOLD),
        ('После: Σ_τ = Σ + τI', (1.35, 0.62), 'те же оси, но κ₂ = (λ_max+τ)/(λ_min+τ) мал', GREEN, SKY),
    ]
    b = []
    for idx, (title, (rx, ry), sub, stroke, fill) in enumerate(specs):
        ox = 15 + idx * 355
        cx, cy = ox + 167, 130
        sc = 72.0
        b.append(f'<rect x="{ox}" y="12" width="335" height="236" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(ox + 167, 32, title, 13, INK, weight='600'))
        pts = [(cx + sc * (R @ np.array([rx * np.cos(a), ry * np.sin(a)]))[0],
                cy - sc * (R @ np.array([rx * np.cos(a), ry * np.sin(a)]))[1]) for a in t]
        b.append(poly(pts, stroke, 2.2, fill=fill, close=True, opacity=0.6))
        # Draw principal axes
        u1 = R @ np.array([rx, 0.0])
        u2 = R @ np.array([0.0, ry])
        b.append(f'<line x1="{cx - sc*u1[0]:.1f}" y1="{cy + sc*u1[1]:.1f}" x2="{cx + sc*u1[0]:.1f}" y2="{cy - sc*u1[1]:.1f}" stroke="{INK}" stroke-width="1.3" stroke-dasharray="4 3"/>')
        b.append(f'<line x1="{cx - sc*u2[0]:.1f}" y1="{cy + sc*u2[1]:.1f}" x2="{cx + sc*u2[0]:.1f}" y2="{cy - sc*u2[1]:.1f}" stroke="{stroke}" stroke-width="1.8"/>')
        b.append(text(cx + sc * u1[0] + 5, cy - sc * u1[1] - 4, '√λ_max' if idx == 0 else '√(λ_max+τ)', 11, INK, 'start'))
        b.append(text(cx - sc * u2[0] - 8, cy + sc * u2[1] + 12, '√λ_min' if idx == 0 else '√(λ_min+τ)', 11, stroke, 'end', '600'))
        b.append(text(ox + 167, 236, sub, 11.5, stroke if idx == 0 else GREEN))
    return svg(720, 260, b)


def likelihood_jump():
    """Sample censoring by largest drop in sorted likelihood π_(t) - π_(t+1)."""
    pis = [0.41, 0.39, 0.38, 0.36, 0.34, 0.33, 0.31, 0.29, 0.28, 0.26, 0.25, 0.24, 0.07, 0.04, 0.02]
    t_star = 12  # drop between index 12 (0.24) and 13 (0.07)
    ox, oy = 58, 224
    pw, ph = 395, 178
    X = lambda idx: ox + (idx + 0.5) * (pw / len(pis))
    Y = lambda v: oy - (v / 0.46) * ph

    b = [
        f'<rect x="18" y="12" width="450" height="236" rx="8" fill="#fff" stroke="{LINE}"/>',
        f'<rect x="{(X(t_star - 1) + X(t_star)) / 2:.1f}" y="26" width="{ox + pw - (X(t_star - 1) + X(t_star)) / 2:.1f}" height="{oy - 26}" fill="{GOLD}" fill-opacity=".35"/>',
        arrow(ox - 10, oy, ox + pw + 12, oy),
        arrow(ox, oy + 8, ox, 24),
        text(ox + pw + 8, oy + 17, 'ранг t', 11, INK, 'end'),
        text(ox - 6, 32, 'π_(t)', 11, INK, 'end'),
    ]
    x_cut = (X(t_star - 1) + X(t_star)) / 2
    b.append(f'<line x1="{x_cut:.1f}" y1="28" x2="{x_cut:.1f}" y2="{oy}" stroke="{ORANGE}" stroke-dasharray="5 3" stroke-width="1.6"/>')
    b.append(text(x_cut, 23, 'порог t*', 11, ORANGE, weight='600'))

    pts = [(X(i), Y(v)) for i, v in enumerate(pis)]
    b.append(poly(pts, MUTED, 1.4))
    for i, v in enumerate(pis):
        col = GREEN if i < t_star else ORANGE
        b.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="4.5" fill="{col}" stroke="#fff" stroke-width="1"/>')

    # Highlight largest jump
    b.append(f'<path d="M{X(t_star-1)+10:.1f} {Y(pis[t_star-1]):.1f}L{X(t_star-1)+10:.1f} {Y(pis[t_star]):.1f}" stroke="{ORANGE}" stroke-width="2" marker-start="url(#a)" marker-end="url(#a)"/>')
    b.append(text(X(t_star - 1) + 16, (Y(pis[t_star - 1]) + Y(pis[t_star])) / 2 + 4, 'max Δπ', 11.5, ORANGE, 'start', '600'))

    b += [
        box(482, 26, 202, 66, '1. Ранжируем объекты\nпо убыванию правдоподобия:\nπ_(1) ≥ π_(2) ≥ … ≥ π_(m)', '#fff', LINE, 11.5),
        box(482, 106, 202, 64, '2. Ищем наибольший скачок:\nt* = arg max (π_(t) − π_(t+1))\nправее порога — выбросы', GOLD, ORANGE, 11.5),
        box(482, 184, 202, 54, '3. Переоцениваем μ̂ и Σ̂\nбез отброшенных объектов', SKY, GREEN, 11.5),
    ]
    return svg(700, 260, b)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = [
        ('bayes-threshold-shift', bayes_threshold_shift),
        ('parzen-density-sum', parzen_density_sum),
        ('qda-six-cases', qda_six_cases),
        ('lda-normal-rotation', lda_normal_rotation),
        ('cov-regularization', cov_regularization),
        ('likelihood-jump', likelihood_jump),
    ]
    for name, fn in items:
        (OUT / f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
