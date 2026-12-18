"""Draw the static SVG figures of lecture 01 into mlcourse/ui/fig. Run: python -m tools.figures01"""
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parents[1]/'mlcourse'/'ui'/'fig'
INK, MUTED, GREEN, SKY, ORANGE, GOLD, LINE = '#172e32', '#51686d', '#106459', '#e5f1ed', '#b44723', '#ffdfaa', '#d5e0dc'
FONT = 'font-family="Inter,Segoe UI,Arial,sans-serif"'


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" {FONT}>'
            '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0 0L10 5L0 10z" fill="{MUTED}"/></marker></defs>{"".join(body)}</svg>\n')


def box(x, y, w, h, label, fill=SKY, stroke=GREEN, size=14, color=INK, r=8):
    lines = label.split('\n')
    top = y+h/2-(len(lines)-1)*size*.62+size*.35
    t = ''.join(f'<text x="{x+w/2}" y="{top+i*size*1.25:.1f}" font-size="{size}" text-anchor="middle" fill="{color}">{s}</text>' for i, s in enumerate(lines))
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'+t


def arrow(x1, y1, x2, y2, dash=False, color=MUTED):
    d = ' stroke-dasharray="5 4"' if dash else ''
    return f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" stroke-width="1.6" fill="none" marker-end="url(#a)"{d}/>'


def path(d, dash=False, color=MUTED):
    s = ' stroke-dasharray="5 4"' if dash else ''
    return f'<path d="{d}" stroke="{color}" stroke-width="1.6" fill="none" marker-end="url(#a)"{s}/>'


def text(x, y, s, size=13, color=MUTED, anchor='middle', weight='normal'):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def ml_loop():
    b = [box(10, 40, 120, 50, 'Данные\nX, y'), box(170, 40, 120, 50, 'Обучение\nμ', GOLD, ORANGE),
         box(330, 40, 120, 50, 'Модель\na(x, w)'), box(490, 40, 120, 50, 'Прогноз\na(x′)'),
         box(650, 40, 120, 50, 'Качество\nQ', GOLD, ORANGE)]
    b += [arrow(130, 65, 168, 65), arrow(290, 65, 328, 65), arrow(450, 65, 488, 65), arrow(610, 65, 648, 65),
          path('M710 90L710 120L70 120L70 92', True), text(390, 140, 'плохое качество — меняем данные, признаки или модель'),
          box(490, 0, 120, 28, 'новый объект x′', '#fff', LINE, 12, MUTED), arrow(550, 28, 550, 38)]
    return svg(780, 150, b)


def ai_umbrella():
    b = [f'<path d="M40 120Q330 -20 620 120Z" fill="{SKY}" stroke="{GREEN}" stroke-width="1.5"/>',
         text(330, 100, 'Искусственный интеллект', 18, INK, weight='600')]
    items = ['Поиск', 'Экспертные\nсистемы', 'Планирование', 'Восприятие', 'Машинное\nобучение']
    for i, s in enumerate(items):
        x = 45+i*120
        hi = s.startswith('Маш')
        b.append(f'<path d="M{x+50} 120L{x+50} 150" stroke="{GREEN}" stroke-width="1.5"/>')
        b.append(box(x, 150, 100, 56, s, GOLD if hi else '#fff', ORANGE if hi else GREEN, 13))
    b.append(path('M595 210Q520 250 455 210', True, ORANGE))
    b.append(text(525, 255, 'основа современного восприятия', 12, ORANGE))
    return svg(660, 265, b)


def ml_evolution():
    cols = [('Системы\nна правилах', ['Вход', 'Программа\nвручную', 'Выход'], [1]),
            ('Классическое\nобучение', ['Вход', 'Признаки\nвручную', 'Отображение\nпризнаков', 'Выход'], [2]),
            ('Обучение\nпредставлений', ['Вход', 'Признаки', 'Отображение\nпризнаков', 'Выход'], [1, 2]),
            ('Глубокое\nобучение', ['Вход', 'Простые\nпризнаки', 'Сложные\nпризнаки', 'Отображение\nпризнаков', 'Выход'], [1, 2, 3])]
    b = []
    for i, (title, steps, learned) in enumerate(cols):
        x = 15+i*175
        b.append(box(x, 0, 150, 44, title, '#fff', LINE, 13, INK))
        y = 380
        for j, s in enumerate(steps):
            h = 46
            yy = y-j*64-h
            lab = j in learned
            b.append(box(x+15, yy, 120, h, s, GOLD if lab else (SKY if 0 < j < len(steps)-1 else '#fff'), ORANGE if lab else GREEN, 12))
            if j:
                b.append(arrow(x+75, yy+h+18, x+75, yy+h+2))
    b.append(box(15, 395, 18, 14, '', GOLD, ORANGE, r=3))
    b.append(text(40, 407, 'обучается по данным', 12, MUTED, 'start'))
    return svg(720, 415, b)


def memorize():
    rng = np.random.default_rng(11)
    x = np.linspace(0, 1, 10)
    y = np.sin(2*np.pi*x)+rng.normal(0, .25, 10)
    b = []
    for k, (title, xs, ys) in enumerate([('Запоминание: ломаная', x, y),
                                       ('Обобщение: гладкая кривая', np.linspace(0, 1, 100), np.polynomial.Polynomial.fit(x, y, 3)(np.linspace(0, 1, 100)))]):
        ox = 20+k*330
        X = lambda u: ox+20+u*270
        Y = lambda v: 110-v*70
        b.append(f'<rect x="{ox}" y="20" width="310" height="190" rx="8" fill="#fff" stroke="{LINE}"/>')
        b.append(text(ox+155, 15, title, 13, INK))
        t = np.linspace(0, 1, 100)
        b.append('<polyline fill="none" stroke="%s" stroke-dasharray="4 4" stroke-width="1.3" points="%s"/>' % (MUTED, ' '.join(f'{X(u):.1f},{Y(np.sin(2*np.pi*u)):.1f}' for u in t)))
        b.append('<polyline fill="none" stroke="%s" stroke-width="2.2" points="%s"/>' % (ORANGE, ' '.join(f'{X(u):.1f},{Y(v):.1f}' for u, v in zip(xs, ys))))
        b += [f'<circle cx="{X(u):.1f}" cy="{Y(v):.1f}" r="4.5" fill="{GREEN}"/>' for u, v in zip(x, y)]
    b.append(text(345, 228, 'пунктир — закономерность sin 2πx, точки — 10 измерений с шумом', 12))
    return svg(680, 235, b)


def fit_predict():
    b = [box(10, 20, 130, 54, 'Выборка\nX (n×d), y'), arrow(140, 47, 188, 47),
         box(190, 20, 150, 54, 'fit: метод μ', GOLD, ORANGE), arrow(340, 47, 388, 47),
         box(390, 20, 150, 54, 'Параметры w'),
         box(10, 120, 130, 54, 'Новые объекты x′'), arrow(140, 147, 188, 147),
         box(190, 120, 150, 54, 'predict: a(x′, w)', GOLD, ORANGE), arrow(340, 147, 388, 147),
         box(390, 120, 150, 54, 'Ответы a(x′)'), path('M465 74L465 96L265 96L265 118'),
         text(100, 104, 'обучение', 12, ORANGE, 'start'), text(100, 196, 'применение', 12, ORANGE, 'start')]
    return svg(560, 205, b)


def u_curve():
    X = lambda m: 60+m*55
    Y = lambda e: 200-e*170
    m = np.linspace(0, 9, 100)
    train = .85*np.exp(-.45*m)+.02
    test = .85*np.exp(-.45*m)+.012*m**1.9/3+.08
    b = [f'<path d="M60 20L60 200L560 200" stroke="{INK}" fill="none" stroke-width="1.3"/>',
         text(310, 228, 'Сложность модели (степень M)', 13, INK), text(30, 110, 'Ошибка', 13, INK),
         f'<rect x="{X(0)}" y="20" width="{X(2)-X(0)}" height="180" fill="{SKY}" opacity=".6"/>',
         f'<rect x="{X(6)}" y="20" width="{X(9)-X(6)}" height="180" fill="{GOLD}" opacity=".45"/>',
         text((X(0)+X(2))/2, 38, 'недообучение', 12, GREEN), text((X(6)+X(9))/2, 38, 'переобучение', 12, ORANGE)]
    for e, c, lab in [(train, GREEN, 'обучение'), (test, ORANGE, 'новые данные')]:
        b.append('<polyline fill="none" stroke="%s" stroke-width="2.4" points="%s"/>' % (c, ' '.join(f'{X(a):.1f},{Y(v):.1f}' for a, v in zip(m, e))))
        b.append(text(X(9)+6, Y(e[-1])+4, lab, 12, c, 'start'))
    k = m[np.argmin(test)]
    b.append(f'<path d="M{X(k):.1f} 20L{X(k):.1f} 200" stroke="{MUTED}" stroke-dasharray="4 4"/>')
    b.append(text(X(k), 215, 'M*', 12, INK))
    return svg(660, 240, b)


def hypothesis_errors():
    rng = np.random.default_rng(5)
    b = [f'<rect x="10" y="10" width="420" height="260" rx="8" fill="#fff" stroke="{LINE}"/>',
         f'<ellipse cx="190" cy="140" rx="120" ry="85" fill="{SKY}" stroke="{GREEN}" stroke-width="2"/>',
         f'<ellipse cx="250" cy="140" rx="115" ry="80" fill="none" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="6 4"/>',
         text(110, 40, 'истинная область основного класса', 12, GREEN), text(330, 255, 'гипотеза модели', 12, ORANGE)]
    pts = rng.uniform([20, 20], [420, 260], (160, 2))
    for x, y in pts:
        inside = ((x-190)/120)**2+((y-140)/85)**2 < 1
        hyp = ((x-250)/115)**2+((y-140)/80)**2 < 1
        if inside and not hyp:
            b.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="5" fill="{GREEN}" stroke="{INK}" stroke-width="1.5"/>')
        elif inside:
            b.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="4" fill="{GREEN}"/>')
        elif hyp:
            b.append(f'<path d="M{x-4:.0f} {y-4:.0f}l8 8m0 -8l-8 8" stroke="{ORANGE}" stroke-width="2.2"/>')
        else:
            b.append(f'<path d="M{x-3:.0f} {y-3:.0f}l6 6m0 -6l-6 6" stroke="{MUTED}" stroke-width="1.2"/>')
    b += [f'<circle cx="460" cy="70" r="5" fill="{GREEN}" stroke="{INK}" stroke-width="1.5"/>', text(475, 75, 'пропуск — ошибка I рода (FN)', 12, INK, 'start'),
          f'<path d="M456 106l8 8m0 -8l-8 8" stroke="{ORANGE}" stroke-width="2.2"/>', text(475, 115, 'ложная тревога — II рода (FP)', 12, INK, 'start'),
          f'<circle cx="460" cy="150" r="4" fill="{GREEN}"/>', text(475, 155, 'основной класс, верно', 12, INK, 'start'),
          f'<path d="M457 187l6 6m0 -6l-6 6" stroke="{MUTED}" stroke-width="1.2"/>', text(475, 195, 'вторичный класс, верно', 12, INK, 'start')]
    return svg(690, 280, b)


def precision_recall():
    b = [f'<rect x="10" y="10" width="200" height="250" fill="{SKY}" stroke="{GREEN}"/>',
         f'<rect x="210" y="10" width="200" height="250" fill="#fff" stroke="{LINE}"/>',
         text(110, 30, 'основной класс', 12, GREEN), text(310, 30, 'вторичный класс', 12, MUTED),
         f'<circle cx="210" cy="140" r="90" fill="{GOLD}" fill-opacity=".55" stroke="{ORANGE}" stroke-width="2"/>',
         text(210, 245, 'обнаружено (тревоги)', 12, ORANGE),
         text(165, 145, 'TP', 18, INK, weight='600'), text(255, 145, 'FP', 18, INK, weight='600'),
         text(45, 220, 'FN', 18, INK, weight='600'), text(375, 220, 'TN', 18, INK, weight='600'),
         text(440, 90, 'Точность = TP / (TP + FP)', 14, INK, 'start'), text(440, 112, 'доля верных среди тревог', 12, MUTED, 'start'),
         text(440, 170, 'Полнота = TP / (TP + FN)', 14, INK, 'start'), text(440, 192, 'доля найденных основного класса', 12, MUTED, 'start')]
    return svg(680, 270, b)


def pipeline():
    ideal = ['Прецеденты', 'Признаки', 'Модель,\nфункционал,\nметод', 'Обучение', 'Проверка']
    real = ['Понимание\nзадачи', 'Предобработка,\nпризнаки', 'Решение\nзадачи ML', 'Внедрение', 'Эксплуатация']
    b = [text(10, 18, 'Идеальный сценарий', 13, INK, 'start', '600'), text(10, 158, 'Реальный сценарий', 13, INK, 'start', '600')]
    for row, (items, y) in enumerate([(ideal, 30), (real, 170)]):
        for i, s in enumerate(items):
            x = 10+i*140
            b.append(box(x, y, 115, 66, s, GOLD if (row == 0 and i == 3) or (row == 1 and i == 2) else SKY, ORANGE if (row == 0 and i == 3) or (row == 1 and i == 2) else GREEN, 12))
            if i:
                b.append(arrow(x-25, y+33, x-2, y+33))
        b.append(path(f'M{10+4*140+57} {y+66}L{10+4*140+57} {y+86}L{10+57+140} {y+86}L{10+57+140} {y+68}', True))
    b.append(text(395, 132, 'обратная связь: менять признаки или модель', 11))
    b.append(text(395, 272, 'данные меняются — проверять и переобучать', 11))
    return svg(700, 280, b)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in [ml_loop, ai_umbrella, ml_evolution, memorize, fit_predict, u_curve, hypothesis_errors, precision_recall, pipeline]:
        (OUT/f'{f.__name__}.svg').write_text(f(), encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
