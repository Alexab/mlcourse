from functools import lru_cache

import numpy as np
from . import register,scene,curve,field,cloud,points
from ..datasets import xy,table,cardio

@register('01.08',2, front=('Впереди, м',1.2,0,3,.05),left=('Слева, м',.65,0,2,.05),limit=('Порог правила',1.3,0,3,.05))
def robot(rng,t,e,front,left,limit):
    from sklearn.tree import DecisionTreeClassifier
    x,y=xy('robot2')
    codes,names=y.factorize(sort=True)
    X=x.to_numpy()
    depth=t+1
    model=DecisionTreeClassifier(max_depth=depth,random_state=3).fit(X[:3500],codes[:3500])
    pred=model.predict([[front,left]])[0]
    rule='Sharp-Right-Turn' if front<=limit else 'Move-Forward'
    actions={'Move-Forward':'Вперёд','Sharp-Right-Turn':'Резко вправо','Slight-Right-Turn':'Чуть вправо','Slight-Left-Turn':'Чуть влево'}
    select=np.flatnonzero((X[:,0]<3)&(X[:,1]<2))
    i=rng.choice(select,90,replace=False)
    splits=[]
    tree=model.tree_
    stack=[(0,0,3,0,2,1)]
    while stack:
        node,x0,x1,y0,y1,level=stack.pop()
        if tree.children_left[node]<0 or x1<=x0 or y1<=y0:continue
        h=tree.threshold[node]
        if tree.feature[node]==0:
            if x0<h<x1:splits.append([level,h,y0,h,y1])
            parts=[(x0,min(x1,h),y0,y1),(max(x0,h),x1,y0,y1)]
        else:
            if y0<h<y1:splits.append([level,x0,h,x1,h])
            parts=[(x0,x1,y0,min(y1,h)),(x0,x1,max(y0,h),y1)]
        for child,bounds in zip((tree.children_left[node],tree.children_right[node]),parts):
            stack.append((child,*bounds,level+1))
    return scene('Развилка у стены','Крест — текущий запрос (впереди, слева). Точки — 90 записей журнала с командами оператора. Фон и синий пунктир — области и вопросы дерева, оранжевая линия — порог вашего правила. Вдоль горизонтали отложено расстояние впереди, вдоль вертикали — слева. Контроль составляют последние 1 956 наблюдений.',
            r'f(x)=\operatorname{tree}(x_1,x_2)',{'Глубина':model.get_depth(),'Ваше правило':actions[rule],'Дерево':actions[names[pred]],'Правило на контроле':np.mean(y.iloc[3500:].to_numpy()==np.where(X[3500:,0]<=limit,'Sharp-Right-Turn','Move-Forward')),'Дерево на контроле':model.score(X[3500:],codes[3500:])},
            ['Метка','Решение','Объектов'],[(j,actions[n],sum(codes==j)) for j,n in enumerate(names)],
            splits=splits,depth=depth,classNames=[actions[n] for n in names],points=np.c_[X[i],codes[i]],focus=[front,left],focusParam=['front','left'],heat=field(model.predict,(0,3,0,2)),lines=[dict(curve('Порог правила',[limit,limit],[0,2]),color=4)])


@register('01.09',4, data=('Задача',0,['Отказ станка','Состояние прибора','Мощность','Направление движения']), features=('Число признаков',2,1,6,1))
def features(rng,t,e,data,features):
    name=['ai4i','meter','power','robot4'][data]
    x,y=xy(name)
    view=x.iloc[t*8:t*8+8,:features]
    a=view.to_numpy().tolist()
    # Keep the factor order in the dataset. Show the selected eight rows in the chart as well.
    return scene('Прикладные наборы курса', ['Type — категория изделия, Air temperature — температура воздуха в кельвинах. Machine failure равен 1 при отказе и 0 в остальных случаях. Коды причин отказа известны только после события.','Класс обозначен цифрой, но усреднять такие метки бессмысленно.','Мощность измеряется числом. Ошибка на 2 МВт отличается от ошибки на 20 МВт.','Четыре действия образуют множество классов.'][data],
                 rf'n={len(x)},\quad d={view.shape[1]},\quad n\cdot d={len(x)*view.shape[1]}',{'Объектов':len(x),'Выбрано признаков':view.shape[1],'Задача':'регрессия' if data==2 else 'классификация'},
                 [*view.columns,y.name],[row+[target] for row,target in zip(a,y.iloc[view.index])],
                 activeRow=0, preview=dict(first=t*8+1),
                 bars=[('Используемые',view.shape[1]),('Доступные',x.shape[1])])


