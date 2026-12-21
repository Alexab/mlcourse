"""Draw the static SVG figures of lecture 11 into mlcourse/ui/fig. Run: python -m tools.figures11"""
from xml.sax.saxutils import escape as _esc
from tools.figures01 import OUT, INK, MUTED, GREEN, SKY, ORANGE, GOLD, LINE, svg, box as _box, arrow, text as _text

box = lambda x, y, w, h, label, *a, **kw: _box(x, y, w, h, _esc(label), *a, **kw)
text = lambda x, y, s, *a, **kw: _text(x, y, _esc(s), *a, **kw)


def backprop_graph():
    """Forward pass left to right, errors right to left over the same links (slide 10)."""
    b = []
    xs = [(60, 80), (60, 170)]
    hs = [(260, 60), (260, 190)]
    out = (450, 125)
    for (x, y), s in zip(xs, ['f₁(x)', 'f₂(x)']):
        b.append(box(x - 40, y - 22, 80, 44, s, '#fff', GREEN))
    for (x, y), s in zip(hs, ['u¹ = σₕ(Σⱼwⱼ₁fⱼ)', 'u² = σₕ(Σⱼwⱼ₂fⱼ)']):
        for (u, v) in xs:
            b.append(f'<path d="M{u+40} {v}L{x-80} {y}" stroke="{LINE}" stroke-width="1.4"/>')
        b.append(box(x - 80, y - 24, 160, 48, s, SKY, GREEN, 13))
        b.append(f'<path d="M{x+80} {y}L{out[0]-70} {out[1]}" stroke="{LINE}" stroke-width="1.4"/>')
    b.append(box(out[0] - 70, out[1] - 24, 140, 48, 'a = σₘ(Σₕwₕuʰ)', SKY, GREEN, 13))
    b.append(box(600, out[1] - 24, 110, 48, '𝓛ᵢ = ½(a − y)²', GOLD, ORANGE, 13))
    b.append(arrow(out[0] + 70, out[1], 598, out[1]))
    # forward arrows (green) along the top
    b.append(arrow(120, 20, 640, 20, color=GREEN))
    b.append(text(380, 14, 'прямой ход: вычисляем и сохраняем uʰ, a', 13, GREEN))
    # backward arrows (orange) along the bottom
    b.append(arrow(640, 262, 120, 262, color=ORANGE))
    b.append(text(380, 282, 'обратный ход: ошибки идут по тем же связям «задом наперёд»', 13, ORANGE))
    b += [text(655, 172, 'εᵐ = a − y', 13, ORANGE, 'middle', '600'),
          text(300, 236, 'εʰ = Σₘ εᵐσₘ′wₕₘ', 13, ORANGE, 'middle', '600'),
          text(372, 70, '∂𝓛/∂wₕₘ = εᵐσₘ′uʰ', 12, INK, 'start'),
          text(18, 232, '∂𝓛/∂wⱼₕ = εʰσₕ′fⱼ', 12, INK, 'start')]
    return svg(730, 295, b)


