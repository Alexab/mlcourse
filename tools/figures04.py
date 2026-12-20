"""Draw the static SVG figures of lecture 04 into mlcourse/ui/fig. Run: python -m tools.figures04"""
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


def svm_slack():
    """Feasible region of ξ for a given margin M: ξ ≥ 1 − M and ξ ≥ 0."""
    X = lambda m: 60 + (m + 2) * 90
    Y = lambda v: 230 - v * 60
    region = [(X(-2), Y(3)), (X(1), Y(0)), (X(3), Y(0)), (X(3), Y(3.3)), (X(-2), Y(3.3))]
    b = [poly(region, 'none', 0, fill=SKY),
         arrow(40, Y(0), 520, Y(0)), arrow(X(0), 250, X(0), 15),
         text(515, Y(0) + 20, 'M'), text(X(0) - 12, 22, 'ξ'),
         poly([(X(-2), Y(3)), (X(1), Y(0)), (X(3), Y(0))], ORANGE, 3),
         poly([(X(-2), Y(3)), (X(1), Y(0))], MUTED, 1.2, True),
         text(X(1), Y(0) + 20, '1'), text(X(-1), Y(0) + 20, '−1'),
         text(X(2.1), Y(2.2), 'допустимые ξ', 13, GREEN),
         text(X(-0.6), Y(0.9), 'ξ = (1 − M)₊', 14, ORANGE, 'start', '600'),
         text(X(1.3), Y(1.2), 'ξ ≥ 1 − M', 12, MUTED, 'start'),
         text(X(2.4), Y(0) - 8, 'ξ ≥ 0', 12, MUTED)]
    return svg(540, 260, b)


def kernel_rings():
    rng = np.random.default_rng(0)
    b = []
    # left: rings on the plane
    for r, color in ((1, GREEN), (2.2, ORANGE)):
        for a in np.linspace(0, 2*np.pi, 18, endpoint=False):
            rr = r + rng.normal(0, .12)
            x, y = 140 + 45*rr*np.cos(a), 140 - 45*rr*np.sin(a)
            b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"/>')
    b.append(f'<ellipse cx="140" cy="140" rx="72" ry="72" fill="none" stroke="{INK}" stroke-dasharray="5 4"/>')
    b += [text(140, 270, 'ℝ²: прямая не разделяет', 13), arrow(270, 140, 340, 140), text(305, 128, 'ψ', 15, INK)]
    # right: projection of (x1², √2x1x2, x2²) drawn as isometric
    def iso(u, v, w):
        return 450 + (u - v)*26, 220 - (u + v)*13 - w*32
    for r, color in ((1, GREEN), (2.2, ORANGE)):
        for a in np.linspace(0, 2*np.pi, 18, endpoint=False):
            rr = r + rng.normal(0, .12)
            x1, x2 = rr*np.cos(a), rr*np.sin(a)
            px, py = iso(x1*x1, x2*x2, np.sqrt(2)*x1*x2/3)
            b.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{color}"/>')
    plane = [iso(2.4, 0, 1), iso(0, 2.4, 1), iso(0, 2.4, -1), iso(2.4, 0, -1)]
    b.insert(0, poly(plane + [plane[0]], INK, 1, True, fill='#ffdfaa55'))
    o = iso(0, 0, 0)
    b += [arrow(*o, *iso(5.5, 0, 0)), arrow(*o, *iso(0, 5.5, 0)), text(*iso(5.9, 0, 0), 'x₁²', 12), text(*iso(0, 6.2, 0), 'x₂²', 12),
          text(450, 270, 'ℝ³: классы разделяет плоскость x₁² + x₂² = const', 13)]
    return svg(640, 285, b)


