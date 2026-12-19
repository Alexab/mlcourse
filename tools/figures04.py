"""Draw the static SVG figures of lecture 04 into mlcourse/ui/fig. Run: python -m tools.figures04"""
import numpy as np
from tools.figures01 import OUT, INK, MUTED, GREEN, SKY, ORANGE, GOLD, LINE, svg, box, arrow, text


def poly(points, color=GREEN, width=2, dash=False, fill='none'):
    d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in points)
    s = ' stroke-dasharray="5 4"' if dash else ''
    return f'<path d="{d}" stroke="{color}" stroke-width="{width}" fill="{fill}"{s}/>'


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


def main():
    for name, fn in [('svm-slack', svm_slack), ('kernel-rings', kernel_rings), ('svm-network', svm_network)]:
        (OUT/f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