@lru_cache(maxsize=1)
def _fit_cardio():
    """Choose both boundaries on the fixed training sample, breaking ties in grid order."""
    (X,y),_=cardio()
    x,h=X.T
    i,j=np.mgrid[60:121,100:171].reshape(2,-1,1)
    k=np.count_nonzero(((x>i)&(h<j))!=(y>0),axis=1).argmin()
    # Store slopes as tenths to make the strict inequality exact on the integer data.
    m,c=np.mgrid[1:21,100:171].reshape(2,-1,1)
    l=np.count_nonzero((10*(h-c)<m*(x-80))!=(y>0),axis=1).argmin()
    return int(i[k,0]),int(j[k,0]),int(m[l,0]),int(c[l,0])


@register('01.01',2, sample=('Точки на графике',0,['Обучение · 114','Проверка · 400']),
          a=('Порог пульса, уд/мин',95,60,120,1),b=('Порог гемоглобина, г/л',120,100,170,1))
def expert(rng,t,e,sample,a,b):
    data=cardio()
    X,y=data[sample]
    p,h,m,c=_fit_cardio()
    slope=m/10
    label=str(slope).replace('.',',')
    titles=['Пороги вручную','Пороги по данным','Прямая по данным']
    def mistakes(i,Z,target):
        x,v=Z.T
        if i==2:
            positive=10*(v-c)<m*(x-80)
        else:
            u,w=(a,b) if i==0 else (p,h)
            positive=(x>u)&(v<w)
        return int(np.count_nonzero(positive!=(target>0)))
    rows=[]
    for i in range(t+1):
        train,test=[mistakes(i,*d) for d in data]
        rows.append([titles[i],f'{train} из 114',train/114,f'{test} из 400',test/400])
    left,right,low,high=40,130,80,190
    if t<2:
        u,w=(a,b) if t==0 else (p,h)
        region=[(u,low),(u,w),(right,w),(right,low)]
        lines=[dict(curve(f'Пульс > {u} · правее',[u,u],[low,w]),color=2),
               dict(curve(f'Гемоглобин < {w} · ниже',[u,right],[w,w]),color=3)]
        condition=rf'x>{u},\quad z<{w}'
        action=('Передвиньте пороги по очереди' if t==0 else 'Сравните с ручным выбором')
        detail=('Оранжевая область лежит одновременно правее синего отрезка и ниже фиолетового.' if t==0 else
                f'Из 4 331 пары выбрали пороги {u} и {w} с минимумом ошибок на 114 примерах. Форма границы сохранилась.')
    else:
        x1=max(left,80+(low-c)/slope)
        x2=min(right,80+(high-c)/slope)
        y1,y2=[c+slope*(x-80) for x in (x1,x2)]
        region=[(x1,low),(x1,y1),(x2,y2),(right,y2),(right,low)]
        lines=[dict(curve(f'Прямая · наклон {label}, высота при x = 80 равна {c}',[x1,x2],[y1,y2]),color=2)]
        condition=rf'z<{slope:g}(x-80)+{c}'
        action='Сравните прямую с углом'
        detail='Перебрали 20 наклонов и 71 высоту при x = 80. Ниже прямой ставим +1. Теперь рост одного показателя может компенсировать рост другого.'
    return scene(titles[t],
        'Круг означает метку −1, квадрат означает +1. Правило даёт +1 на оранжевом фоне и −1 на зелёном фоне и самой границе. Круг на оранжевом или квадрат на зелёном — ошибка. Данные искусственные.',
        rf'a(x,z)=+1\ \text{{при }}{condition},\quad -1\ \text{{иначе}}',
        {'Ошибок на графике':rows[t][1+2*sample],'Доля ошибок на графике':rows[t][2+2*sample]},
        ['Правило','Обучение','Доля ошибок','Проверка','Доля ошибок'],rows,activeRow=t,
        caption=[action,detail],classNames=['Метка −1','Метка +1'],points=np.c_[X,(y>0).astype(int)],
        active=None if sample else 1,bounds=[left,right,low,high],positiveRegion=region,lines=lines,
        axes=['Пульс x, уд/мин','Гемоглобин z, г/л'])


