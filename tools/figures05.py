"""Draw the static SVG figures of lecture 05 into mlcourse/ui/fig. Run: python -m tools.figures05"""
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


def decision_list():
    b = [box(10, 55, 70, 44, 'x')]
    xs = [120, 280, 470]
    names = ['R₁(x)?', 'R₂(x)?', 'R_T(x)?']
    for i, (x, s) in enumerate(zip(xs, names)):
        b.append(box(x, 55, 100, 44, s, SKY, GREEN))
        b.append(arrow(x + 50, 99, x + 50, 150))
        b.append(text(x + 62, 128, '1', 12, ORANGE, 'start'))
        b.append(box(x + 10, 152, 80, 38, f'c{"₁₂"[i]}' if i < 2 else 'c_T', GOLD, ORANGE))
    b += [arrow(80, 77, 118, 77), arrow(220, 77, 278, 77), text(249, 70, '0', 12),
          arrow(380, 77, 410, 77), text(430, 82, '…', 18, INK), arrow(445, 77, 468, 77), text(395, 70, '0', 12),
          arrow(570, 77, 610, 77), text(590, 70, '0', 12), box(612, 55, 70, 44, 'c₀', GOLD, ORANGE),
          text(647, 120, 'по умолчанию', 12)]
    return svg(700, 200, b)