def cnn_feature_map():
    """2D convolution with 3x3 kernel producing feature map followed by 2x2 max pooling."""
    b = []
    # Left: 5x5 input grid with 3x3 window highlighted at (r=1..3, c=1..3)
    ox, oy, cs = 22, 46, 30
    b.append(text(ox + 2.5 * cs, 32, 'Вход 5×5 (окно 3×3)', 12.5, INK, weight='600'))
    for r in range(5):
        for c in range(5):
            in_win = (1 <= r <= 3) and (1 <= c <= 3)
            fill = GOLD if in_win else '#fff'
            stroke = ORANGE if in_win else LINE
            b.append(f'<rect x="{ox + c * cs}" y="{oy + r * cs}" width="{cs}" height="{cs}" fill="{fill}" fill-opacity="{0.65 if in_win else 1}" stroke="{stroke}" stroke-width="{1.6 if in_win else 1}"/>')
            val = 1 if (r == c or (r == 2 and c == 1)) else 0
            b.append(text(ox + c * cs + cs / 2, oy + r * cs + 19, str(val), 11, INK))
    b.append(f'<rect x="{ox + cs}" y="{oy + cs}" width="{3 * cs}" height="{3 * cs}" fill="none" stroke="{ORANGE}" stroke-width="2.2"/>')

    # Arrow + 3x3 kernel box
    b.append(arrow(182, 121, 272, 121, color=GREEN))
    b.append(text(227, 108, 'ядро 3×3', 11.5, GREEN, weight='600'))
    b.append(box(190, 134, 74, 42, 'Σ x·w\nобщие веса', SKY, GREEN, 11))

    # Middle: 3x3 feature map
    fx, fy, fcs = 285, 68, 36
    b.append(text(fx + 1.5 * fcs, 32, 'Карта признаков 3×3', 12.5, INK, weight='600'))
    fvals = [[1, 2, 0], [0, 3, 1], [1, 1, 2]]
    for r in range(3):
        for c in range(3):
            hi = (r == 1 and c == 1)
            in_p = (r <= 1 and c <= 1)
            fill = GOLD if hi else (SKY if in_p else '#fff')
            stroke = ORANGE if hi else (GREEN if in_p else LINE)
            b.append(f'<rect x="{fx + c * fcs}" y="{fy + r * fcs}" width="{fcs}" height="{fcs}" fill="{fill}" stroke="{stroke}" stroke-width="{1.8 if hi else 1.2}"/>')
            b.append(text(fx + c * fcs + fcs / 2, fy + r * fcs + 22, str(fvals[r][c]), 12, INK, weight='600' if hi else 'normal'))
    b.append(f'<rect x="{fx}" y="{fy}" width="{2 * fcs}" height="{2 * fcs}" fill="none" stroke="{GREEN}" stroke-width="2" stroke-dasharray="4 3"/>')
    b.append(text(fx + 1.5 * fcs, 208, 'меньше параметров,\nинвариантность к сдвигу', 11, MUTED))

    # Arrow -> 2x2 pooling
    b.append(arrow(404, 121, 474, 121, color=ORANGE))
    b.append(text(439, 108, 'max 2×2', 11.5, ORANGE, weight='600'))

    # Right: 2x2 pooled map
    px, py, pcs = 486, 86, 40
    b.append(text(px + pcs, 32, 'Пулинг 2×2', 12.5, INK, weight='600'))
    pvals = [[3, 2], [1, 2]]
    for r in range(2):
        for c in range(2):
            hi = (r == 0 and c == 0)
            b.append(f'<rect x="{px + c * pcs}" y="{py + r * pcs}" width="{pcs}" height="{pcs}" fill="{SKY if hi else "#fff"}" stroke="{GREEN if hi else LINE}" stroke-width="1.5"/>')
            b.append(text(px + c * pcs + pcs / 2, py + r * pcs + 24, str(pvals[r][c]), 12.5, INK, weight='600' if hi else 'normal'))
    b.append(box(585, 68, 138, 104, 'Свёрточный блок:\n1. Свёртка (ядро W)\n2. ReLU\n3. Max-пулинг\n→ рецептивное поле\n    растёт со слоем', '#fff', LINE, 11))
    return svg(740, 240, b)