def _sine(n=10,noise=.2,seed=11):
    r=np.random.default_rng(seed)
    x=np.linspace(0,1,n)
    return x,np.sin(2*np.pi*x)+r.normal(0,noise,n)


@register('01.02',10, mode=('Прогноз между узлами',0,['Ломаная через точки','Ближайшая точка','Гладкая кривая']),q=('Новая точка x',.35,0,1,.01))
def memorize(rng,t,e,mode,q):
    x,y=_sine()
    smooth=np.polynomial.Polynomial.fit(x,y,3)
    def predict(u):
        u=np.asarray(u,float)
        if mode==0:return np.interp(u,x,y)
        if mode==1:return y[np.abs(u[...,None]-x).argmin(-1)]
        return smooth(u)
    r=np.random.default_rng(29)
    u=np.sort(r.uniform(0,1,10))
    v=np.sin(2*np.pi*u)+r.normal(0,.2,10)
    shown=u[:t]
    grid=np.linspace(0,1,301)
    new=np.mean((predict(shown)-v[:t])**2) if t else 'шаг 1'
    rows=[[i+1,a,b,predict(a),(predict(a)-b)**2] for i,(a,b) in enumerate(zip(u[:t],v[:t]))]
    return scene('Запоминание выборки и прогноз между узлами','Синие точки — 10 известных измерений. Шаг добавляет новое измерение (оранжевый квадрат), которого не было в выборке. Крест — ответ в выбранной точке x.',
        (r'\hat y=y_i+(y_{i+1}-y_i)\frac{x-x_i}{x_{i+1}-x_i},\quad x_i\le x\le x_{i+1}',
         r'\hat y=y_j,\quad j=\min\arg\min_i |x-x_i|',
         r'\hat y(x)=w_0+w_1x+w_2x^2+w_3x^3')[mode],
        {'MSE на известных точках':np.mean((predict(x)-y)**2),'MSE на новых точках':new,'Ответ в x':float(predict(q))},
        ['№','x','Измерение','Ответ','Квадрат ошибки'],rows,activeRow=max(0,t-1),
        classNames=['Известные','Новые'],points=np.r_[np.c_[x,y,np.zeros(10)],np.c_[shown,v[:t],np.ones(t)]],
        focus=[q,float(predict(q))],focusParam='q',lines=[dict(curve(['Ломаная','Ближайшая точка','Кубический полином'][mode],grid,predict(grid)),color=2)],
        axes=['x','y'])


def _clouds():
    r=np.random.default_rng(21)
    centers=np.array([[-1.6,-.9],[1.5,-.8],[.1,1.7]])
    X=np.concatenate([r.normal(c,.75,(20,2)) for c in centers])
    return X,np.repeat([0,1,2],20)


THRESHOLDS=[-3,-2,-1,0,1,2,3]


