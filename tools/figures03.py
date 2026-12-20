"""Draw the static SVG figures of lecture 03 into mlcourse/ui/fig. Run: python -m tools.figures03"""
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


def ravine_momentum():
    """Ravine Q(w1, w2) = (w1^2 + 8*w2^2)/2: GD zigzag vs Momentum/NAG damping."""
    b = []
    # Trajectory 1: GD with eta = 0.215
    gd = [(-2.1, 0.92)]
    eta = 0.215
    for _ in range(12):
        w1, w2 = gd[-1]
        gd.append((w1 - eta * w1, w2 - eta * 8.0 * w2))

    # Trajectory 2: Momentum (Polyak, gamma=0.65, eta=0.22)
    mom = [(-2.1, 0.92)]
    v1, v2 = 0.0, 0.0
    g, h = 0.65, 0.22
    for _ in range(14):
        w1, w2 = mom[-1]
        v1 = g * v1 + (1.0 - g) * w1
        v2 = g * v2 + (1.0 - g) * 8.0 * w2
        mom.append((w1 - h * v1, w2 - h * v2))

    # Trajectory 3: NAG (lookahead w - h*g*v)
    nag = [(-2.1, 0.92)]
    v1, v2 = 0.0, 0.0
    for _ in range(14):
        w1, w2 = nag[-1]
        la1, la2 = w1 - h * g * v1, w2 - h * g * v2
        v1 = g * v1 + (1.0 - g) * la1
        v2 = g * v2 + (1.0 - g) * 8.0 * la2
        nag.append((w1 - h * v1, w2 - h * v2))

    t = np.linspace(0, 2 * np.pi, 100)
    levels = [0.4, 1.2, 2.5, 4.5]
    panels = [
        ('Градиентный спуск (зигзаг)', [(gd, ORANGE, 'GD: поперечные перескоки')]),
        ('Momentum и метод Нестерова (NAG)', [(mom, GREEN, 'Momentum'), (nag, INK, 'NAG (взгляд вперёд)')]),
    ]
    for p_idx, (title, trajs) in enumerate(panels):
        ox = 15 + p_idx * 355
        cx, cy = ox + 195, 130
        sx, sy = 56, 72
        X = lambda u: cx + u * sx
        Y = lambda v: cy - v * sy
        b.append(f'<rect x="{ox}" y="12" width="335" height="238" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(ox + 167, 31, title, 13, INK, weight='600'))
        b.append(f'<line x1="{ox + 18}" y1="{cy}" x2="{ox + 318}" y2="{cy}" stroke="{LINE}" stroke-width="1"/>')
        b.append(f'<line x1="{cx}" y1="42" x2="{cx}" y2="218" stroke="{LINE}" stroke-width="1"/>')
        for lv in levels:
            rx = np.sqrt(2 * lv)
            ry = np.sqrt(2 * lv / 8.0)
            pts = [(X(rx * np.cos(a)), Y(ry * np.sin(a))) for a in t]
            b.append(poly(pts, '#cbd9d5', 1.1, close=True))
        b.append(f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{INK}"/>')
        b.append(text(cx + 8, cy + 14, 'w*', 11, INK, 'start', '600'))
        for idx_t, (pts_w, col, lab) in enumerate(trajs):
            pix = [(X(u), Y(v)) for u, v in pts_w]
            b.append(poly(pix, col, 2.2 if idx_t == 0 else 1.8, dash=(idx_t == 1)))
            for px, py in pix:
                b.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.7" fill="{col}"/>')
        b.append(f'<circle cx="{X(-2.1):.1f}" cy="{Y(0.92):.1f}" r="4.5" fill="{GOLD}" stroke="{INK}" stroke-width="1.3"/>')
        b.append(text(X(-2.1) - 6, Y(0.92) - 8, 'w₀', 11, INK, 'end', '600'))
        b.append(text(ox + 315, cy - 6, 'w₁', 11, MUTED, 'end'))
        b.append(text(cx + 8, 52, 'w₂', 11, MUTED, 'start'))
        if p_idx == 0:
            b.append(text(ox + 167, 236, 'поперечная ось сдерживает шаг η', 11.5, ORANGE))
        else:
            b.append(f'<line x1="{ox + 28}" y1="232" x2="{ox + 56}" y2="232" stroke="{GREEN}" stroke-width="2.2"/>')
            b.append(text(ox + 62, 236, 'Momentum', 11.5, GREEN, 'start'))
            b.append(f'<line x1="{ox + 150}" y1="232" x2="{ox + 178}" y2="232" stroke="{INK}" stroke-width="1.8" stroke-dasharray="5 4"/>')
            b.append(text(ox + 184, 236, 'NAG (быстрее тормозит)', 11.5, INK, 'start'))
    return svg(720, 260, b)


def margin_geometry():
    """Geometry of linear classifier s(x)=<w,x>+b, normal w, projection x_proj and signed margin."""
    # Separating line from (60, 225) to (340, 35)
    p1 = np.array([75.0, 225.0])
    p2 = np.array([335.0, 35.0])
    v = p2 - p1
    u = v / np.linalg.norm(v)
    # Normal pointing up-left (green +1 side): n = (-u_y, u_x)? Let's check: u = (260, -190)/norm -> u_x > 0, u_y < 0.
    # For SVG y-down, (u_y, -u_x) points (-, -) = up-left! Let's verify: (-190, -260)/norm -> up-left.
    # Down-right normal is (-u_y, u_x) = (+190, +260)/norm -> down-right.
    n_plus = np.array([u[1], -u[0]])  # points up-left (+1 side)
    b = [
        f'<rect x="18" y="12" width="405" height="240" rx="8" fill="#fff" stroke="{LINE}"/>',
        poly([(18, 12), (366, 12), (55, 252), (18, 252)], 'none', 0, fill=SKY, close=True, opacity=0.7),
        f'<line x1="55" y1="240" x2="366" y2="12" stroke="{INK}" stroke-width="2.3"/>',
        text(135, 34, 'класс +1 (s > 0)', 12, GREEN, 'start', '600'),
        text(406, 240, 'класс −1 (s < 0)', 12, ORANGE, 'end', '600'),
        text(318, 72, 's(x) = 0', 12, INK, 'start', '600'),
    ]
    # Normal vector w anchored on the line at mid-point
    mid = 0.52 * p1 + 0.48 * p2
    wend = mid + 65 * n_plus
    b.append(arrow(mid[0], mid[1], wend[0], wend[1], color=INK))
    b.append(text(wend[0] - 8, wend[1] - 6, 'w', 13, INK, 'end', '600'))
    # Right-angle marker at mid
    ra1 = mid + 10 * u
    ra2 = mid + 10 * u + 10 * n_plus
    ra3 = mid + 10 * n_plus
    b.append(poly([ra1, ra2, ra3], MUTED, 1.2))

    # Sample 1: correct +1 point (up-left of line)
    q1_proj = 0.28 * p1 + 0.72 * p2
    q1 = q1_proj + 72 * n_plus
    b.append(f'<line x1="{q1[0]:.1f}" y1="{q1[1]:.1f}" x2="{q1_proj[0]:.1f}" y2="{q1_proj[1]:.1f}" stroke="{GREEN}" stroke-dasharray="4 3" stroke-width="1.5"/>')
    b.append(f'<circle cx="{q1[0]:.1f}" cy="{q1[1]:.1f}" r="5" fill="{GREEN}"/>')
    b.append(f'<circle cx="{q1_proj[0]:.1f}" cy="{q1_proj[1]:.1f}" r="3" fill="{INK}"/>')
    b.append(text(q1[0] - 8, q1[1] - 7, 'x (y=+1, M>0)', 11, GREEN, 'end'))
    b.append(text(q1_proj[0] + 8, q1_proj[1] + 13, 'x_proj', 11, MUTED, 'start'))

    # Sample 2: misclassified +1 point on the -1 side (down-right)
    q2_proj = 0.72 * p1 + 0.28 * p2
    q2 = q2_proj - 64 * n_plus
    b.append(f'<line x1="{q2[0]:.1f}" y1="{q2[1]:.1f}" x2="{q2_proj[0]:.1f}" y2="{q2_proj[1]:.1f}" stroke="{ORANGE}" stroke-dasharray="4 3" stroke-width="1.5"/>')
    b.append(f'<circle cx="{q2[0]:.1f}" cy="{q2[1]:.1f}" r="5" fill="{GREEN}" stroke="{ORANGE}" stroke-width="2"/>')
    b.append(text(q2[0] + 8, q2[1] + 4, 'ошибка (y=+1, M<0)', 11, ORANGE, 'start'))

    # Right explanation panel
    b.append(box(440, 22, 245, 58, 'Оценка и проекция:\ns(x) = ⟨w, x⟩ + b\nx_proj = x − (s(x)/‖w‖²) w', SKY, GREEN, 12))
    b.append(box(440, 96, 245, 64, 'Функциональный отступ:\nM = y · s(x)\nM > 0 — сторона верна, M < 0 — ошибка', GOLD, ORANGE, 12))
    b.append(box(440, 176, 245, 64, 'Расстояние до границы:\nd = y · s(x) / ‖w‖ = M / ‖w‖\nинвариантно к масштабу αw, αb', '#fff', LINE, 12))
    return svg(700, 265, b)


def loss_approximations():
    """Threshold loss [M < 0] and 6 smooth/piecewise upper bounds on one axis."""
    X = lambda m: 245 + m * 86
    Y = lambda l: 235 - l * 48
    m = np.linspace(-2.1, 2.3, 320)
    curves = [
        ('[M < 0] — пороговая', None, INK, '', 2.6),
        ('V(M) = (1 − M)₊ (SVM)', np.maximum(0.0, 1.0 - m), GREEN, '', 2.3),
        ('H(M) = (−M)₊ (перцептрон)', np.maximum(0.0, -m), '#2b6f9b', '7 4', 2.0),
        ('L(M) = log₂(1 + e⁻ᴹ) (логист.)', np.log2(1.0 + np.exp(-m)), ORANGE, '', 2.3),
        ('Q(M) = (1 − M)² (Фишер)', (1.0 - m) ** 2, '#8b5e83', '4 3', 1.9),
        ('S(M) = 2(1 + eᴹ)⁻¹ (нейросети)', 2.0 / (1.0 + np.exp(m)), '#7e8c45', '2 3', 2.1),
        ('E(M) = e⁻ᴹ (AdaBoost)', np.exp(-m), '#a52a2a', '10 3 2 3', 1.9),
    ]
    b = [
        f'<rect x="20" y="14" width="445" height="248" rx="8" fill="#fff" stroke="{LINE}"/>',
        arrow(35, Y(0), 455, Y(0)),
        arrow(X(0), 245, X(0), 22),
        text(452, Y(0) + 16, 'M', 12, INK, 'end', '600'),
        text(X(0) - 8, 30, '𝓛(M)', 12, INK, 'end', '600'),
    ]
    for tick in [-2, -1, 0, 1, 2]:
        b.append(f'<line x1="{X(tick):.1f}" y1="{Y(0)-3}" x2="{X(tick):.1f}" y2="{Y(0)+3}" stroke="{MUTED}"/>')
        b.append(text(X(tick), Y(0) + 17, str(tick).replace('-', '−'), 11, MUTED))
    for yt in [1, 2, 3, 4]:
        b.append(f'<line x1="{X(0)-3}" y1="{Y(yt):.1f}" x2="{X(0)+3}" y2="{Y(yt):.1f}" stroke="{MUTED}"/>')
        b.append(text(X(0) - 8, Y(yt) + 4, str(yt), 11, MUTED, 'end'))

    # Step function [M < 0]
    b.append(poly([(X(-2.1), Y(1)), (X(0), Y(1)), (X(0), Y(0)), (X(2.3), Y(0))], INK, 2.6))
    for idx, (label, vals, col, dash, w) in enumerate(curves):
        if vals is not None:
            pts = [(X(mi), Y(vi)) for mi, vi in zip(m, vals) if vi <= 4.35]
            da = f' stroke-dasharray="{dash}"' if dash else ''
            d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
            b.append(f'<path d="{d}" stroke="{col}" stroke-width="{w}" fill="none"{da}/>')
        ly = 36 + idx * 32
        da = f' stroke-dasharray="{dash}"' if dash else ''
        b.append(f'<line x1="480" y1="{ly}" x2="508" y2="{ly}" stroke="{col}" stroke-width="{w}"{da}/>')
        b.append(text(516, ly + 4, label, 11.5, INK, 'start'))
    b.append(text(X(1.75), Y(2.2), 'Q растёт при M > 1', 11, '#8b5e83'))
    b.append(text(X(-0.9), Y(0.32), 'H < 1 на (−1, 0)', 11, '#2b6f9b'))
    b.append(text(595, 260, 'все кроме H и S — верхние оценки [M < 0]', 11, MUTED))
    return svg(730, 280, b)


def l1_l2_geometry():
    """L1 diamond vs L2 circle touching loss contours at sparse vertex vs dense point."""
    b = []
    t = np.linspace(0, 2 * np.pi, 100)
    # Center of OLS minimum w_ols at (1.55, 0.95)
    # Contours: ((u - 1.55)/1.1)^2 + ((v - 0.95)/0.55)^2 rotated?
    # Better: tilted ellipses so tangent with circle is clearly interior (u>0, v>0) and with L1 diamond hits (0, 1) vertex!
    # With center (0.55, 1.55) and vertical-ish/tilted ellipse:
    # Let's check: diamond corners (0,1), (1,0), (0,-1), (-1,0).
    # If w_ols = (0.35, 1.75) and ellipse axes rotated slightly: tangent hits (0, 1) cleanly on diamond, and hits ~(0.22, 0.97) on circle!
    th = 0.35
    ct, st = np.cos(th), np.sin(th)
    w_ols = (0.42, 1.72)

    for idx, (title, sub, is_l1) in enumerate([
        ('L1 (LASSO): |w₁| + |w₂| ≤ κ', 'касание в вершине: w₁ = 0 (отбор)', True),
        ('L2 (Ridge): w₁² + w₂² ≤ κ²', 'касание внутри квадранта: w₁, w₂ ≠ 0', False),
    ]):
        ox = 15 + idx * 345
        cx, cy = ox + 135, 175
        sc = 62
        X = lambda u: cx + u * sc
        Y = lambda v: cy - v * sc
        b.append(f'<rect x="{ox}" y="12" width="325" height="236" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(ox + 162, 31, title, 13, INK, weight='600'))
        b.append(arrow(ox + 30, cy, ox + 285, cy))
        b.append(arrow(cx, 228, cx, 42))
        b.append(text(ox + 282, cy + 15, 'w₁', 11, MUTED, 'end'))
        b.append(text(cx - 10, 50, 'w₂', 11, MUTED, 'end'))
        if is_l1:
            r_c = 1.0
            pts_c = [(X(r_c), Y(0)), (X(0), Y(r_c)), (X(-r_c), Y(0)), (X(0), Y(-r_c))]
            b.append(poly(pts_c, GREEN, 2.2, fill=SKY, close=True, opacity=0.75))
            sol = (0.0, 1.0)
        else:
            b.append(f'<circle cx="{cx}" cy="{cy}" r="{sc}" fill="{SKY}" fill-opacity=".75" stroke="{GREEN}" stroke-width="2.2"/>')
            sol = (0.28, 0.96)
        # Ellipses centered at w_ols
        for k in [0.42, 0.80, 1.18]:
            a, bb_e = 0.82 * k, 0.56 * k
            pts_e = []
            for ang in t:
                du = a * np.cos(ang)
                dv = bb_e * np.sin(ang)
                u = w_ols[0] + du * ct - dv * st
                v = w_ols[1] + du * st + dv * ct
                pts_e.append((X(u), Y(v)))
            b.append(poly(pts_e, ORANGE, 1.4 if k < 1.1 else 1.8, close=True))
        b.append(f'<circle cx="{X(w_ols[0]):.1f}" cy="{Y(w_ols[1]):.1f}" r="4.2" fill="{ORANGE}"/>')
        b.append(text(X(w_ols[0]) + 8, Y(w_ols[1]) + 4, 'w_МНК', 11, ORANGE, 'start', '600'))
        b.append(f'<circle cx="{X(sol[0]):.1f}" cy="{Y(sol[1]):.1f}" r="5.2" fill="{GOLD}" stroke="{INK}" stroke-width="1.6"/>')
        b.append(text(X(sol[0]) - 8, Y(sol[1]) + 15, 'w*', 12, INK, 'end', '600'))
        b.append(text(ox + 162, 238, sub, 11.5, GREEN if is_l1 else MUTED))
    return svg(700, 260, b)


def ols_projection():
    """Geometric projection of y onto span(X): residual r = y - Xw* orthogonal to span(X)."""
    # Subspace parallelogram in oblique projection
    o = np.array([130.0, 185.0])
    e1 = np.array([190.0, 0.0])
    e2 = np.array([75.0, -48.0])
    plane = [o - 0.15 * e1 - 0.2 * e2, o + 1.15 * e1 - 0.2 * e2, o + 1.15 * e1 + 1.25 * e2, o - 0.15 * e1 + 1.25 * e2]
    yhat = o + 0.65 * e1 + 0.55 * e2
    y = yhat + np.array([0.0, -110.0])
    x1 = o + 0.72 * e1
    x2 = o + 0.80 * e2
    b = [
        poly(plane, GREEN, 1.3, fill=SKY, close=True, opacity=0.75),
        text(o[0] + 140, o[1] + 42, 'подпространство столбцов span(X)', 12, GREEN),
        arrow(o[0], o[1], x1[0], x1[1], color=GREEN),
        text(x1[0] + 6, x1[1] - 6, 'x₁', 12, GREEN, 'start', '600'),
        arrow(o[0], o[1], x2[0], x2[1], color=GREEN),
        text(x2[0] - 8, x2[1] - 4, 'x₂', 12, GREEN, 'end', '600'),
        arrow(o[0], o[1], yhat[0], yhat[1], color=INK),
        text(yhat[0] + 10, yhat[1] + 12, 'ŷ = Xw* = P_X y', 12.5, INK, 'start', '600'),
        arrow(o[0], o[1], y[0], y[1], color=ORANGE),
        text(y[0] - 10, y[1] + 6, 'y', 13, ORANGE, 'end', '600'),
        arrow(yhat[0], yhat[1], y[0], y[1], color=ORANGE),
        text(yhat[0] + 10, (yhat[1] + y[1]) / 2, 'остаток r = y − Xw*', 12, ORANGE, 'start', '600'),
    ]
    # Right angle marker between r (vertical up) and vector from yhat toward o
    d_in = (o - yhat) / np.linalg.norm(o - yhat)
    r_up = np.array([0.0, -1.0])
    ra1 = yhat + 12 * d_in
    ra2 = yhat + 12 * d_in + 12 * r_up
    ra3 = yhat + 12 * r_up
    b.append(poly([ra1, ra2, ra3], INK, 1.3))
    b.append(f'<circle cx="{o[0]:.1f}" cy="{o[1]:.1f}" r="3.5" fill="{INK}"/>')
    b.append(text(o[0] - 10, o[1] + 12, '0', 11, INK, 'end'))
    # Right side summary
    b.append(box(445, 32, 220, 56, 'Минимум нормы остатка:\n‖y − Xw‖² → min_w', '#fff', LINE, 12))
    b.append(box(445, 102, 220, 56, 'Ортогональность:\nXᵀ(y − Xw*) = 0  (r ⊥ X)', SKY, GREEN, 12))
    b.append(box(445, 172, 220, 56, 'Нормальная система:\nXᵀXw* = Xᵀy', GOLD, ORANGE, 12))
    return svg(680, 255, b)


def irls_scheme():
    """IRLS cycle diagram + weight curve D(p) = p(1 - p)."""
    b = [
        box(20, 30, 170, 52, '1. Оценка и вероятности\ns = Xw,  p = σ(s)', SKY, GREEN, 12),
        arrow(190, 56, 232, 56),
        box(234, 30, 200, 52, '2. Веса и рабочий отклик\nDᵢᵢ = pᵢ(1−pᵢ),  z = s + (y−p)/D', GOLD, ORANGE, 12),
        arrow(334, 82, 334, 132),
        box(115, 134, 290, 54, '3. Шаг взвешенного МНК (Ньютон)\n(XᵀDX + λI) w_new = XᵀDz', SKY, GREEN, 12),
        f'<path d="M115 161 L65 161 L65 84" stroke="{MUTED}" stroke-width="1.6" fill="none" marker-end="url(#a)" stroke-dasharray="5 4"/>',
        text(225, 212, 'повторять до сходимости w_new ≈ w', 12, MUTED),
    ]
    # Right side inset: D(p) = p(1-p)
    ox, oy = 475, 192
    pw = 205
    ph = 115
    X = lambda p: ox + p * pw
    Y = lambda d: oy - d * 4 * ph
    p = np.linspace(0, 1, 80)
    b += [
        f'<rect x="455" y="18" width="250" height="222" rx="8" fill="#fff" stroke="{LINE}"/>',
        text(580, 37, 'Вес объекта D = p(1 − p)', 13, INK, weight='600'),
        arrow(ox - 10, oy, ox + pw + 12, oy),
        arrow(ox, oy + 8, ox, oy - ph - 22),
        text(ox + pw + 10, oy + 15, 'p', 11, INK, 'end'),
        text(ox - 6, oy - ph - 14, 'D', 11, INK, 'end'),
        poly([(X(pi), Y(pi * (1 - pi))) for pi in p], ORANGE, 2.4),
        f'<line x1="{X(0.5):.1f}" y1="{oy}" x2="{X(0.5):.1f}" y2="{Y(0.25):.1f}" stroke="{MUTED}" stroke-dasharray="3 3"/>',
        f'<circle cx="{X(0.5):.1f}" cy="{Y(0.25):.1f}" r="4" fill="{ORANGE}"/>',
        text(X(0.5), oy + 15, '0,5', 11, MUTED),
        text(X(0), oy + 15, '0', 11, MUTED),
        text(X(1), oy + 15, '1', 11, MUTED),
        text(X(0.5), Y(0.25) - 10, 'макс. 0,25 у границы', 11, ORANGE),
        text(580, 230, 'уверенные (p≈0,1) почти не весят', 11, MUTED),
    ]
    return svg(720, 250, b)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = [
        ('ravine-momentum', ravine_momentum),
        ('margin-geometry', margin_geometry),
        ('loss-approximations', loss_approximations),
        ('l1-l2-geometry', l1_l2_geometry),
        ('ols-projection', ols_projection),
        ('irls-scheme', irls_scheme),
    ]
    for name, fn in items:
        (OUT / f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
