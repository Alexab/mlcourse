"""Draw the static SVG figures of lecture 11 into mlcourse/ui/fig. Run: python -m tools.figures11"""
from tools.figures01 import OUT, INK, MUTED, GREEN, SKY, ORANGE, GOLD, LINE, svg, box, arrow, text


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


def main():
    for name, fn in [('backprop-graph', backprop_graph)]:
        (OUT/f'{name}.svg').write_text(fn(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