def rule_shapes():
    """Four geometric rule types on 2D plane: threshold, conjunction, half-plane, ball."""
    titles = [
        ('Порог (пень)', 'f₁ ≤ a₁'),
        ('Конъюнкция', 'a₁≤f₁≤b₁ ∧ a₂≤f₂≤b₂'),
        ('Полуплоскость', 'w₁f₁ + w₂f₂ ≥ w₀'),
        ('Шар (компактность)', 'ρ(x, x₀) ≤ w₀'),
    ]
    # Sample points relative to [0..120] x [0..115] box
    greens = [(25, 32), (42, 48), (35, 68), (52, 36), (48, 82)]
    oranges = [(88, 28), (98, 60), (80, 92), (105, 86), (22, 98)]
    b = []
    for i, (title, formula) in enumerate(titles):
        ox = 14 + i * 182
        py = 42
        pw, ph = 158, 122
        b.append(f'<rect x="{ox}" y="12" width="168" height="196" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(ox + 84, 32, title, 13, INK, weight='600'))
        b.append(f'<rect x="{ox + 12}" y="{py}" width="{pw - 14}" height="{ph}" rx="4" fill="#fbfcfb" stroke="{LINE}"/>')
        rx, ry = ox + 12, py
        rw, rh = pw - 14, ph
        if i == 0:
            b.append(f'<rect x="{rx}" y="{ry}" width="72" height="{rh}" fill="{SKY}" fill-opacity=".8"/>')
            b.append(f'<line x1="{rx + 72}" y1="{ry}" x2="{rx + 72}" y2="{ry + rh}" stroke="{GREEN}" stroke-width="2" stroke-dasharray="5 3"/>')
        elif i == 1:
            b.append(f'<rect x="{rx + 14}" y="{ry + 18}" width="64" height="72" fill="{SKY}" fill-opacity=".85" stroke="{GREEN}" stroke-width="2"/>')
        elif i == 2:
            b.append(poly([(rx, ry), (rx + 95, ry), (rx + 42, ry + rh), (rx, ry + rh)], GREEN, 2, fill=SKY, close=True, opacity=0.8))
        else:
            b.append(f'<circle cx="{rx + 46}" cy="{ry + 55}" r="38" fill="{SKY}" fill-opacity=".85" stroke="{GREEN}" stroke-width="2"/>')
            b.append(f'<circle cx="{rx + 46}" cy="{ry + 55}" r="2.6" fill="{INK}"/>')
            b.append(text(rx + 52, ry + 52, 'x₀', 10, INK, 'start'))
        for gx, gy in greens:
            b.append(f'<circle cx="{rx + gx}" cy="{ry + gy}" r="3.6" fill="{GREEN}"/>')
        for ox_p, oy_p in oranges:
            b.append(f'<circle cx="{rx + ox_p}" cy="{ry + oy_p}" r="3.6" fill="{ORANGE}"/>')
        b.append(text(ox + 84, 192, formula, 11.5, GREEN if i != 2 else MUTED))
    return svg(742, 220, b)


def pn_pareto():
    """Rule quality plane (p, n): Pareto front layers and (ε, δ)-region."""
    ox, oy = 60, 225
    pw, ph = 370, 185
    P_max, N_max = 100.0, 50.0
    X = lambda p: ox + (p / P_max) * pw
    Y = lambda n: oy - (n / N_max) * ph

    # ε,δ region: n <= eps/(1-eps) * p  and p >= delta * (P+N)
    # Choose eps = 0.12 => n/p <= 0.136 -> at p=100, n=13.6; delta*(P+N) = 62
    p_min = 62.0
    slope_eps = 0.14
    reg = [(X(p_min), Y(0)), (X(100), Y(0)), (X(100), Y(100 * slope_eps)), (X(p_min), Y(p_min * slope_eps))]

    b = [
        f'<rect x="18" y="12" width="445" height="248" rx="8" fill="#fff" stroke="{LINE}"/>',
        poly(reg, GREEN, 1.2, fill=SKY, close=True, opacity=0.85),
        arrow(ox - 10, oy, ox + pw + 18, oy),
        arrow(ox, oy + 10, ox, oy - ph - 18),
        text(ox + pw + 14, oy + 18, 'p (своих)', 11.5, INK, 'end', '600'),
        text(ox - 8, oy - ph - 10, 'n (чужих)', 11.5, INK, 'end', '600'),
        # Random rule line n/p = N/P = 0.5
        f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(100):.1f}" y2="{Y(50):.1f}" stroke="{MUTED}" stroke-dasharray="4 4" stroke-width="1.3"/>',
        text(X(74), Y(43), 'случайное (n/p = N/P)', 10.5, MUTED, 'start'),
        # δ vertical bound & ε ray
        f'<line x1="{X(p_min):.1f}" y1="{Y(0):.1f}" x2="{X(p_min):.1f}" y2="{Y(44):.1f}" stroke="{GREEN}" stroke-dasharray="4 3" stroke-width="1.3"/>',
        text(X(p_min) - 6, Y(41), 'D_c ≥ δ', 11, GREEN, 'end'),
        f'<line x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(100):.1f}" y2="{Y(100 * slope_eps):.1f}" stroke="{ORANGE}" stroke-dasharray="5 3" stroke-width="1.4"/>',
        text(X(98), Y(100 * slope_eps) - 6, 'E_c ≤ ε', 11, ORANGE, 'end'),
    ]
    # Pareto front (non-dominated: increasing p and increasing n)
    front1 = [(48, 0), (66, 2), (80, 6), (91, 12), (97, 22)]
    # Staircase / polyline connecting front1
    b.append(poly([(X(p), Y(n)) for p, n in front1], ORANGE, 2.2))
    # Layer 2 & dominated rules
    other = [(28, 3), (40, 6), (56, 7), (70, 12), (84, 18), (35, 16), (50, 20), (62, 26), (76, 30), (22, 12), (88, 36)]
    for p, n in other:
        b.append(f'<circle cx="{X(p):.1f}" cy="{Y(n):.1f}" r="3.8" fill="{MUTED}" fill-opacity="0.7"/>')
    for p, n in front1:
        b.append(f'<circle cx="{X(p):.1f}" cy="{Y(n):.1f}" r="5.2" fill="{GOLD}" stroke="{ORANGE}" stroke-width="1.8"/>')

    b += [
        text(X(82), Y(2.2), 'ε,δ-область', 11, GREEN, 'middle', '600'),
        box(478, 22, 206, 62, 'Плоскость (p, n):\nхорошие правила — справа внизу\n(много своих, мало чужих)', '#fff', LINE, 11.5),
        box(478, 98, 206, 66, 'Парето-фронт (оранжевый):\nнельзя одновременно увеличить p\nи уменьшить n без потерь', GOLD, ORANGE, 11.5),
        box(478, 178, 206, 66, 'ε,δ-закономерность:\nдоля ошибок E_c = n/(p+n) ≤ ε\nполнота D_c = p/(P+N) ≥ δ', SKY, GREEN, 11.5),
    ]
    return svg(700, 270, b)


