"""Optional open-ended and structured checks evaluated separately from course credit."""
from random import Random
from .problems import matches

KEYS='01.05 01.07 02.02 02.04 03.08 04.01 04.04 05.05 06.02 07.02 08.03 11.01 11.06'.split()


def task(key,seed):
    if key not in KEYS:return None,None,None
    rng=Random(f'bonus/{key}/{seed}')
    a,b,c,d=rng.sample(range(3,14),4)
    def vector(prompt,values,why,cols=None):
        return dict(prompt=prompt,count=len(values),cols=cols or len(values)),values,why
    def select(prompt,options,why):
        correct=options[0]
        rng.shuffle(options)
        return dict(prompt=prompt,options=options),[options.index(correct)],why
    def interactive(prompt,rule,why):
        return dict(prompt=prompt,live=True),rule,why
    if key=='01.05':
        items=['Отложить тест','Выбрать степень на валидации','Обучить выбранную модель на всех доступных нетестовых данных','Оценить на тесте']
        idx=rng.sample(range(4),4)
        return vector('Восстановите порядок шагов. Введите номера по одному слева направо.\n'+'\n'.join(f'{i+1}. {items[j]}' for i,j in enumerate(idx)),[idx.index(i)+1 for i in range(4)],'Тест остаётся закрытым вплоть до выбора и повторного обучения.')
    if key=='01.07':
        return vector(f'На {a+b} исправных приборах было {a} ложных тревог. У {c+d} неисправных зарегистрировано {c} пропусков. Заполните матрицу. Строки идут от исправных к неисправным, столбцы от молчания к тревоге.',[b,a,c,d],'В первой строке TN и FP, во второй FN и TP.',2)
    if key=='02.02':
        return interactive('Настройте 3 соседей и экспоненциальные веса по рангу. Получите победу A, когда среди всех трёх точек большинство B. Используйте график и проверяйте текущее состояние.',
               lambda z:len(z['points'])==3 and sum(p[2] for p in z['points'])==2 and z['state']['params']['mode']==2 and z['metrics']['Фактическое k']==3 and z['metrics']['Решение']=='A','Ближайший сосед должен быть класса A: его вес 1 больше суммы 0,6 + 0,36 двух голосов B.')
    if key=='02.04':
        return interactive('Найдите контрпример существованию ответа при положительной ширине фиксированного окна. Выберите треугольное ядро.',
               lambda z:z['state']['params']['kind']==1 and not z['state']['params']['adapt'] and z['metrics']['Решение']=='пустое окно','Узкое окно вдали от объектов даёт нулевой знаменатель.')
    if key=='03.08':
        return vector(f'Один положительный объект x=({a}, −{b}). Веса и смещение равны нулю. Верните три компоненты градиента log-loss по w₁, w₂ и b до обновления.',[-a/2,b/2,-.5],'Вероятность 0,5. Умножьте p−1 на расширенный вход (x₁, x₂, 1).')
    if key=='04.01':
        return interactive('Уберите выброс на положительную полуось и самостоятельно постройте прямую, строго разделяющую все точки без ошибок. Проверьте свой вариант без режима оптимума.',
               lambda z:z['state']['params']['line']==1 and min(r[1] for r in z['rows'])>0,'Сравните минимальный подписанный отступ с нулём. При необходимости нажмите «Сначала».')
    if key=='04.04':
        return select('Какая формула даёт ядро для φ(x)=(x₁², √2 x₁x₂, x₂²)?',['(xᵀz)²','xᵀz + 1','(xᵀz + 1)²','exp(−‖x−z‖²)'],'Раскройте квадрат суммы двух попарных произведений. У перекрёстного члена коэффициент два.')
    if key=='05.05':
        return interactive('Включите XOR и постройте дерево с нулевой ошибкой и нулевым выигрышем в корне.',
               lambda z:z['state']['params']['xor'] and z['metrics']['Ошибок']==0 and abs(z['metrics']['Прирост корня'])<1e-8,'Внутри обеих ветвей корня разделите вторую координату между двумя уровнями.')
    if key=='06.02':
        return interactive('Добейтесь решения B по риску при решении A по максимальной вероятности. Подберите позицию запроса и цену пропуска.',
               lambda z:z['metrics']['MAP']=='A' and z['metrics']['Минимум риска']=='B','Ищите вероятность ниже половины, но выше стоимостного порога.')
    if key=='07.02':
        return vector(f'Назначения уже сделаны. Первая группа содержит (0,0) и ({a},{b}), вторая ({c},0) и (0,{d}). Введите центры как две строки по две координаты.',[a/2,b/2,c/2,d/2],'Для каждой группы берите среднее отдельно по каждой оси.',2)
    if key=='08.03':
        return select('В коде для L=(y−F)²/2 написано tree.fit(X, F-y), затем F += eta * tree.predict(X). Какая одна правка исправляет направление?',[
          'Заменить F-y на y-F','Увеличить eta','Заменить F-y на abs(F-y)','Увеличить глубину дерева'],'При добавлении положительного шага дереву нужен антиградиент. Его знак меняется при переходе через ноль.')
    if key=='11.01':
        return interactive('Сконструируйте XOR с точностью 4 из 4, задавая коэффициенты входов и произведения.',
               lambda z:z['state']['params']['goal']==2 and z['metrics']['Ошибок']==0,'Сначала постройте ИЛИ. Произведение меняет ответ только для (1,1).')
    return vector(f'Вход {a+6} × {b+6}, ядро 3 × 3, без дополнения. Заполните две строки размеров карт (высота, ширина) при шаге 1 и шаге 2.',[a+4,b+4,(a+3)//2+1,(b+3)//2+1],'Вычтите размер ядра из размера входа, разделите на шаг с округлением вниз и добавьте одно начальное положение.',2)


def check(key,seed,values,scene):
    q,target,reason=task(key,seed)
    if not q:raise ValueError('Нет дополнительной проверки')
    if q.get('live'):
        ok=target(scene)
    else:
        ok=len(values)==len(target) and all(matches(x,t) for x,t in zip(values,target))
    return dict(correct=bool(ok),why=reason)