@register('01.03',6, kind=('Тип задачи',0,['Бинарная классификация','Многоклассовая классификация','Регрессия','Кластеризация']),theta=('Порог θ',-3,-3,3,.1),k=('Число кластеров',3,2,4,1))
def tasks(rng,t,e,kind,theta,k):
    X,c=_clouds()
    w=np.array([.8,.6])
    if kind==0:
        y=(c>0).astype(int)
        s=X@w
        pred=(s>theta).astype(int)
        return scene('Оценка и порог','Классы: A — нижнее левое облако, B — два остальных. Модель вычисляет оценку s(x)=0,8x₁+0,6x₂, решение — сравнение с порогом θ. Сдвиг порога сдвигает границу параллельно самой себе.',
            rf'a(x)=\operatorname{{sign}}(s(x)-\theta),\quad \theta={theta:g}',
            {'Ошибок':int(np.sum(pred!=y)),'Пропусков B':int(np.sum((pred==0)&(y==1))),'Ложных B':int(np.sum((pred==1)&(y==0))),'Доля ошибок':np.mean(pred!=y)},
            ['x₁','x₂','Класс','s(x)','Ответ'],[[*p,'AB'[a],v,'AB'[b]] for p,a,v,b in zip(X,y,s,pred)],
            classNames=['A','B'],points=np.c_[X,y],heat=field(lambda q:(q@w>theta).astype(int)),
            sweepValues=dict(key='theta',values=THRESHOLDS),
            caption=['Сдвигаем порог','θ = '+f'{theta:g}'.replace('-','−')+'. '+f'Пропусков B {int(np.sum((pred==0)&(y==1)))}, ложных B {int(np.sum((pred==1)&(y==0)))}, всего ошибок {int(np.sum(pred!=y))}.'])
    if kind==1:
        centers=np.array([X[c==j].mean(0) for j in range(3)])
        pred=((X[:,None]-centers)**2).sum(2).argmin(1)
        return scene('Три класса','Каждый объект относится к одному из трёх классов. Граница составлена из отрезков: точка получает класс ближайшего центра. Число ошибок считают так же, как в бинарной задаче, но матрица ошибок уже 3×3.',
            r'a(x)=\arg\min_{y\in\{A,B,C\}}\|x-\mu_y\|',{'Ошибок':int(np.sum(pred!=c)),'Классов':3},
            ['x₁','x₂','Класс','Ответ'],[[*p,'ABC'[a],'ABC'[b]] for p,a,b in zip(X,c,pred)],
            classNames=['A','B','C'],points=np.c_[X,c],heat=field(lambda q:((q[:,None]-centers)**2).sum(2).argmin(1)),stepLimit=0)
    if kind==2:
        x,y=X[:,0],.9*X[:,0]+.5*X[:,1]
        A=np.c_[x,np.ones_like(x)]
        wb=np.linalg.lstsq(A,y,rcond=None)[0]
        p=A@wb
        r=y-p
        grid=np.linspace(-3.5,3.5,50)
        return scene('Регрессия','Те же 60 объектов, но ответ теперь вещественное число y=0,9x₁+0,5x₂, а признак один — x₁. Прямая подобрана методом наименьших квадратов. R² сравнивает ошибку модели с ошибкой константы «среднее значение».',
            r'R^2=1-\frac{\sum_i(y_i-a(x_i))^2}{\sum_i(y_i-\bar y)^2}',
            {'MAE':np.mean(abs(r)),'MSE':np.mean(r**2),'R²':1-np.sum(r**2)/np.sum((y-y.mean())**2)},
            ['x','y','Прогноз','Остаток'],zip(x,y,p,r),points=np.c_[x,y,np.zeros(60)],
            links=[[[a,b],[a,v]] for a,b,v in zip(x,y,p)],lines=[curve('Модель',grid,wb[0]*grid+wb[1])],axes=['Признак x','Ответ y'],stepLimit=0)
    from scipy.spatial.distance import cdist
    centers=X[[0,25,45,55][:k]].copy()
    done=False
    it=0
    for it in range(t+1):
        lab=cdist(X,centers).argmin(1)
        next_c=np.array([X[lab==j].mean(0) if (lab==j).any() else centers[j] for j in range(k)])
        done=np.allclose(next_c,centers,rtol=0,atol=1e-10)
        if it==t or done:break
        centers=next_c
    inertia=float(np.sum((X-centers[lab])**2))
    return scene('Кластеризация','Меток нет: цвет точки выдан алгоритмом, а не учителем. Шаг выполняет одну итерацию k-средних (лекция 07). Сравните разбиения на 2, 3 и 4 группы: какое «правильное», данные сами не говорят.',
        r'\sum_{i}\|x_i-\mu_{a(x_i)}\|^2\to\min',{'Групп':k,'Сумма квадратов':inertia,'Итераций':it},
        ['x₁','x₂','Группа'],[[*p,int(g)+1] for p,g in zip(X,lab)],classNames=[f'Группа {j+1}' for j in range(k)],
        points=np.c_[X,lab],centers=centers,heat=field(lambda u:((u[:,None]-centers)**2).sum(2).argmin(1)),
        stepLimit=it if done else 6)