def svm_network():
    b = []
    xs = [(40, 70), (40, 150), (40, 230)]
    labels = ['x¹', 'x²', 'xᵈ']
    hs = [(260, 40), (260, 115), (260, 190), (260, 265)]
    for (x, y), s in zip(xs, labels):
        b.append(box(x - 30, y - 20, 60, 40, s, '#fff', GREEN))
    for i, (x, y) in enumerate(hs):
        for (u, v) in xs:
            b.append(f'<path d="M{u+30} {v}L{x-48} {y}" stroke="{LINE}" stroke-width="1.2"/>')
        b.append(box(x - 48, y - 20, 96, 40, 'K(x, xₕ)' if i == 3 else f'K(x, x{"₁₂₃"[i]})', SKY, GREEN, 13))
        b.append(arrow(x + 48, y, 438, 152))
        b.append(text((x + 48 + 438)/2 + 5, (y + 152)/2 - 6, 'λₕyₕ' if i == 3 else f'λ{"₁₂₃"[i]}y{"₁₂₃"[i]}', 12, ORANGE))
    b += [text(260, 168, '⋮', 16), text(40, 197, '⋮', 16),
          box(440, 127, 90, 50, 'Σ − w₀', GOLD, ORANGE), arrow(530, 152, 568, 152), box(570, 127, 80, 50, 'sign', GOLD, ORANGE),
          text(40, 300, 'признаки', 12), text(260, 305, 'h опорных объектов', 12), text(545, 210, 'a(x)', 13, INK)]
    return svg(670, 320, b)


def svm_margin_width():
    """Optimal separating hyperplane and margin strip of width 2 / ||w||."""
    # Separating line through (210, 140) with direction u = (0.76, -0.65) -> upward right
    u = np.array([0.76, -0.65])
    u = u / np.linalg.norm(u)
    n = np.array([u[1], -u[0]])  # (-0.65, -0.76) points up-left (+1 side)
    c = np.array([210.0, 138.0])
    half_w = 46.0

    def seg(offset):
        p = c + offset * n
        return p - 135 * u, p + 135 * u

    p0a, p0b = seg(0)
    ppa, ppb = seg(half_w)
    pma, pmb = seg(-half_w)
    strip = [ppa, ppb, pmb, pma]

    b = [
        f'<rect x="16" y="12" width="400" height="244" rx="8" fill="#fff" stroke="{LINE}"/>',
        poly(strip, 'none', 0, fill=SKY, close=True, opacity=0.8),
        f'<line x1="{p0a[0]:.1f}" y1="{p0a[1]:.1f}" x2="{p0b[0]:.1f}" y2="{p0b[1]:.1f}" stroke="{INK}" stroke-width="2.2"/>',
        f'<line x1="{ppa[0]:.1f}" y1="{ppa[1]:.1f}" x2="{ppb[0]:.1f}" y2="{ppb[1]:.1f}" stroke="{GREEN}" stroke-width="1.6" stroke-dasharray="5 4"/>',
        f'<line x1="{pma[0]:.1f}" y1="{pma[1]:.1f}" x2="{pmb[0]:.1f}" y2="{pmb[1]:.1f}" stroke="{ORANGE}" stroke-width="1.6" stroke-dasharray="5 4"/>',
    ]
    # Support vectors on boundaries
    sv_p1 = c + half_w * n - 45 * u
    sv_p2 = c + half_w * n + 55 * u
    sv_m1 = c - half_w * n + 10 * u
    for pt, col, lab in [(sv_p1, GREEN, 'x₊'), (sv_p2, GREEN, ''), (sv_m1, ORANGE, 'x₋')]:
        b.append(f'<circle cx="{pt[0]:.1f}" cy="{pt[1]:.1f}" r="8" fill="none" stroke="{INK}" stroke-width="1.3"/>')
        b.append(f'<circle cx="{pt[0]:.1f}" cy="{pt[1]:.1f}" r="4.5" fill="{col}"/>')
        if lab:
            b.append(text(pt[0] - 11 if col == GREEN else pt[0] + 12, pt[1] - 6 if col == GREEN else pt[1] + 12, lab, 12, INK, 'end' if col == GREEN else 'start', '600'))
    # Non-support points outside margin
    for off, s, col in [(76, -65, GREEN), (92, 5, GREEN), (68, 70, GREEN), (105, -25, GREEN),
                        (-74, -55, ORANGE), (-88, 35, ORANGE), (-66, 75, ORANGE), (-102, -10, ORANGE)]:
        pt = c + off * n + s * u
        b.append(f'<circle cx="{pt[0]:.1f}" cy="{pt[1]:.1f}" r="4.5" fill="{col}"/>')
    # Double arrow showing margin width 2/||w||
    w1 = c - half_w * n - 68 * u
    w2 = c + half_w * n - 68 * u
    b.append(f'<path d="M{w1[0]:.1f} {w1[1]:.1f}L{w2[0]:.1f} {w2[1]:.1f}" stroke="{INK}" stroke-width="1.6" marker-start="url(#a)" marker-end="url(#a)"/>')
    b.append(text(w2[0] - 8, w2[1] - 8, '2 / ‖w‖', 13, INK, 'end', '600'))
    # Normal vector w
    n_start = c + 85 * u
    n_end = n_start + 46 * n
    b.append(arrow(n_start[0], n_start[1], n_end[0], n_end[1], color=INK))
    b.append(text(n_end[0] - 6, n_end[1] - 6, 'w', 12, INK, 'end', '600'))
    # Right side equations
    b += [
        box(432, 22, 234, 60, 'Опорные гиперплоскости:\n⟨w, x⟩ − w₀ = +1  (класс +1)\n⟨w, x⟩ − w₀ = −1  (класс −1)', SKY, GREEN, 11.5),
        box(432, 98, 234, 68, 'Ширина разделяющей полосы:\n⟨x₊ − x₋, w⟩ / ‖w‖ = 2 / ‖w‖\nшире полоса ⇔ меньше ‖w‖²', GOLD, ORANGE, 11.5),
        box(432, 182, 234, 62, 'Жёсткий SVM:\n½‖w‖² → min,   Mᵢ ≥ 1\nопорные объекты задают границу', '#fff', LINE, 11.5),
    ]
    return svg(680, 268, b)


