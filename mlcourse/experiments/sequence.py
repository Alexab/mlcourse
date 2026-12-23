"""Small independent calculations for the first reading of a method."""
import numpy as np
from scipy.special import expit
from . import register,scene,curve


@register('01.06',11,mode=('Показать',0,['Блоки по шагам','Разброс оценок']),blocks=('Блоки',1,['2','3','4','6','12 · LOO']),degree=('Степень',3,1,5,1))
def folds(rng,t,e,mode,blocks,degree):
    if mode==1:
        return _spread(degree)
    x=np.linspace(-1,1,12)
    # Measurement noise makes the polynomial of each round visibly different.
    y=x**2+.12*np.random.default_rng(6).standard_normal(12)
    n=(2,3,4,6,12)[blocks]
    parts=np.array_split(np.arange(len(x)),n)
    rows,fits=[],[]
    for i,held in enumerate(parts):
        train=np.setdiff1d(np.arange(len(x)),held)
        f=np.polynomial.Polynomial.fit(x[train],y[train],degree)
        loss=np.mean((y[held]-f(x[held]))**2)
        rows.append([i+1,len(train),len(held),loss])
        fits.append(f)
        if i>=t:break
    rows=np.array(rows)
    score=np.average(rows[:,3],weights=rows[:,2])
    grid=np.linspace(-1,1,201)
    earlier=[dict(curve('Полиномы прошлых раундов' if j==0 else '',grid,g(grid)),color=2,faint=True) for j,g in enumerate(fits[:-1])]
    owner=np.concatenate([[k]*len(b) for k,b in enumerate(parts)])
    return scene('Скользящий контроль по блокам', 'Верхняя лента сохраняет порядок строк; нажмите номер строки, чтобы открыть раунд, где она проверочная. В каждом раунде коэффициенты пересчитываются только по зелёным точкам. Квадраты — отложенный блок, пунктир — их ошибки. Бледные кривые — полиномы прошлых раундов.',
        rf'Q_{{1:{i+1}}}={score:.4f}',{'Проверено':int(rows[:,2].sum()),'Средняя MSE':score,'Обучений':i+1},
        ['Блок','Обучение','Проверка','MSE'],rows,stepLimit=n-1,activeRow=i,
        classNames=['Обучение','Проверка'],ribbon=['Проверка' if j in held else 'Обучение' for j in range(len(x))],ribbonSteps=owner,
        points=np.c_[x,y,np.isin(range(len(x)),held).astype(int)],axes=['Аргумент','Измерение'],
        links=[[[x[j],y[j]],[x[j],f(x[j])]] for j in held],
        lines=[*earlier,dict(curve('Полином текущего раунда',grid,f(grid)),color=3)],caption=['Проверяем блок',f'{i+1} из {n}. Ошибка на его строках {loss:.4f}. Средняя по увиденным строкам {score:.4f}.'])



def _spread(degree):
    """Twenty random hold-out splits against twenty shuffled 4-fold runs on one sample of 40 points."""
    r=np.random.default_rng(36)
    x=np.sort(r.uniform(-1,1,40))
    y=x**2+.15*np.sin(17*x)+r.normal(0,.08,40)
    def loss(train,test):
        f=np.polynomial.Polynomial.fit(x[train],y[train],degree)
        return np.mean((y[test]-f(x[test]))**2)
    hold,cv=[],[]
    for _ in range(20):
        order=r.permutation(40)
        hold.append(loss(order[10:],order[:10]))
        parts=np.array_split(r.permutation(40),4)
        cv.append(np.mean([loss(np.setdiff1d(np.arange(40),b),b) for b in parts]))
    hold,cv=np.array(hold),np.array(cv)
    k=np.arange(1,21)
    return scene('Разброс оценок на разных разбиениях','Одна и та же выборка из 40 точек и одна и та же модель. Синие точки — 20 оценок по случайным отложенным выборкам из 10 точек, оранжевые — 20 оценок 4-кратной кросс-валидации с разным перемешиванием. Каждая точка — один возможный отчёт об ошибке модели.',
        r'\mathrm{HO}=Q\big(\mu(X_{\rm train}),X_{\rm test}\big),\qquad \mathrm{CV}=\frac1k\sum_{j=1}^kQ\big(\mu(X\setminus B_j),B_j\big)',
        {'Hold-out: от':hold.min(),'Hold-out: до':hold.max(),'CV: от':cv.min(),'CV: до':cv.max(),'Отношение разбросов':hold.std()/cv.std()},
        ['Повтор','Hold-out','4-fold CV'],np.c_[k,hold,cv],classNames=['Hold-out','4-fold CV'],
        points=np.r_[np.c_[k,hold,np.zeros(20)],np.c_[k+.3,cv,np.ones(20)]],axes=['Номер повтора','Оценка MSE'],
        lines=[curve('Среднее hold-out',[1,20.3],[hold.mean()]*2),curve('Среднее CV',[1,20.3],[cv.mean()]*2)],
        caption=['Сравниваем разброс',f'Оценки hold-out от {hold.min():.4f} до {hold.max():.4f}, кросс-валидации от {cv.min():.4f} до {cv.max():.4f}.'],stepLimit=0)