@register('01.04',5,True, view=('Представление',0,['Прямая и остатки','Признаки x, x², 1','Признаки x, sin x, 1','Классификация: отступ']),slope=('Наклон',.8,-1,2.5,.05),b=('Сдвиг',.2,-2,3,.1),noise=('Выброс',0,-4,4,.2))
def errors(rng,t,e,view,slope,b,noise):
    if view in (1,2):
        r=np.random.default_rng(24)
        x=np.sort(r.uniform(0,10,200))
        y=.9*x+1.6*np.sin(x)+.8+r.normal(0,1,200)
        basis=[lambda u:u,(lambda u:u*u) if view==1 else np.sin,np.ones_like]
        F=np.column_stack([f(x) for f in basis])
        w=np.linalg.lstsq(F,y,rcond=None)[0]
        grid=np.linspace(0,10,201)
        fit=np.column_stack([f(grid) for f in basis])@w
        res=y-F@w
        name='x^2' if view==1 else r'\sin x'
        return scene('Одна модель — разные признаки','200 точек одной зависимости. Модель в обоих режимах линейна по параметрам: меняется только набор признаков. Коэффициенты найдены методом наименьших квадратов.',
            rf'a(x)=\theta_1x+\theta_2{name}+\theta_3,\quad \theta=({w[0]:.2f};\ {w[1]:.2f};\ {w[2]:.2f})',
            {'MSE':np.mean(res**2),'MAE':np.mean(abs(res)),'θ₁':w[0],'θ₂':w[1],'θ₃':w[2]},
            ['x','y','Прогноз'],zip(x[::10],y[::10],(F@w)[::10]),points=np.c_[x,y,np.zeros(200)],editableCount=0,
            lines=[dict(curve('Модель',grid,fit),color=2)],stepLimit=0)
    if view==3:
        x0=np.array([-2.5,-1.6,-.9,-.3,.4,.8,1.5,2.4])
        y0=np.array([0,0,0,1,0,1,1,1])
        pts,y01,ids=points(rng,e,np.c_[x0,2*y0-1,y0])
        x=pts[:,0]
        y=2*y01-1
        s=slope*x+b
        m=y*s
        log=np.log1p(np.exp(-m))
        k=min(t,len(x)-1)
        grid=np.linspace(-3,3,61)
        return scene('Отступ объекта','Модель выдаёт оценку s(x)=wx+b, класс — её знак. Отступ M=y·s(x): знак говорит, верен ли ответ, модуль — насколько он уверен. Пороговая потеря считает только ошибки, гладкая логистическая наказывает и малый положительный отступ.',
            rf'M_{{{k+1}}}=y\,s(x)={y[k]:+d}\cdot({s[k]:.2f})={m[k]:.2f}',
            {'Ошибок [M<0]':int(np.sum(m<0)),'Средняя логистическая потеря':np.mean(log),'Отступ выбранного':m[k]},
            ['x','y','s(x)','M','[M<0]','ln(1+e⁻ᴹ)'],zip(x,y,s,m,(m<0).astype(int),log),active=k,ids=ids,dotParam='__t__',stepLimit=len(x)-1,
            points=np.c_[x,y,y01],classNames=['−1','+1'],
            lines=[curve('Оценка s(x)',grid,slope*grid+b),curve('Ноль',[-3,3],[0,0])],
            lineHandles=dict(p1=[-2.5,float(slope*-2.5+b)],p2=[2.5,float(slope*2.5+b)],kind='slope_intercept',params=['slope','b']),
            axes=['Признак x','Ответ и оценка'])
    x0=np.arange(6,dtype=float)
    y0=x0*.75+.5+rng.normal(0,.27,6)
    y0[4]+=noise
    pts,_,ids=points(rng,e,np.c_[x0,y0,np.zeros(6)])
    x,y=pts[:,0],pts[:,1]
    k=min(t,len(x)-1)
    fit=x*slope+b
    r=y-fit
    xlo,xhi=min(-.2,float(x.min())),max(5.2,float(x.max()))
    grid=np.linspace(xlo,xhi,2)
    return scene('Цена отклонения','Кольцо отмечает выбранное измерение. Перетащите любую точку, чтобы создать выброс, или двигайте концы прямой вручную, сравнивая MAE и MSE.',
        rf'r_{{{k+1}}}\approx {y[k]:.4f}-({fit[k]:.2f})\approx {r[k]:.4f}',
        {'MAE':np.mean(abs(r)),'MSE':np.mean(r**2),'Остаток':r[k],'Доля суммы квадратов':r[k]**2/(r@r) if r@r else None},
        ['x','y','Прогноз','|r|','r²'],zip(x,y,fit,abs(r),r*r),ids=ids,regression=True,dotParam='__t__',stepLimit=len(x)-1,
        points=np.c_[x,y,np.zeros(len(x))],links=[[[x[j],y[j]],[x[j],fit[j]]] for j in range(len(x))],
        lines=[curve('Модель',grid,grid*slope+b),curve('Остаток',[x[k],x[k]],[y[k],fit[k]])],
        lineHandles=dict(p1=[float(grid[0]),float(grid[0]*slope+b)],p2=[float(grid[1]),float(grid[1]*slope+b)],kind='slope_intercept',params=['slope','b']),
        active=k)