def kkt_three_types():
    """Three KKT object types in soft-margin SVM: peripheral, margin SV, violator SV."""
    u = np.array([0.78, -0.62])
    u = u / np.linalg.norm(u)
    n = np.array([u[1], -u[0]])
    c = np.array([205.0, 140.0])
    half_w = 48.0

    def seg(offset):
        p = c + offset * n
        return p - 135 * u, p + 135 * u

    p0a, p0b = seg(0)
    ppa, ppb = seg(half_w)
    pma, pmb = seg(-half_w)
    b = [
        f'<rect x="16" y="12" width="388" height="250" rx="8" fill="#fff" stroke="{LINE}"/>',
        poly([ppa, ppb, pmb, pma], 'none', 0, fill=SKY, close=True, opacity=0.75),
        f'<line x1="{p0a[0]:.1f}" y1="{p0a[1]:.1f}" x2="{p0b[0]:.1f}" y2="{p0b[1]:.1f}" stroke="{INK}" stroke-width="2.1"/>',
        f'<line x1="{ppa[0]:.1f}" y1="{ppa[1]:.1f}" x2="{ppb[0]:.1f}" y2="{ppb[1]:.1f}" stroke="{GREEN}" stroke-width="1.5" stroke-dasharray="5 4"/>',
        f'<line x1="{pma[0]:.1f}" y1="{pma[1]:.1f}" x2="{pmb[0]:.1f}" y2="{pmb[1]:.1f}" stroke="{ORANGE}" stroke-width="1.5" stroke-dasharray="5 4"/>',
        text(58, 34, 'M ≥ 1', 11, GREEN, 'start', '600'),
        text(335, 245, 'M ≥ 1 (класс −1)', 11, ORANGE, 'end', '600'),
    ]
    # 1. Peripheral points (outside strip)
    for off, s, col in [(82, -55, GREEN), (90, 20, GREEN), (78, 75, GREEN),
                        (-84, -45, ORANGE), (-92, 30, ORANGE), (-76, 80, ORANGE)]:
        pt = c + off * n + s * u
        b.append(f'<circle cx="{pt[0]:.1f}" cy="{pt[1]:.1f}" r="4.2" fill="{col}" fill-opacity="0.55"/>')
    p_per = c + 82 * n - 55 * u
    b.append(text(p_per[0] - 8, p_per[1] - 6, 'П (λ=0)', 11, MUTED, 'end'))

    # 2. Margin support vectors (M = 1)
    for off, s, col, lab in [(half_w, -35, GREEN, 'Г (0<λ<C)'), (half_w, 60, GREEN, ''), (-half_w, 25, ORANGE, 'Г')]:
        pt = c + off * n + s * u
        b.append(f'<circle cx="{pt[0]:.1f}" cy="{pt[1]:.1f}" r="8" fill="none" stroke="{INK}" stroke-width="1.4"/>')
        b.append(f'<circle cx="{pt[0]:.1f}" cy="{pt[1]:.1f}" r="4.5" fill="{col}"/>')
        if lab:
            b.append(text(pt[0] - 10 if col == GREEN else pt[0] + 10, pt[1] - 8 if col == GREEN else pt[1] + 14, lab, 11, INK, 'end' if col == GREEN else 'start', '600'))

    # 3. Violators with slack ξ_i > 0
    # Green inside strip (0 < M < 1)
    v1_wall = c + half_w * n + 10 * u
    v1 = c + 12 * n + 10 * u
    b.append(arrow(v1_wall[0], v1_wall[1], v1[0], v1[1], color=ORANGE))
    b.append(f'<circle cx="{v1[0]:.1f}" cy="{v1[1]:.1f}" r="8" fill="{GOLD}" stroke="{ORANGE}" stroke-width="1.6"/>')
    b.append(f'<circle cx="{v1[0]:.1f}" cy="{v1[1]:.1f}" r="4.5" fill="{GREEN}"/>')
    b.append(text(v1[0] - 11, v1[1] + 4, 'Н (λ=C, ξ>0)', 11, ORANGE, 'end', '600'))

    # Orange across separating line (M < 0)
    v2_wall = c - half_w * n - 55 * u
    v2 = c + 18 * n - 55 * u
    b.append(arrow(v2_wall[0], v2_wall[1], v2[0], v2[1], color=ORANGE))
    b.append(f'<circle cx="{v2[0]:.1f}" cy="{v2[1]:.1f}" r="8" fill="{GOLD}" stroke="{ORANGE}" stroke-width="1.6"/>')
    b.append(f'<circle cx="{v2[0]:.1f}" cy="{v2[1]:.1f}" r="4.5" fill="{ORANGE}"/>')
    b.append(text(v2[0] + 11, v2[1] - 6, 'Н (M<0)', 11, ORANGE, 'start', '600'))

    # Table of 3 KKT types on right
    b += [
        text(560, 26, 'Три типа объектов по ККТ', 13, INK, weight='600'),
        box(420, 40, 282, 62, '1. Периферийный (П)\nλᵢ = 0,  ξᵢ = 0,  Mᵢ ≥ 1\nне влияет на границу', '#fff', LINE, 11.5),
        box(420, 114, 282, 64, '2. Опорный граничный (Г)\n0 < λᵢ < C,  ξᵢ = 0,  Mᵢ = 1\nлежит точно на краю полосы', SKY, GREEN, 11.5),
        box(420, 190, 282, 66, '3. Опорный нарушитель (Н)\nλᵢ = C,  ξᵢ > 0,  Mᵢ < 1\nвнутри полосы или за границей', GOLD, ORANGE, 11.5),
    ]
    return svg(720, 274, b)