@register('03.12',32,kind=('Распределение',0,['Нормальное','Лапласа']),scale=('Масштаб',1,.2,3,.1),obs=('Измерение',2,-3,3,.25))
def prior_loss(rng,t,e,kind,scale,obs):
    x=np.linspace(-4,4,101)
    w=(t-16)/4
    loss=lambda v:.5*(v-obs)**2
    reg=lambda v:abs(v)/scale if kind else .5*(v/scale)**2
    opt=np.sign(obs)*max(0,abs(obs)-1/scale) if kind else obs*scale**2/(1+scale**2)
    return scene('Данные и априорное предпочтение','Одно наблюдение с единичной дисперсией. У нормального распределения масштаб равен σ, у Лапласа — b. Константы, общие для всех весов, опущены.',
        r'Q(w)=\tfrac12(w-y)^2+'+(r'|w|/b' if kind else r'w^2/(2\sigma^2)'),
        {'Без штрафа':obs,'Минимум по w':opt,'Сумма':loss(w)+reg(w)},['Вес','Потеря','Штраф','Сумма'],
        [[v,loss(v),reg(v),loss(v)+reg(v)] for v in np.arange(-4,4.1,.25)],activeRow=t,focus=[w,loss(w)+reg(w)],
        axes=['Вес w','Цена'],lines=[curve('Данные',x,loss(x)),curve('Штраф',x,reg(x)),curve('Сумма',x,loss(x)+reg(x))],
        caption=['Проверяем вес',f'w = {w:g}. Сумма {loss(w):.3f} + {reg(w):.3f}. Минимум суммы при w = {opt:.3f}.'])


@register('05.03',4,sweep='count',count=('Число B слева',0,0,4,1))
def information(rng,t,e,count):
    def entropy(p):
        return 0.-sum(x*np.log2(x) for x in [p,1-p] if x)
    p=count/4
    h=entropy(p)
    x=np.linspace(0,1,101)
    return scene('Выигрыш информации при разбиении', 'Четыре строки слева и четыре справа. Всего по четыре объекта A и B. Каждая ветвь весит половину. Маркер показывает левую ветвь, правая имеет ту же энтропию.',
        rf'I=1-\tfrac12({h:.3f}+{h:.3f})={1-h:.3f}',{'Исходно, бит':1,'Осталось':h,'Выигрыш':1-h},
        ['Ветвь','A','B','H'],[['Левая',4-count,count,h],['Правая',count,4-count,h]],
        ribbon=['A']*(4-count)+['B']*4+['A']*count,divide=4,
        lines=[curve('Энтропия',x,[entropy(v) for v in x])],axes=['Доля B','Биты'],focus=[p,h],
        bars=[('До',1),('После',h),('Выигрыш',1-h)],caption=['Меняем состав ветвей',f'Доля B слева {p:g}, справа {1-p:g}. Выигрыш {1-h:.3f} бита.'])