def entropy_gini():
    """Binary entropy H(q), scaled Gini 4q(1-q), and misclassification 2*min(q, 1-q)."""
    X = lambda q: 65 + q * 340
    Y = lambda v: 222 - v * 175
    q = np.linspace(0.001, 0.999, 200)
    ent = -q * np.log2(q) - (1.0 - q) * np.log2(1.0 - q)
    gini = 4.0 * q * (1.0 - q)
    err = 2.0 * np.minimum(q, 1.0 - q)

    b = [
        f'<rect x="18" y="12" width="435" height="238" rx="8" fill="#fff" stroke="{LINE}"/>',
        arrow(48, Y(0), 438, Y(0)),
        arrow(X(0), 232, X(0), 22),
        text(443, Y(0) + 17, 'q', 12, INK, 'end', '600'),
        text(X(0) - 8, 30, 'Φ(q)', 12, INK, 'end', '600'),
        f'<line x1="{X(0.5):.1f}" y1="{Y(0)}" x2="{X(0.5):.1f}" y2="{Y(1)}" stroke="{LINE}" stroke-dasharray="3 3"/>',
        text(X(0), Y(0) + 16, '0', 11, MUTED),
        text(X(0.5), Y(0) + 16, '0,5', 11, MUTED),
        text(X(1), Y(0) + 16, '1', 11, MUTED),
        text(X(0) - 8, Y(1) + 4, '1', 11, MUTED, 'end'),
        text(X(0) - 8, Y(0.5) + 4, '0,5', 11, MUTED, 'end'),
    ]
    curves = [
        ('Энтропия: −q log₂q − (1−q)log₂(1−q)', [(X(qi), Y(ei)) for qi, ei in zip(q, ent)], GREEN, '', 2.5),
        ('Джини: 4q(1 − q) (без логарифма)', [(X(qi), Y(gi)) for qi, gi in zip(q, gini)], ORANGE, '6 4', 2.4),
        ('Ошибка узла: 2 min(q, 1−q)', [(X(0), Y(0)), (X(0.5), Y(1)), (X(1), Y(0))], MUTED, '2 3', 2.0),
    ]
    for idx, (label, pts, col, dash, lw) in enumerate(curves):
        b.append(poly(pts, col, lw, dash=bool(dash)))
        da = f' stroke-dasharray="{dash}"' if dash else ''
        ly = 50 + idx * 42
        b.append(f'<line x1="468" y1="{ly}" x2="496" y2="{ly}" stroke="{col}" stroke-width="{lw}"{da}/>')
        b.append(text(504, ly + 4, label, 11.5, INK, 'start'))
    b.append(box(468, 172, 232, 64, 'Обе меры равны 0 у чистого узла\nи 1 при равных долях (q = 0,5).\nСтрогая вогнутость даёт Gain > 0', SKY, GREEN, 11.5))
    return svg(715, 260, b)