def rnn_unroll_gates():
    """RNN time unrolling (BPTT) and LSTM/GRU direct memory highway."""
    b = [
        text(100, 24, 'Свёрнутая ячейка', 12.5, INK, weight='600'),
        box(58, 66, 84, 46, 'RNN\nh_t', SKY, GREEN, 12.5),
        f'<path d="M126 66 C142 36, 58 36, 74 66" stroke="{INK}" stroke-width="1.6" fill="none" marker-end="url(#a)"/>',
        text(100, 42, 'W', 11.5, INK, weight='600'),
        arrow(100, 146, 100, 114), text(100, 160, 'x_t', 12, INK),
        text(172, 93, '=', 20, MUTED, weight='600'),
    ]
    # Unrolled steps t=1, 2, 3
    b.append(text(455, 24, 'Развёртка во времени (общие матрицы U, W, V)', 12.5, INK, weight='600'))
    xs = [235, 395, 555]
    for idx, x in enumerate(xs, 1):
        sub = '₁₂₃'[idx - 1]
        b.append(box(x, 66, 84, 46, f'h{sub}', SKY, GREEN, 13))
        b.append(arrow(x + 42, 144, x + 42, 114))
        b.append(text(x + 42, 158, f'x{sub}', 12, INK))
        b.append(text(x + 52, 133, 'U', 10.5, MUTED, 'start'))
        b.append(arrow(x + 42, 66, x + 42, 38))
        b.append(text(x + 52, 48, f'y{sub}', 12, INK, 'start'))
        if idx < 3:
            b.append(arrow(x + 84, 89, x + 158, 89, color=INK))
            b.append(text(x + 121, 82, 'W', 11, INK, weight='600'))
    # Backward BPTT arrow
    b.append(arrow(620, 178, 250, 178, dash=True, color=ORANGE))
    b.append(text(435, 195, 'BPTT: градиент множит ∂h_i/∂h_{i−1} — затухает или взрывается', 11.5, ORANGE))

    # Bottom LSTM / GRU gate bar
    b += [
        box(28, 212, 684, 58, 'LSTM и GRU решают затухание: прямая магистраль памяти  C_t = f_t ⊙ C_{t−1} + i_t ⊙ C̃_t\nфильтр забывания f_t ∈ (0, 1) пропускает производную ∂C_t/∂C_{t−1} ≈ f_t без сжатия нелинейностью', GOLD, ORANGE, 11.5),
    ]
    return svg(740, 282, b)


def rnn_to_attention():
    """Bridge from sequential RNN O(T) path to direct O(1) Attention links."""
    b = [
        f'<rect x="16" y="12" width="708" height="114" rx="8" fill="#fff" stroke="{LINE}"/>',
        text(32, 34, 'RNN: последовательная передача состояния (путь длины O(T))', 12.5, INK, 'start', '600'),
    ]
    xs = [95, 225, 355, 485]
    for i, x in enumerate(xs, 1):
        b.append(box(x - 28, 52, 56, 36, f'h{"₁₂₃₄"[i-1]}', '#fff', MUTED, 12.5))
        if i < 4:
            b.append(arrow(x + 28, 70, xs[i] - 28, 70, color=MUTED))
    # Fading signal arc from x1 to x4
    b.append(f'<path d="M95 52 Q290 22 485 52" stroke="{ORANGE}" stroke-width="1.8" stroke-dasharray="5 4" fill="none" marker-end="url(#a)"/>')
    b.append(box(548, 48, 160, 48, 'память об x₁ затухает,\nшаги идут строго подряд', GOLD, ORANGE, 11))

    # Bottom row: Attention
    b += [
        f'<rect x="16" y="140" width="708" height="122" rx="8" fill="#fff" stroke="{LINE}"/>',
        text(32, 162, 'Механизм внимания (Attention): прямой доступ ко всем позициям (путь O(1))', 12.5, GREEN, 'start', '600'),
    ]
    weights = [(0.62, 3.0, GREEN), (0.14, 1.4, MUTED), (0.16, 1.4, MUTED), (0.08, 1.2, MUTED)]
    for i, x in enumerate(xs, 1):
        hi = (i == 1 or i == 4)
        b.append(box(x - 28, 210, 56, 36, f'x{"₁₂₃₄"[i-1]}', SKY if hi else '#fff', GREEN if hi else LINE, 12.5))
    # Attention connections from x_1..x_4 directly to query q_4 at (485, 178)
    for i, (x, (w_val, sw, col)) in enumerate(zip(xs, weights), 1):
        if i < 4:
            b.append(f'<path d="M{x} 210 Q{(x + 485)/2:.1f} 174 475 208" stroke="{col}" stroke-width="{sw}" fill="none" marker-end="url(#a)"/>')
    b.append(text(255, 184, 'вес α₄₁ велик', 11, GREEN, weight='600'))
    b.append(box(548, 174, 160, 74, 'α_ij = softmax(q_iᵀk_j / √d_k)\nпрямая связь любых токенов\nи параллельный расчёт', SKY, GREEN, 11))
    return svg(740, 274, b)