def penalties_l1_l2_sfm_rfm():
    """1D regularizer profiles R(w) for L2, L1, SFM, and RFM."""
    X = lambda w: 235 + w * 92
    Y = lambda r: 232 - r * 54
    w = np.linspace(-2.1, 2.1, 421)
    mu = 0.8
    l2 = 0.5 * w ** 2
    l1 = mu * np.abs(w)
    sfm = np.where(np.abs(w) <= mu, 2.0 * mu * np.abs(w), mu ** 2 + w ** 2) * 0.55
    # Keep exact textbook scale so all 4 are clearly legible; note exact formulas in legend!
    # Wait: if we plot exact formulas with mu=0.8:
    # at w=2: L2 = 0.5*4 = 2.0; L1 = 0.8*2 = 1.6; SFM(w=2) = 0.64 + 4 = 4.64 (a bit tall);
    # with mu=0.6: L1(2)=1.2, SFM(0.6)=0.72, SFM(1.5)=0.36+2.25=2.61, L2=w^2/2 -> at 1.8 is 1.62, RFM=ln(1+4*w^2)?
    # Let's use exact formulas from 04.07 with mu = 0.7 (and y-range 0..3.6):
    mu = 0.7
    l2 = 0.5 * w ** 2
    l1 = mu * np.abs(w)
    sfm = np.where(np.abs(w) <= mu, 2.0 * mu * np.abs(w), mu ** 2 + w ** 2)
    rfm = np.log(1.0 + 3.0 * w ** 2)

    b = [
        f'<rect x="20" y="14" width="430" height="242" rx="8" fill="#fff" stroke="{LINE}"/>',
        arrow(35, Y(0), 440, Y(0)),
        arrow(X(0), 242, X(0), 22),
        text(436, Y(0) + 16, 'w', 12, INK, 'end', '600'),
        text(X(0) - 8, 30, 'R(w)', 12, INK, 'end', '600'),
    ]
    for tick in [-2, -1, 0, 1, 2]:
        b.append(f'<line x1="{X(tick):.1f}" y1="{Y(0)-3}" x2="{X(tick):.1f}" y2="{Y(0)+3}" stroke="{MUTED}"/>')
        b.append(text(X(tick), Y(0) + 16, str(tick).replace('-', '−'), 11, MUTED))
    # Mark SFM join at |w| = mu
    for sgn in [-1, 1]:
        xj = X(sgn * mu)
        yj = Y(2.0 * mu * mu)
        b.append(f'<line x1="{xj:.1f}" y1="{Y(0)}" x2="{xj:.1f}" y2="{yj:.1f}" stroke="{LINE}" stroke-dasharray="3 3"/>')
    curves = [
        ('L2: ½ w² (гладкий в 0, группировка)', l2, MUTED, '6 4', 2.0),
        ('L1 (LASSO): μ|w| (излом в 0 → нули)', l1, GREEN, '', 2.4),
        ('SFM: 2μ|w| / (μ²+w²) (склейка в |w|=μ)', sfm, INK, '', 2.3),
        ('RFM: ln(1+μw²) (невыпуклый, острый пик)', rfm, ORANGE, '', 2.4),
    ]
    for idx, (label, vals, col, dash, lw) in enumerate(curves):
        pts = [(X(wi), Y(vi)) for wi, vi in zip(w, vals) if vi <= 3.7]
        da = f' stroke-dasharray="{dash}"' if dash else ''
        d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
        b.append(f'<path d="{d}" stroke="{col}" stroke-width="{lw}" fill="none"{da}/>')
        ly = 44 + idx * 46
        b.append(f'<line x1="464" y1="{ly}" x2="492" y2="{ly}" stroke="{col}" stroke-width="{lw}"{da}/>')
        b.append(text(500, ly + 4, label, 11.5, INK, 'start'))
    for sgn in [-1, 1]:
        b.append(f'<circle cx="{X(sgn * mu):.1f}" cy="{Y(2.0 * mu * mu):.1f}" r="3.8" fill="{GOLD}" stroke="{INK}" stroke-width="1.2"/>')
    b.append(text(X(mu) + 6, Y(2 * mu * mu) + 12, 'стык |w|=μ', 10.5, INK, 'start'))
    b.append(text(592, 240, 'излом в 0 даёт точный отбор признаков', 11, MUTED))
    return svg(735, 270, b)