def tree_partition():
    """Linked 2D axis-aligned partition and its equivalent binary decision tree."""
    b = [
        f'<rect x="16" y="12" width="320" height="244" rx="8" fill="#fff" stroke="{LINE}"/>',
        text(176, 31, 'Разбиение плоскости признаков', 13, INK, weight='600'),
    ]
    # Plot box [55..315] x [45..225] (w=260, h=180)
    x0, y0, pw, ph = 55, 45, 260, 180
    sx = lambda u: x0 + u * pw
    sy = lambda v: y0 + (1.0 - v) * ph
    # Split 1: x1 <= 0.35 -> Leaf 1 (A, SKY)
    # Right side (x1 > 0.35): Split 2: x2 <= 0.50 -> Bottom (B, GOLD); Top (x2 > 0.50): Split 3: x1 <= 0.70 -> Leaf 3 (A, SKY), Leaf 4 (B, GOLD)
    b += [
        f'<rect x="{sx(0):.1f}" y="{sy(1):.1f}" width="{0.35 * pw:.1f}" height="{ph}" fill="{SKY}" fill-opacity=".8"/>',
        f'<rect x="{sx(0.35):.1f}" y="{sy(0.5):.1f}" width="{0.65 * pw:.1f}" height="{0.5 * ph:.1f}" fill="{GOLD}" fill-opacity=".55"/>',
        f'<rect x="{sx(0.35):.1f}" y="{sy(1):.1f}" width="{0.35 * pw:.1f}" height="{0.5 * ph:.1f}" fill="{SKY}" fill-opacity=".8"/>',
        f'<rect x="{sx(0.70):.1f}" y="{sy(1):.1f}" width="{0.30 * pw:.1f}" height="{0.5 * ph:.1f}" fill="{GOLD}" fill-opacity=".55"/>',
        f'<rect x="{x0}" y="{y0}" width="{pw}" height="{ph}" fill="none" stroke="{INK}" stroke-width="1.2"/>',
        f'<line x1="{sx(0.35):.1f}" y1="{sy(0):.1f}" x2="{sx(0.35):.1f}" y2="{sy(1):.1f}" stroke="{INK}" stroke-width="2"/>',
        f'<line x1="{sx(0.35):.1f}" y1="{sy(0.5):.1f}" x2="{sx(1):.1f}" y2="{sy(0.5):.1f}" stroke="{INK}" stroke-width="2"/>',
        f'<line x1="{sx(0.70):.1f}" y1="{sy(0.5):.1f}" x2="{sx(0.70):.1f}" y2="{sy(1):.1f}" stroke="{INK}" stroke-width="2"/>',
        text(sx(0.35), y0 + ph + 16, 'θ₁', 11.5, INK, weight='600'),
        text(sx(0.70), y0 + ph + 16, 'θ₃', 11.5, INK, weight='600'),
        text(x0 - 8, sy(0.5) + 4, 'θ₂', 11.5, INK, 'end', '600'),
        text(x0 + pw - 2, y0 + ph + 16, 'x₁', 11.5, MUTED, 'end'),
        text(x0 - 8, y0 + 10, 'x₂', 11.5, MUTED, 'end'),
        text(sx(0.17), sy(0.5), 'R₁ (A)', 12, GREEN, weight='600'),
        text(sx(0.68), sy(0.24), 'R₂ (B)', 12, ORANGE, weight='600'),
        text(sx(0.52), sy(0.76), 'R₃ (A)', 12, GREEN, weight='600'),
        text(sx(0.85), sy(0.76), 'R₄ (B)', 12, ORANGE, weight='600'),
    ]
    # Sample dots in regions
    for px, py, col in [(0.14, 0.25, GREEN), (0.24, 0.72, GREEN), (0.18, 0.85, GREEN),
                        (0.52, 0.20, ORANGE), (0.82, 0.32, ORANGE), (0.60, 0.12, ORANGE),
                        (0.46, 0.64, GREEN), (0.58, 0.88, GREEN),
                        (0.80, 0.65, ORANGE), (0.90, 0.86, ORANGE)]:
        b.append(f'<circle cx="{sx(px):.1f}" cy="{sy(py):.1f}" r="3.6" fill="{col}"/>')

    # Right panel: decision tree
    b.append(f'<rect x="352" y="12" width="352" height="244" rx="8" fill="#fff" stroke="{LINE}"/>')
    b.append(text(528, 31, 'Эквивалентное решающее дерево', 13, INK, weight='600'))
    # Nodes: root (475, 62), R1 (402, 134), n2 (555, 134), R2 (488, 206), n3 (625, 206) -> oops need 4th level or wider!
    # Put 3 levels cleanly:
    # Root (475, 58): x1 ≤ θ1
    #   Да -> R1 (395, 130)
    #   Нет -> n2 (555, 130): x2 ≤ θ2
    #     Да -> R2 (485, 208)
    #     Нет -> n3 (625, 198)? No, R3 & R4 need to sit below n3! Let's shift root to y=56, n2 to y=118, n3 to y=180, leaves at y=234?
    # Better: height=280 so leaves at 236 have plenty of room!
    b = [b[0], b[1]] + b[2:-2]  # rebuild cleanly with h=278
    b[0] = f'<rect x="16" y="12" width="320" height="252" rx="8" fill="#fff" stroke="{LINE}"/>'
    b.append(f'<rect x="352" y="12" width="352" height="252" rx="8" fill="#fff" stroke="{LINE}"/>')
    b.append(text(528, 31, 'Эквивалентное решающее дерево', 13, INK, weight='600'))
    # Root: x1 <= θ1 at (480, 56)
    b += [
        arrow(460, 74, 410, 108), text(425, 88, 'Да', 11, GREEN, 'end'),
        arrow(500, 74, 550, 108), text(536, 88, 'Нет', 11, MUTED, 'start'),
        box(435, 42, 90, 32, 'x₁ ≤ θ₁', '#fff', INK, 12),
        box(365, 110, 82, 34, 'R₁: A', SKY, GREEN, 12),
        box(515, 110, 90, 32, 'x₂ ≤ θ₂', '#fff', INK, 12),
        arrow(540, 142, 498, 174), text(510, 156, 'Да', 11, ORANGE, 'end'),
        arrow(580, 142, 616, 174), text(605, 156, 'Нет', 11, MUTED, 'start'),
        box(452, 176, 82, 34, 'R₂: B', GOLD, ORANGE, 12),
        box(580, 176, 90, 32, 'x₁ ≤ θ₃', '#fff', INK, 12),
        arrow(606, 208, 578, 224),
        arrow(644, 208, 666, 224),
        box(534, 225, 76, 30, 'R₃: A', SKY, GREEN, 11.5),
        box(620, 225, 76, 30, 'R₄: B', GOLD, ORANGE, 11.5),
    ]
    return svg(720, 276, b)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [
        ('decision-list', decision_list),
        ('rule-shapes', rule_shapes),
        ('pn-pareto', pn_pareto),
        ('entropy-gini', entropy_gini),
        ('tree-partition', tree_partition),
    ]:
        (OUT / f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()