@register('06.06',19,rho=('Корреляция',.75,-1,1,.05))
def covariance(rng,t,e,rho):
    u,v=rng.normal(size=(2,22))
    data=np.c_[u-1,rho*u+np.sqrt(max(0,1-rho*rho))*v]
    rows=[]
    for n in range(3,t+4):
        x=data[:n]
        m=x.mean(axis=0)
        s=(x-m).T@(x-m)/n
        rows.append([n,*m,s[0,0],s[0,1],s[1,1]])
    vals,vec=np.linalg.eigh(s)
    a=np.linspace(0,2*np.pi,100)
    ell=m[:,None]+(vec*np.sqrt(vals.clip(0)))@np.array([np.cos(a),np.sin(a)])
    return scene('Накопление наблюдений','Крест — среднее. Полуоси эллипса равны корням из собственных значений оценки. Выделена добавленная точка.',
        rf'\hat\Sigma_{{12}}=\tfrac1{{{n}}}\sum_i(x_{{i1}}-\bar x_1)(x_{{i2}}-\bar x_2)',
        {'Объектов':n,'Ковариация':s[0,1]},['n','Центр x','Центр y','σ₁₁','σ₁₂','σ₂₂'],rows,activeRow=t,
        points=np.c_[x,np.zeros(n)],focus=m,active=n-1,matrix=s,lines=[curve('Разброс',*ell)],axes=['Первый датчик','Второй датчик'],
        caption=['Добавляем наблюдения',f'Учтено {n}. Центр ({m[0]:.2f}, {m[1]:.2f}). Ковариация {s[0,1]:.3f}.'])


NEGATIVE=dict(neg=('Отрицательных пар',2,1,8,1),rate=('Темп',.3,.05,.8,.05))


def negative_pairs(rng,t,e,neg,eta):
    # The centre is the fixed scalar 1. Context embeddings are trainable scalars.
    a=b=0.
    rows=[]
    for j in range(t+1):
        loss=np.logaddexp(0,-a)+neg*np.logaddexp(0,b)
        rows.append([j,a,b,loss,loss/(1+neg)])
        if j<t:
            a+=eta*expit(-a)
            b-=eta*expit(b)
    r=np.array(rows)
    return scene('Наблюдаемая пара и шум','Центр фиксирован и равен 1. Векторы контекста одномерны. Отдельные отрицательные слова начали с нуля и движутся одинаково. Их линия совпадает.',
        rf'L=\ln(1+e^{{-s_+}})+{neg}\ln(1+e^{{s_-}})',{'Потеря':loss,'На пару':loss/(neg+1)},
        ['Шаг','s+','s−','Сумма','Среднее'],rows,activeRow=t,axes=['Шаг','Оценка'],focus=[t,a],
        lines=[curve('Наблюдение',r[:,0],r[:,1]),curve('Шум',r[:,0],r[:,2])],bounds=[0,30,-3,3],
        caption=['Обновляем контекст',f'Шаг {t}. Наблюдаемая пара {a:.3f}, каждое шумовое слово {b:.3f}.'])


@register('P.01',3,kind=('Коллекция',0,['Измерения','С пустым файлом','Все файлы пусты']))
def records(rng,t,e,kind):
    sets=[['a1','beta'],['data',''],['alpha','xy'],['a','sigma']]
    if kind:sets[1]=[]
    if kind==2:sets=[[] for _ in sets]
    rows=[];items=[]
    for i,lines in enumerate(sets[:t+1]):
        items.extend(lines)
        rows.append([f'{i+1}.txt',repr(lines),len(lines),sum(v.count('a') for v in lines)])
    sizes=list(map(len,items))
    freq=sum(v.count('a') for v in items)
    return scene('Читаем файлы по очереди','В списке показаны строки без символов перевода строки. Пустая строка имеет длину 0. В пустом файле строк нет.',
        rf'N={len(items)},\quad n_a={freq}',{'Строк':len(items),'Минимум':min(sizes,default='—'),'Максимум':max(sizes,default='—'),'Средняя длина':np.mean(sizes) if sizes else '—','Букв a':freq},
        ['Файл','Строки','Строк','Букв a'],rows,active=t,preview=dict(first=1,title='Прочитанные файлы'),
        caption=['Добавляем файл',f'{t+1}.txt. В нём строк {len(sets[t])}. ' + (
            f'Всего собрано {len(items)} строк, букв a — {freq}. Результат solve — ({min(sizes)}, {max(sizes)}, {np.mean(sizes):.4g}, {freq}).'
            if sizes else 'Строк нет. Статистика длин не определена. По условию solve вернёт (0, 0, 0.0, 0).')])
