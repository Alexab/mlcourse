"""Draw the static SVG figures of lecture 07 into mlcourse/ui/fig. Run: python -m tools.figures07"""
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


def cluster_shapes():
    """Three cluster structures (blobs, moons, rings): k-means vs DBSCAN."""
    rng = np.random.default_rng(3)
    b = []
    titles = [
        ('1. Облака (blobs)', 'k-средних и DBSCAN справляются'),
        ('2. Две луны (moons)', 'k-средних режет луны, DBSCAN — нет'),
        ('3. Кольца (rings)', 'k-средних делит пополам, DBSCAN точен'),
    ]
    for idx, (title, sub) in enumerate(titles):
        ox = 14 + idx * 242
        cx, cy = ox + 114, 126
        b.append(f'<rect x="{ox}" y="12" width="228" height="222" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(cx, 32, title, 13, INK, weight='600'))
        if idx == 0:
            c1 = rng.normal([-0.72, 0.25], 0.22, (14, 2))
            c2 = rng.normal([0.72, -0.25], 0.22, (14, 2))
            b.append(f'<line x1="{cx + 42}" y1="52" x2="{cx - 42}" y2="196" stroke="{INK}" stroke-dasharray="5 4" stroke-width="1.5"/>')
            for pts, col in [(c1, GREEN), (c2, ORANGE)]:
                for x, y in pts:
                    b.append(f'<circle cx="{cx + x*55:.1f}" cy="{cy - y*55:.1f}" r="3.6" fill="{col}"/>')
        elif idx == 1:
            t1 = np.linspace(0.08, np.pi - 0.08, 16)
            m1 = np.column_stack([np.cos(t1) - 0.45, np.sin(t1) - 0.25]) + rng.normal(0, 0.05, (16, 2))
            m2 = np.column_stack([1.0 - np.cos(t1) - 0.45, -np.sin(t1) + 0.35]) + rng.normal(0, 0.05, (16, 2))
            b.append(f'<line x1="{cx}" y1="52" x2="{cx}" y2="196" stroke="{ORANGE}" stroke-dasharray="5 4" stroke-width="1.5"/>')
            b.append(text(cx + 6, 66, 'срез k-средних', 10, ORANGE, 'start'))
            for pts, col in [(m1, GREEN), (m2, ORANGE)]:
                for x, y in pts:
                    b.append(f'<circle cx="{cx + x*56:.1f}" cy="{cy - y*56:.1f}" r="3.6" fill="{col}"/>')
        else:
            a = np.linspace(0, 2 * np.pi, 18, endpoint=False)
            r1 = 0.45 + rng.normal(0, 0.04, 18)
            r2 = 1.15 + rng.normal(0, 0.05, 18)
            b.append(f'<line x1="{cx - 72}" y1="{cy}" x2="{cx + 72}" y2="{cy}" stroke="{ORANGE}" stroke-dasharray="5 4" stroke-width="1.5"/>')
            b.append(f'<circle cx="{cx}" cy="{cy}" r="44" fill="none" stroke="{GREEN}" stroke-width="1.4" stroke-dasharray="3 3"/>')
            for r_arr, col in [(r1, GREEN), (r2, ORANGE)]:
                for ri, ai in zip(r_arr, a):
                    b.append(f'<circle cx="{cx + ri*56*np.cos(ai):.1f}" cy="{cy - ri*56*np.sin(ai):.1f}" r="3.6" fill="{col}"/>')
        b.append(text(cx, 222, sub, 10.5, MUTED))
    return svg(740, 246, b)


def dendrogram_cut():
    """Embedding diagram of 6 points paired with hierarchical dendrogram and jump cut."""
    # Left: 6 points in 2 obvious clusters: {1, 2, 3} and {4, 5, 6}
    pts = {
        1: (75, 175), 2: (108, 152), 3: (96, 198),
        4: (212, 85), 5: (242, 106), 6: (224, 60),
    }
    b = [
        f'<rect x="16" y="12" width="278" height="248" rx="8" fill="#fff" stroke="{LINE}"/>',
        text(155, 31, 'Диаграмма вложения (6 точек)', 13, INK, weight='600'),
        f'<ellipse cx="93" cy="175" rx="42" ry="42" fill="{SKY}" fill-opacity=".7" stroke="{GREEN}" stroke-width="1.5"/>',
        f'<ellipse cx="226" cy="84" rx="42" ry="40" fill="{GOLD}" fill-opacity=".55" stroke="{ORANGE}" stroke-width="1.5"/>',
        f'<ellipse cx="99" cy="166" rx="28" ry="24" fill="none" stroke="{GREEN}" stroke-dasharray="4 3" stroke-width="1.3"/>',
        f'<ellipse cx="228" cy="95" rx="26" ry="23" fill="none" stroke="{ORANGE}" stroke-dasharray="4 3" stroke-width="1.3"/>',
    ]
    for k, (px, py) in pts.items():
        col = GREEN if k <= 3 else ORANGE
        b.append(f'<circle cx="{px}" cy="{py}" r="11" fill="#fff" stroke="{col}" stroke-width="2"/>')
        b.append(text(px, py + 4, str(k), 11.5, INK, weight='600'))

    # Right: Dendrogram for leaves 1, 2, 3, 4, 5, 6
    b.append(f'<rect x="310" y="12" width="394" height="248" rx="8" fill="#fff" stroke="{LINE}"/>')
    b.append(text(507, 31, 'Дендрограмма и выбор числа кластеров', 13, INK, weight='600'))
    oy = 220
    ox_axis = 350
    b.append(arrow(ox_axis, oy + 4, ox_axis, 42))
    b.append(text(ox_axis - 6, 52, 'R_t', 11.5, INK, 'end', '600'))

    lx = {1: 388, 2: 432, 3: 476, 4: 540, 5: 584, 6: 628}
    for k, x in lx.items():
        col = GREEN if k <= 3 else ORANGE
        b.append(text(x, oy + 18, str(k), 12, col, weight='600'))

    # Merge heights (y up)
    h12 = oy - 36
    h123 = oy - 68
    h45 = oy - 30
    h456 = oy - 62
    h_top = oy - 148

    # Cluster 1: (1, 2) -> with 3
    x12 = (lx[1] + lx[2]) / 2
    x123 = (x12 + lx[3]) / 2
    b.append(poly([(lx[1], oy), (lx[1], h12), (lx[2], h12), (lx[2], oy)], GREEN, 2))
    b.append(poly([(x12, h12), (x12, h123), (lx[3], h123), (lx[3], oy)], GREEN, 2))

    # Cluster 2: (4, 5) -> with 6
    x45 = (lx[4] + lx[5]) / 2
    x456 = (x45 + lx[6]) / 2
    b.append(poly([(lx[4], oy), (lx[4], h45), (lx[5], h45), (lx[5], oy)], ORANGE, 2))
    b.append(poly([(x45, h45), (x45, h456), (lx[6], h456), (lx[6], oy)], ORANGE, 2))

    # Final merge
    b.append(poly([(x123, h123), (x123, h_top), (x456, h_top), (x456, h456)], INK, 2))

    # Cut line across largest jump
    y_cut = (h123 + h_top) / 2
    b.append(f'<line x1="{ox_axis}" y1="{y_cut:.1f}" x2="686" y2="{y_cut:.1f}" stroke="{ORANGE}" stroke-dasharray="6 4" stroke-width="1.8"/>')
    b.append(text(684, y_cut - 6, 'срез (K = 2)', 11.5, ORANGE, 'end', '600'))
    # Vertical double arrow for max jump
    b.append(f'<path d="M666 {h123:.1f}L666 {h_top:.1f}" stroke="{ORANGE}" stroke-width="1.6" marker-start="url(#a)" marker-end="url(#a)"/>')
    b.append(text(660, (h123 + h_top) / 2 + 15, 'max ΔR', 11, ORANGE, 'end', '600'))
    return svg(720, 272, b)


def ssl_pseudolabels():
    """Semi-supervised learning: labeled-only cut vs cluster-following pseudolabels."""
    rng = np.random.default_rng(12)
    t = np.linspace(0.1, np.pi - 0.1, 16)
    m1 = np.column_stack([np.cos(t) - 0.45, np.sin(t) - 0.25]) + rng.normal(0, 0.04, (16, 2))
    m2 = np.column_stack([1.0 - np.cos(t) - 0.45, -np.sin(t) + 0.35]) + rng.normal(0, 0.04, (16, 2))
    # One labeled point per moon: m1[1] and m2[-2]
    l1_idx, l2_idx = 2, 13

    b = []
    for idx, (title, sub) in enumerate([
        ('1. Только размеченные X^k (2 точки)', 'прямая режет неразмеченные облака'),
        ('2. Частичное обучение (псевдометки)', 'граница идёт по долине низкой плотности'),
    ]):
        ox = 15 + idx * 355
        cx, cy = ox + 167, 134
        sc = 72.0
        X = lambda u: cx + u * sc
        Y = lambda v: cy - v * sc
        b.append(f'<rect x="{ox}" y="12" width="335" height="238" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(cx, 32, title, 13, INK, weight='600'))

        if idx == 0:
            # Linear cut perpendicular to segment between the two labeled points
            p1, p2 = m1[l1_idx], m2[l2_idx]
            mid = 0.5 * (p1 + p2)
            d = p2 - p1
            perp = np.array([-d[1], d[0]])
            perp = perp / np.linalg.norm(perp)
            b.append(f'<line x1="{X(mid[0] - 1.5*perp[0]):.1f}" y1="{Y(mid[1] - 1.5*perp[1]):.1f}" x2="{X(mid[0] + 1.5*perp[0]):.1f}" y2="{Y(mid[1] + 1.5*perp[1]):.1f}" stroke="{INK}" stroke-width="2" stroke-dasharray="5 4"/>')
            for arr in (m1, m2):
                for x, y in arr:
                    b.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="3.8" fill="#fff" stroke="{MUTED}" stroke-width="1.3"/>')
        else:
            # Curved boundary between the two moons
            curve_pts = [(-1.35, -0.15), (-0.85, 0.25), (-0.35, 0.20), (0.05, 0.05), (0.45, -0.12), (0.90, -0.10), (1.35, 0.30)]
            b.append(poly([(X(u), Y(v)) for u, v in curve_pts], INK, 2.3))
            # Propagation arrows from labeled points along each moon
            for arr, l_idx, col, fill in [(m1, l1_idx, GREEN, SKY), (m2, l2_idx, ORANGE, GOLD)]:
                for k, (x, y) in enumerate(arr):
                    b.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="6.5" fill="{fill}" fill-opacity=".8"/>')
                    b.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="3.8" fill="{col}"/>')
                # Little arrow to show propagation along cluster
                if l_idx + 4 < len(arr):
                    b.append(arrow(X(arr[l_idx][0]), Y(arr[l_idx][1]), X(arr[l_idx + 4][0]), Y(arr[l_idx + 4][1]), color=col))
                if l_idx - 4 >= 0:
                    b.append(arrow(X(arr[l_idx][0]), Y(arr[l_idx][1]), X(arr[l_idx - 4][0]), Y(arr[l_idx - 4][1]), color=col))

        # Draw the two labeled points with bold rings on top
        for pt, col, lab in [(m1[l1_idx], GREEN, '+'), (m2[l2_idx], ORANGE, '−')]:
            b.append(f'<circle cx="{X(pt[0]):.1f}" cy="{Y(pt[1]):.1f}" r="8" fill="{col}" stroke="{INK}" stroke-width="1.8"/>')
            b.append(text(X(pt[0]), Y(pt[1]) + 4, lab, 12, '#fff', weight='700'))
        b.append(text(cx, 236, sub, 11, ORANGE if idx == 0 else GREEN))
    return svg(720, 262, b)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = [
        ('cluster-shapes', cluster_shapes),
        ('dendrogram-cut', dendrogram_cut),
        ('ssl-pseudolabels', ssl_pseudolabels),
    ]
    for name, fn in items:
        (OUT / f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
