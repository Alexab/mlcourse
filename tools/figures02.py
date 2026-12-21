"""Draw the static SVG figures of lecture 02 into mlcourse/ui/fig. Run: python -m tools.figures02"""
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


def minkowski_balls():
    """Unit balls ρ_p(x, 0) = 1 for p = 0.5, 1, 2, ∞."""
    b = []
    specs = [
        (0.5, 'p = 0,5', 'не метрика', ORANGE, GOLD),
        (1.0, 'p = 1', 'манхэттенское', GREEN, SKY),
        (2.0, 'p = 2', 'евклидово', GREEN, SKY),
        (np.inf, 'p = ∞', 'Чебышёва', GREEN, SKY),
    ]
    r = 56
    for i, (p, title, sub, stroke, fill) in enumerate(specs):
        cx, cy = 95 + i * 182, 118
        b.append(f'<rect x="{cx - 82}" y="12" width="164" height="202" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(cx, 32, title, 14, INK, weight='600'))
        b.append(f'<line x1="{cx - 68}" y1="{cy}" x2="{cx + 68}" y2="{cy}" stroke="{LINE}" stroke-width="1.2"/>')
        b.append(f'<line x1="{cx}" y1="{cy - 68}" x2="{cx}" y2="{cy + 68}" stroke="{LINE}" stroke-width="1.2"/>')
        if np.isinf(p):
            pts = [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
        else:
            t = np.linspace(0, 2 * np.pi, 240, endpoint=False)
            c, s = np.cos(t), np.sin(t)
            rad = (np.abs(c) ** p + np.abs(s) ** p) ** (-1.0 / p)
            pts = [(cx + r * rad[k] * c[k], cy - r * rad[k] * s[k]) for k in range(len(t))]
        b.append(poly(pts, stroke, 2.2, fill=fill, close=True, opacity=0.65))
        b.append(text(cx + r + 7, cy - 4, '1', 11, MUTED, 'start'))
        b.append(text(cx + 8, cy - r - 4, '1', 11, MUTED, 'start'))
        b.append(text(cx, 202, sub, 12, stroke if p == 0.5 else MUTED))
    return svg(740, 224, b)


def _clip_halfplane(poly_pts, a, b, c):
    """Clip convex polygon to a*x + b*y <= c."""
    if not poly_pts:
        return []
    out = []
    n = len(poly_pts)
    for i in range(n):
        p1 = poly_pts[i]
        p2 = poly_pts[(i + 1) % n]
        d1 = a * p1[0] + b * p1[1] - c
        d2 = a * p2[0] + b * p2[1] - c
        in1, in2 = d1 <= 1e-9, d2 <= 1e-9
        if in1 and in2:
            out.append(p2)
        elif in1 and not in2:
            t = d1 / (d1 - d2)
            out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
        elif not in1 and in2:
            t = d1 / (d1 - d2)
            out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
            out.append(p2)
    return out


def voronoi_1nn():
    """Exact Voronoi cells for 1NN with an isolated noise outlier island."""
    # Points in [20..390] x [25..245], cls: 0=green, 1=orange
    pts = [
        (75, 70, 0), (130, 58, 0), (85, 130, 0), (150, 120, 1),  # (150,120) is noise inside green!
        (95, 195, 0), (175, 185, 0), (195, 72, 0),
        (260, 68, 1), (325, 75, 1), (255, 145, 1), (335, 150, 1), (285, 210, 1),
    ]
    bbox = [(20.0, 25.0), (390.0, 25.0), (390.0, 245.0), (20.0, 245.0)]
    b = []
    for i, (xi, yi, ci) in enumerate(pts):
        cell = list(bbox)
        for j, (xj, yj, _) in enumerate(pts):
            if i == j:
                continue
            a = xj - xi
            bb = yj - yi
            c = 0.5 * (xj * xj - xi * xi + yj * yj - yi * yi)
            cell = _clip_halfplane(cell, a, bb, c)
        if cell:
            fill = GOLD if i == 3 else (SKY if ci == 0 else '#fbeae3')
            stroke = ORANGE if i == 3 else '#94afa8'
            b.append(poly(cell, stroke, 1.5 if i == 3 else 1.0, fill=fill, close=True, opacity=0.72 if i == 3 else 0.7))
    b.append(f'<rect x="20" y="25" width="370" height="220" rx="6" fill="none" stroke="{LINE}" stroke-width="1.4"/>')
    for i, (xi, yi, ci) in enumerate(pts):
        if ci == 0:
            b.append(f'<circle cx="{xi}" cy="{yi}" r="5" fill="{GREEN}" stroke="#fff" stroke-width="1.2"/>')
        else:
            r = 5.5 if i == 3 else 4.5
            b.append(f'<rect x="{xi - r}" y="{yi - r}" width="{2 * r}" height="{2 * r}" rx="1.5" fill="{ORANGE}" stroke="#fff" stroke-width="1.2"/>')
    b.append(text(205, 17, 'Диаграмма Вороного классификатора 1NN', 13, INK, weight='600'))
    b.append(arrow(445, 118, 172, 120, color=ORANGE))
    b.append(box(415, 32, 265, 56, 'Ячейка Вороного:\nзона влияния ближайшего соседа', SKY, GREEN, 12))
    b.append(box(415, 102, 265, 62, 'Островок шума:\nодна неверная метка в 1NN\nзахватывает окрестность', GOLD, ORANGE, 12))
    b.append(box(415, 178, 265, 56, 'Переход к kNN (k > 1)\nсглаживает границу и убирает\nодиночные островки', '#fff', LINE, 12))
    return svg(700, 260, b)


def feature_scale():
    """Effect of feature scale before vs after standardization."""
    b = []
    # Left panel: unscaled (x1 in 0..2000, x2 in 0..4)
    ox1, oy1 = 55, 200
    b.append(f'<rect x="15" y="10" width="315" height="246" rx="8" fill="#fff" stroke="{LINE}"/>')
    b.append(text(172, 30, 'До нормировки: x₁ в мм, x₂ в кг', 13, INK, weight='600'))
    b.append(arrow(ox1, oy1, ox1 + 250, oy1))
    b.append(arrow(ox1, oy1, ox1, oy1 - 150))
    b.append(text(ox1 + 245, oy1 + 16, 'x₁ (мм)', 11, MUTED, 'end'))
    b.append(text(ox1 - 8, oy1 - 142, 'x₂', 11, MUTED, 'end'))
    qx, qy = 145, 146
    ax, ay = 240, 142
    bx, by = 160, 68
    b.append(f'<circle cx="{qx}" cy="{qy}" r="84" fill="{GOLD}" fill-opacity=".35" stroke="{ORANGE}" stroke-dasharray="5 3" stroke-width="1.5"/>')
    b.append(arrow(qx, qy, bx, by + 6, color=ORANGE))
    b.append(f'<circle cx="{ax}" cy="{ay}" r="5.5" fill="{GREEN}"/>')
    b.append(text(ax + 10, ay + 4, 'A (Δx₁=100, Δx₂=0)', 11, GREEN, 'start'))
    b.append(f'<circle cx="{bx}" cy="{by}" r="5.5" fill="{ORANGE}"/>')
    b.append(text(bx + 10, by + 4, 'B (Δx₁=20, Δx₂=2)', 11, ORANGE, 'start'))
    b.append(f'<circle cx="{qx}" cy="{qy}" r="5.5" fill="{INK}"/>')
    b.append(text(qx - 10, qy + 4, 'x′', 12, INK, 'end', '600'))
    b.append(text(172, 242, 'ρ(x′, B) ≈ 20 < ρ(x′, A) = 100 → сосед B', 11, ORANGE))

    # Right panel: standardized z1, z2
    ox2, oy2 = 405, 200
    b.append(f'<rect x="365" y="10" width="320" height="246" rx="8" fill="#fff" stroke="{LINE}"/>')
    b.append(text(525, 30, 'После стандартизации (z-шкала)', 13, INK, weight='600'))
    b.append(arrow(ox2, oy2, ox2 + 250, oy2))
    b.append(arrow(ox2, oy2, ox2, oy2 - 150))
    b.append(text(ox2 + 245, oy2 + 16, 'z₁ = (x₁−μ₁)/σ₁', 11, MUTED, 'end'))
    b.append(text(ox2 - 6, oy2 - 142, 'z₂', 11, MUTED, 'end'))
    qx2, qy2 = 495, 148
    ax2, ay2 = 540, 148
    bx2, by2 = 504, 66
    b.append(f'<circle cx="{qx2}" cy="{qy2}" r="52" fill="{SKY}" fill-opacity=".6" stroke="{GREEN}" stroke-dasharray="5 3" stroke-width="1.5"/>')
    b.append(arrow(qx2, qy2, ax2 - 6, ay2, color=GREEN))
    b.append(f'<circle cx="{ax2}" cy="{ay2}" r="5.5" fill="{GREEN}"/>')
    b.append(text(ax2 + 10, ay2 + 4, 'A (Δz₁=0,5, Δz₂=0)', 11, GREEN, 'start'))
    b.append(f'<circle cx="{bx2}" cy="{by2}" r="5.5" fill="{ORANGE}"/>')
    b.append(text(bx2 + 10, by2 + 4, 'B (Δz₁=0,1, Δz₂=2)', 11, ORANGE, 'start'))
    b.append(f'<circle cx="{qx2}" cy="{qy2}" r="5.5" fill="{INK}"/>')
    b.append(text(qx2 - 10, qy2 + 4, 'x′', 12, INK, 'end', '600'))
    b.append(text(525, 242, 'ρ(x′, A) = 0,5 < ρ(x′, B) ≈ 2,0 → сосед A', 11, GREEN))
    return svg(700, 268, b)


def parzen_kernels():
    """Five standard Parzen window kernels K(r) normalized to unit integral."""
    X = lambda r: 235 + r * 125
    Y = lambda k: 225 - k * 175
    r = np.linspace(-1.6, 1.6, 321)
    mask = np.abs(r) <= 1.0
    kernels = [
        ('Прямоугольное: ½[|r|≤1]', np.where(mask, 0.5, 0.0), '#6d8a8e', '6 3', 1.9),
        ('Треугольное: (1−|r|)₊', np.maximum(0.0, 1.0 - np.abs(r)), MUTED, '2 3', 2.1),
        ('Епанечникова: ¾(1−r²)₊', np.where(mask, 0.75 * (1.0 - r ** 2), 0.0), GREEN, '', 2.5),
        ('Квартическое: ¹⁵⁄₁₆(1−r²)²₊', np.where(mask, (15.0 / 16.0) * (1.0 - r ** 2) ** 2, 0.0), INK, '9 4', 2.1),
        ('Гауссово: (2π)⁻¹/² exp(−r²/2)', np.exp(-0.5 * r ** 2) / np.sqrt(2 * np.pi), ORANGE, '', 2.4),
    ]
    b = [
        f'<rect x="25" y="15" width="420" height="235" rx="8" fill="#fff" stroke="{LINE}"/>',
        f'<line x1="{X(-1):.1f}" y1="25" x2="{X(-1):.1f}" y2="225" stroke="{LINE}" stroke-dasharray="3 3"/>',
        f'<line x1="{X(1):.1f}" y1="25" x2="{X(1):.1f}" y2="225" stroke="{LINE}" stroke-dasharray="3 3"/>',
        arrow(35, Y(0), 435, Y(0)),
        arrow(X(0), 232, X(0), 22),
        text(432, Y(0) + 18, 'r = ρ/h', 11, INK, 'end'),
        text(X(0) - 8, 30, 'K(r)', 11, INK, 'end'),
        text(X(-1), Y(0) + 16, '−1', 11, MUTED),
        text(X(0) - 8, Y(0) + 16, '0', 11, MUTED),
        text(X(1), Y(0) + 16, '1', 11, MUTED),
        text(X(0) - 8, Y(1) + 4, '1', 11, MUTED, 'end'),
        text(X(0) - 8, Y(0.5) + 4, '0,5', 11, MUTED, 'end'),
    ]
    for idx, (label, vals, color, dash, w) in enumerate(kernels):
        pts = [(X(r[i]), Y(vals[i])) for i in range(len(r))]
        da = f' stroke-dasharray="{dash}"' if dash else ''
        d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
        b.append(f'<path d="{d}" stroke="{color}" stroke-width="{w}" fill="none"{da}/>')
        ly = 45 + idx * 38
        b.append(f'<line x1="462" y1="{ly}" x2="494" y2="{ly}" stroke="{color}" stroke-width="{w}"{da}/>')
        b.append(text(502, ly + 4, label, 12, INK, 'start'))
    b.append(text(585, 240, 'гауссово > 0 везде, остальные финитны', 11, MUTED))
    return svg(720, 265, b)


def nw_boundary_effect():
    """Boundary bias of Nadaraya-Watson (local constant) vs LOWESS (local linear)."""
    rng = np.random.default_rng(7)
    xs = np.linspace(0.08, 0.96, 18)
    f_true = lambda u: 0.25 + 0.65 * u + 0.14 * np.sin(2.5 * u)
    ys = f_true(xs) + rng.normal(0, 0.045, len(xs))

    grid = np.linspace(0.06, 0.98, 90)
    h = 0.22
    nw = []
    lowess = []
    for x0 in grid:
        w = np.exp(-0.5 * ((x0 - xs) / (0.45 * h)) ** 2)
        nw.append(np.sum(w * ys) / np.sum(w))
        # Local linear fit at x0
        dx = xs - x0
        s0 = np.sum(w)
        s1 = np.sum(w * dx)
        s2 = np.sum(w * dx * dx)
        t0 = np.sum(w * ys)
        t1 = np.sum(w * dx * ys)
        det = s0 * s2 - s1 * s1
        a0 = (s2 * t0 - s1 * t1) / det if abs(det) > 1e-9 else t0 / s0
        lowess.append(a0)

    X = lambda u: 55 + u * 430
    Y = lambda v: 225 - v * 175
    b = [
        f'<rect x="18" y="12" width="485" height="236" rx="8" fill="#fff" stroke="{LINE}"/>',
        f'<rect x="{X(0.92 - 0.14):.1f}" y="22" width="{X(0.92 + 0.14) - X(0.92 - 0.14):.1f}" height="203" fill="{GOLD}" fill-opacity=".35"/>',
        f'<line x1="{X(0.92):.1f}" y1="22" x2="{X(0.92):.1f}" y2="225" stroke="{ORANGE}" stroke-dasharray="4 3"/>',
        arrow(42, 225, 492, 225),
        arrow(55, 232, 55, 20),
        text(488, 241, 'x', 11, INK, 'end'),
        text(44, 30, 'y', 11, INK, 'end'),
        poly([(X(u), Y(f_true(u))) for u in grid], MUTED, 1.3, True),
        poly([(X(u), Y(v)) for u, v in zip(grid, nw)], ORANGE, 2.5),
        poly([(X(u), Y(v)) for u, v in zip(grid, lowess)], GREEN, 2.4),
    ]
    for xi, yi in zip(xs, ys):
        b.append(f'<circle cx="{X(xi):.1f}" cy="{Y(yi):.1f}" r="3.6" fill="{GREEN}" stroke="#fff" stroke-width="0.9"/>')
    b += [
        text(X(0.92) - 4, 38, 'край выборки', 11, ORANGE, 'end'),
        box(518, 25, 170, 58, 'Окно у правого края:\nсоседи только слева,\nвсе они ниже', GOLD, ORANGE, 11.5),
        box(518, 98, 170, 56, 'Надарая — Ватсон\n(локальная константа)\nзанижает у края', '#fff', ORANGE, 11.5),
        box(518, 168, 170, 56, 'LOWESS\n(локальная прямая)\nсохраняет наклон', SKY, GREEN, 11.5),
        text(260, 243, 'пунктир — истинная зависимость', 11, MUTED),
    ]
    return svg(700, 260, b)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = [
        ('minkowski-balls', minkowski_balls),
        ('voronoi-1nn', voronoi_1nn),
        ('feature-scale', feature_scale),
        ('parzen-kernels', parzen_kernels),
        ('nw-boundary-effect', nw_boundary_effect),
    ]
    for name, fn in items:
        (OUT / f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