from functools import lru_cache


@lru_cache(maxsize=1)
def _cardio_fits():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import PolynomialFeatures, StandardScaler
    import warnings
    (X,y),(Xn,yn)=cardio()
    out=[]
    for M in range(10):
        if M==0:
            major=1 if np.mean(y>0)>.5 else -1
            out.append((lambda q,v=major:np.full(len(q),v),np.mean(y!=major),np.mean(yn!=major)))
            continue
        m=make_pipeline(StandardScaler(),PolynomialFeatures(M),StandardScaler(),LogisticRegression(C=1e6,max_iter=20000))
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            m.fit(X,y)
        out.append((m.predict,np.mean(m.predict(X)!=y),np.mean(m.predict(Xn)!=yn)))
    return out


@register('01.05',9,True,sweep='M',M=('Степень M',0,0,9,1),task=('Задача',0,['Регрессия · синус','Классификация · пульс и гемоглобин']),n=('Число примеров',10,10,100,1),noise=('Шум',.3,0,1,.05),truth=('Истинная зависимость',0,['Скрыта','Показать']),sample=('Выборка',0,['Учебная','Случайная по варианту']),final=('Итоговая проверка',0,['Скрыта','Открыть после выбора']))
def generalize(rng,t,e,M,task,n,noise,truth,sample,final):
    degrees=np.arange(10)
    if task==1:
        fits=_cardio_fits()
        (X,y),(Xn,yn)=cardio()
        train,valid=np.array([f[1:] for f in fits]).T
        scores=[[k,a,b] for k,a,b in zip(degrees,train,valid)]
        return scene('Извилистая граница','Модель — логистическая регрессия на всех произведениях пульса и гемоглобина до степени M. При больших M граница обводит отдельные точки выборки. Ошибка на 400 новых пациентах растёт.',
            rf'a(x)=\operatorname{{sign}}\sum_{{p+q\le {M}}}w_{{pq}}\,x_1^px_2^q',{'Ошибка на выборке':train[M],'Ошибка на новых':valid[M]},
            ['Степень','Выборка','Новые'],scores,activeRow=M,classNames=['Здоров','Миокардит'],points=np.c_[X,(y>0).astype(int)],editableCount=0,
            heat=field(lambda q:(fits[M][0](q)>0).astype(int),(40,130,90,180),70),axes=['Пульс, уд/мин','Гемоглобин, г/л'],
            comparison=dict(title='Доля ошибок по степени M',lines=[curve('Выборка',degrees,train),curve('Новые пациенты',degrees,valid)],
                            bounds=[0,9,0,max(.5,max(valid))*1.06],axes=['Степень M','Доля ошибок'],cursor=M,cursorParam='M',focus=[M,valid[M]],markers=[[M,train[M]]]))
    if not sample:rng=np.random.default_rng(2)
    f=lambda x:np.sin(2*np.pi*x)
    x=np.linspace(0,1,n)
    y=f(x)+rng.normal(0,noise,n)
    train_edits={k:v for k,v in e.items() if int(k)<1000}
    train_pts,_,train_ids=points(rng,train_edits,np.c_[x,y,np.zeros(n)])
    tx,ty=train_pts[:,0],train_pts[:,1]
    u=np.linspace(.0025,.9975,200)
    val=f(u)+rng.normal(0,noise,len(u))
    fits=[np.polynomial.Polynomial.fit(tx,ty,k) for k in degrees]
    scores=[[k,np.mean((ty-m(tx))**2),np.mean((val-m(u))**2)] for k,m in zip(degrees,fits)]
    m=fits[M]
    test=np.random.default_rng(81459).uniform(0,1,200)
    train,valid=np.array(scores).T[1:]
    curve_x=np.linspace(0,1,401)
    all_pts=np.r_[np.c_[tx,ty,np.zeros(len(tx))],np.c_[u[::10],val[::10],np.ones(20)]]
    all_ids=train_ids+[1000+j for j in range(20)]
    return scene('От константы к полиному','Шаг или клик на нижнем графике меняет степень M. Синие точки можно двигать и добавлять прямо на графике; оранжевые квадраты — проверочная выборка. Рост ошибки валидации при падении ошибки обучения указывает на переобучение.',
        rf'y(x,w)=\sum_{{j=0}}^{{{M}}}w_jx^j',{'MSE обучения':scores[M][1],'MSE валидации':scores[M][2],'Контроль без шума':np.mean((m(test)-f(test))**2) if final else 'скрыт'},
        ['Степень','Обучение','Валидация'],scores,activeRow=M,classNames=['Обучение','Валидация'],points=all_pts,ids=all_ids,editableCount=len(tx),regression=True,
        comparison=dict(title='Средняя квадратичная ошибка по степени полинома',lines=[curve('Обучение',degrees,train),curve('Валидация',degrees,valid)],
                        bounds=[0,9,0,min(max(1e-6,max(train),max(valid)),4)*1.06],axes=['Степень M','MSE'],cursor=M,cursorParam='M',focus=[M,valid[M]],markers=[[M,train[M]]]),
        lines=[dict(curve('Степень '+str(M),curve_x,m(curve_x)),color=2)]+([dict(curve('sin 2πx',curve_x,f(curve_x)),color=3)] if truth else []))