def gnn_message_passing():
    """Graph Neural Network message passing: neighborhood aggregation and node update."""
    # Graph nodes on left
    nodes = {
        'v': (175, 130, GOLD, ORANGE, 'v'),
        'u1': (85, 62, SKY, GREEN, 'u₁'),
        'u2': (72, 176, SKY, GREEN, 'u₂'),
        'u3': (268, 72, SKY, GREEN, 'u₃'),
        'z1': (285, 192, '#fff', LINE, 'z₁'),
        'z2': (168, 224, '#fff', LINE, 'z₂'),
    }
    edges = [('u1', 'v'), ('u2', 'v'), ('u3', 'v'), ('u1', 'u2'), ('u3', 'z1'), ('u2', 'z2'), ('z1', 'z2')]
    b = [
        f'<rect x="16" y="12" width="335" height="236" rx="8" fill="#fff" stroke="{LINE}"/>',
        text(183, 32, 'Локальная окрестность вершины v', 13, INK, weight='600'),
        f'<circle cx="175" cy="130" r="108" fill="none" stroke="{GREEN}" stroke-dasharray="4 4" stroke-width="1.2"/>',
        text(336, 240, '1-хоп окрестность N(v)', 10.5, GREEN, 'end'),
    ]
    for a, c in edges:
        x1, y1 = nodes[a][0], nodes[a][1]
        x2, y2 = nodes[c][0], nodes[c][1]
        if c == 'v':
            # Shorten arrow to land on circle border r=18
            dx, dy = x2 - x1, y2 - y1
            dist = (dx * dx + dy * dy) ** 0.5
            ex, ey = x2 - 20 * dx / dist, y2 - 20 * dy / dist
            sx, sy = x1 + 18 * dx / dist, y1 + 18 * dy / dist
            b.append(arrow(sx, sy, ex, ey, color=GREEN))
        else:
            b.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{LINE}" stroke-width="1.4"/>')
    for k, (nx, ny, fill, stroke, lab) in nodes.items():
        r = 18 if k == 'v' else 16
        b.append(f'<circle cx="{nx}" cy="{ny}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        b.append(text(nx, ny + 4, lab, 12, INK, weight='600' if k == 'v' else 'normal'))

    # Right: message passing steps
    b += [
        box(370, 20, 332, 62, '1. Агрегация сообщений от соседей:\nm_v⁽ˡ⁾ = AGG({ h_u⁽ˡ⁾ : u ∈ N(v) })\nсимметрична к перестановке вершин', SKY, GREEN, 11.5),
        arrow(536, 82, 536, 102),
        box(370, 104, 332, 66, '2. Обновление состояния вершины:\nh_v⁽ˡ⁺¹⁾ = σ( W · (h_v⁽ˡ⁾ + m_v⁽ˡ⁾) )\nодна матрица W на весь граф', GOLD, ORANGE, 11.5),
        arrow(536, 170, 536, 190),
        box(370, 192, 332, 54, 'k слоёв → рецептивное поле радиуса k\nслишком много слоёв → сглаживание (oversmoothing)', '#fff', LINE, 11),
    ]
    return svg(720, 260, b)


def main():
    for name, fn in [
        ('backprop-graph', backprop_graph),
        ('cnn-feature-map', cnn_feature_map),
        ('rnn-unroll-gates', rnn_unroll_gates),
        ('rnn-to-attention', rnn_to_attention),
        ('gnn-message-passing', gnn_message_passing),
    ]:
        (OUT / f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()

