"""Draw the static SVG figures of lecture 05 into mlcourse/ui/fig. Run: python -m tools.figures05"""
from tools.figures01 import OUT, INK, MUTED, GREEN, SKY, ORANGE, GOLD, LINE, svg, box, arrow, text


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


def main():
    (OUT/'decision-list.svg').write_text(decision_list(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