def ratio(a,b):
    return float(a/b) if b else None


@register('01.07',21,sweep='p',descending=True,p=('Порог',1.05,0,1.05,.05),cost=('Цена пропуска',8,1,50,1),source=('Пример',0,['12 пациентов','AI4I · нулевой балл','AI4I · оценка по моменту']))
def metrics(rng,t,e,p,cost,source):
    if source:
        x,y=xy('ai4i')
        y=y.to_numpy().astype(bool)
        scores=np.zeros(len(y)) if source==1 else np.clip((x.iloc[:,4].to_numpy()-25)/50,0,1)
    else:
        y=np.array([0,0,0,1,0,0,1,0,0,1,1,1],bool)
        scores=np.array([.04,.1,.16,.24,.31,.36,.45,.48,.62,.68,.76,1.00])
    def counts(k):
        a=scores>=k
        return [int(np.sum(mask)) for mask in [y&a,~y&a,y&~a,~y&~a]]
    tp,fp,fn,tn=counts(p)
    recall=ratio(tp,tp+fn)
    prec=ratio(tp,tp+fp)
    grid=np.arange(22)/20
    counts_all=np.array([counts(k) for k in grid])
    # Between two scores no decision changes. At an observed score the
    # observation is still counted as positive, hence the jump to its right.
    values,ids=np.unique(scores,return_inverse=True)
    jumps=np.bincount(ids,weights=np.where(y,cost,-1))
    prices=np.r_[sum(~y),sum(~y)+np.cumsum(jumps)]
    cut=np.r_[0,np.repeat(values,2),1.05]
    explain='По горизонтали — порог, по вертикали — цена. Крест обозначает выбранный порог. В матрице строки задают факт, столбцы — решение. Основной класс — болезнь (отказ): пропуск — ошибка I рода, ложная тревога — II рода.'
    return scene('Цена ошибок при разных порогах',explain+' Условие тревоги — оценка не меньше порога. Пока порог остаётся в промежутке между соседними баллами, решения не меняются. В AI4I балл по моменту не калиброван.',
        rf'C={fp}+{cost}\cdot {fn}={fp+cost*fn}',
        {'Accuracy':(tp+tn)/len(y),'Accuracy «всегда норма»':np.mean(~y),'Precision':prec,'Recall':recall,'F1':ratio(2*tp,2*tp+fp+fn),'Цена':fp+cost*fn},
        ['Порог','TP','FP','FN','TN','Цена'],[[k,*row,row[1]+cost*row[2]] for k,row in zip(grid,counts_all)],active=round(p*20),
        observations=None if source else list(zip(scores,y,scores>=p)),
        cursor=p,cursorParam='p',matrix=[[tp,fn],[fp,tn]],matrixLabels=['Отказ','Норма'] if source else ['Болен','Здоров'],matrixNames=[['TP','FN'],['FP','TN']],
        bounds=[0,1.05,0,max(prices)*1.06],lines=[curve('Цена решения',cut,np.repeat(prices,2))],focus=[p,fp+cost*fn],focusParam='p')