def svr_tube():
    """SVR ε-insensitive tube around regression curve f(x) with slack ξ+ and ξ-."""
    X = lambda u: 50 + u * 410
    Y = lambda v: 135 - v * 58
    xs = np.linspace(0.05, 0.95, 60)
    f = lambda u: 0.75 * np.sin(4.2 * (u - 0.1)) + 0.15 * (u - 0.5)
    eps = 0.48
    upper = [(X(u), Y(f(u) + eps)) for u in xs]
    lower = [(X(u), Y(f(u) - eps)) for u in xs]
    band = upper + list(reversed(lower))

    b = [
        f'<rect x="18" y="12" width="448" height="242" rx="8" fill="#fff" stroke="{LINE}"/>',
        poly(band, 'none', 0, fill=SKY, close=True, opacity=0.8),
        poly(upper, GREEN, 1.5, True),
        poly(lower, GREEN, 1.5, True),
        poly([(X(u), Y(f(u))) for u in xs], INK, 2.3),
        arrow(34, 242, 456, 242),
        arrow(44, 248, 44, 20),
        text(452, 236, 'x', 11, INK, 'end'),
        text(36, 30, 'y', 11, INK, 'end'),
    ]
    # Points: inside tube, on wall, outside top (ξ+), outside bottom (ξ-)
    pts_in = [0.10, 0.22, 0.42, 0.54, 0.74, 0.88]
    offs_in = [0.12, -0.22, 0.28, -0.15, -0.25, 0.18]
    for u, dy in zip(pts_in, offs_in):
        b.append(f'<circle cx="{X(u):.1f}" cy="{Y(f(u) + dy):.1f}" r="3.8" fill="{MUTED}"/>')
    # On wall
    for u, sgn in [(0.31, 1), (0.65, -1)]:
        px, py = X(u), Y(f(u) + sgn * eps)
        b.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="7.5" fill="none" stroke="{INK}" stroke-width="1.3"/>')
        b.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.2" fill="{GREEN}"/>')
    # Outside top: ξ+
    u_top, dy_top = 0.18, 1.05
    px, py_pt, py_wall = X(u_top), Y(f(u_top) + dy_top), Y(f(u_top) + eps)
    b.append(arrow(px, py_wall, px, py_pt + 5, color=ORANGE))
    b.append(f'<circle cx="{px:.1f}" cy="{py_pt:.1f}" r="4.8" fill="{ORANGE}" stroke="{INK}" stroke-width="1.2"/>')
    b.append(text(px + 8, (py_pt + py_wall) / 2, 'ξᵢ⁺', 12, ORANGE, 'start', '600'))
    # Outside bottom: ξ-
    u_bot, dy_bot = 0.80, -1.02
    px2, py2_pt, py2_wall = X(u_bot), Y(f(u_bot) + dy_bot), Y(f(u_bot) - eps)
    b.append(arrow(px2, py2_wall, px2, py2_pt - 5, color=ORANGE))
    b.append(f'<circle cx="{px2:.1f}" cy="{py2_pt:.1f}" r="4.8" fill="{ORANGE}" stroke="{INK}" stroke-width="1.2"/>')
    b.append(text(px2 + 8, (py2_pt + py2_wall) / 2 + 4, 'ξᵢ⁻', 12, ORANGE, 'start', '600'))
    # ε brace on curve
    u_e = 0.48
    b.append(f'<path d="M{X(u_e):.1f} {Y(f(u_e)):.1f}L{X(u_e):.1f} {Y(f(u_e)+eps):.1f}" stroke="{GREEN}" stroke-width="1.5"/>')
    b.append(text(X(u_e) + 5, Y(f(u_e) + 0.5 * eps) + 4, 'ε', 12, GREEN, 'start', '600'))

    # Right panel: loss inset + summary
    b += [
        box(480, 22, 204, 62, 'Трубка ширины 2ε:\nточки внутри (|rᵢ| ≤ ε)\nполучают нулевой штраф', SKY, GREEN, 11.5),
        box(480, 96, 204, 58, 'Опорные объекты:\nтолько точки на стенках\nи вне трубки (ξ⁺ > 0 или ξ⁻ > 0)', GOLD, ORANGE, 11.5),
    ]
    # Mini hinge-tube loss plot L_ε(r) = max(0, |r| - ε)
    ox, oy = 582, 232
    b += [
        f'<rect x="480" y="166" width="204" height="88" rx="8" fill="#fff" stroke="{LINE}"/>',
        text(582, 182, 'Потеря L_ε(r) = (|r| − ε)₊', 11.5, INK, weight='600'),
        arrow(496, oy, 668, oy),
        arrow(ox, oy + 6, ox, 190),
        poly([(505, 196), (552, oy), (612, oy), (659, 196)], ORANGE, 2.2),
        text(552, oy + 13, '−ε', 10, MUTED),
        text(612, oy + 13, '+ε', 10, MUTED),
        text(666, oy + 13, 'r', 10, INK),
    ]
    return svg(700, 268, b)


def main():
    for name, fn in [
        ('svm-slack', svm_slack),
        ('kernel-rings', kernel_rings),
        ('svm-network', svm_network),
        ('svm-margin-width', svm_margin_width),
        ('kkt-three-types', kkt_three_types),
        ('penalties-l1-l2-sfm-rfm', penalties_l1_l2_sfm_rfm),
        ('svr-tube', svr_tube),
    ]:
        (OUT / f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()

