import numpy as np
from scipy.spatial.distance import cdist
from . import register,scene,curve,field,cloud,points,require_binary

KERNELS=['Прямоугольное','Треугольное','Епанечникова','Квартическое','Гауссово']
def kernel(u,k):
    t=np.abs(u)
    if k==4: return np.sqrt(2/np.pi)*np.exp(-2*t**2)
    if k==3: return 15/16*np.maximum(0,1-t*t)**2
    if k==2: return .75*np.maximum(0,1-t*t)
    if k==1: return np.maximum(0,1-t)
    return .5*(t<1)


@register('02.01 X.01',4,True,p=('Порядок p',2,.5,5,.25),w=('Вес x₁',1,.1,4,.1))
def metric(rng,t,e,p,w):
    x,y,ids=points(rng,e,[[.5,1.3,0],[1,.8,1],[-1.4,.15,1],[.5,-1.7,0],[-1.2,-1.75,1]])
    dist=lambda v:(w*abs(v[:,0])**p+abs(v[:,1])**p)**(1/p)
    d=dist(x)
    order=d.argsort()
    a=np.linspace(0,2*np.pi,241)
    v=np.c_[np.cos(a),np.sin(a)]
    v/=dist(v)[:,None]
    return scene('Окрестность единичного радиуса','При p < 1 контур имеет впадины. Сравните путь по двум осям и прямое расстояние между (0,0) и (1,1).',
        rf'\rho=( {w}|x_1|^{{{p}}}+|x_2|^{{{p}}})^{{1/{p}}}',
        {'Ближайший':ids[order[0]]+1,'По осям':w**(1/p)+1,'По диагонали':(w+1)**(1/p)},
        ['Объект','x₁','x₂','ρ'],[(i+1,*z,r) for i,z,r in zip(ids,x,d)],
        **cloud(x,y,ids,focus=[0,0],stepLimit=len(x)-1,active=order[min(t,len(x)-1)],dotParam={'param':'__t__','map':order.argsort().tolist()},lines=[curve('ρ = 1',*v.T),curve('Сосед',*np.vstack(([0,0],x[order[min(t,len(x)-1)]])).T)]))


from functools import lru_cache


@lru_cache(maxsize=None)
def blobs(n=120,std=1.6):
    """The lecture demo set make_blobs(random_state=0), centred and scaled into the plot square."""
    from sklearn.datasets import make_blobs
    X,y=make_blobs(n_samples=n,centers=2,cluster_std=std,random_state=0)
    X=(X-[1.47,2.71])/1.4
    return np.c_[X,y]


@lru_cache(maxsize=None)
def compact():
    """Slides 18–23: a compact class near (1,1) inside a class scattered over [-2,4]²."""
    r=np.random.default_rng(18)
    a=r.normal([1,1],.35,(25,2))
    b=r.uniform(-2,4,(45,2))
    b=b[np.hypot(*(b-[1,1]).T)>.5]
    return np.r_[np.c_[a,np.zeros(len(a))],np.c_[b,np.ones(len(b))]]-[1,1,0]


def votes(d,y,k,mode):
    order=np.argsort(d,axis=1,kind='stable')
    rank=order.argsort(axis=1)
    w=(rank<k).astype(float)
    if mode==1:w*=(k-rank)/k
    if mode==2:w*=.6**rank
    return w,w@np.eye(2)[y]


def winner(s):
    return np.where(np.isclose(s[:,0],s[:,1],rtol=1e-9,atol=0),-1,s.argmax(1))


@register('02.02',12,True,k=('Соседей k',3,1,30,1),mode=('Веса',0,['Равные','Линейные (k+1−i)/k','Экспоненциальные 0,6^(i−1)']),data=('Данные',0,['Три точки','120 точек демо лекции']),u=('Запрос x',0,-3,3,.1),v=('Запрос y',0,-3,3,.1))
def knn(rng,t,e,k,mode,data,u,v):
    x,y,ids=points(rng,e,blobs() if data else [[1,0,0],[0,2,1],[0,-3,1]])
    k=min(k,len(x))
    q=[u,v]
    dist=cdist([q],x)
    w,s=votes(dist,y,k,mode)
    a,b=s[0]
    idx=np.argsort(dist[0],kind='stable')
    count=min(k,t)
    contributions=w[0,idx[:count]]@np.eye(2)[y[idx[:count]]]
    partial_a,partial_b=contributions
    return scene('Вклад соседей в решение', 'Серая область ничьей не получает класс. В начале связи скрыты. Шаги 1…k открывают их по рангу. Итог учитывает все k. На 120 точках увеличивайте k и следите, как граница становится глаже.',
        rf'\Gamma_A^{{({count})}}={partial_a:.3f},\quad\Gamma_B^{{({count})}}={partial_b:.3f}',
        {'Фактическое k':k,'Решение':{0:'A',1:'B',-1:'ничья'}[winner(s)[0]],'Перевес A':a-b,'Открыто A':partial_a,'Открыто B':partial_b},
        ['№','Класс','d','Ранг','Вес'],[(i+1,'AB'[j],r,l+1,z) for i,j,r,l,z in zip(ids,y,dist[0],idx.argsort(),w[0])],
        **cloud(x,y,ids,focus=q,focusParam=['u','v'],stepLimit=k,bars=[('A · открыто',partial_a),('B · открыто',partial_b)],links=[[q,x[i]] for i in idx[:count]],active=idx[count-1] if count else -1,
            heat=field(lambda a:winner(votes(cdist(a,x),y,k,mode)[1]))))


@lru_cache(maxsize=None)
def _iris_curves():
    from sklearn.datasets import load_iris
    X,y=load_iris(return_X_y=True)
    d=cdist(X,X)
    order=np.argsort(d,axis=1,kind='stable')
    own=order
    loo=np.argsort(np.where(np.eye(len(X),dtype=bool),np.inf,d),axis=1,kind='stable')
    ks=np.arange(1,61)
    def err(o,k):
        lab=y[o[:,:k]]
        counts=np.stack([(lab==c).sum(1) for c in range(3)],1)
        return np.mean(counts.argmax(1)!=y)
    return ks,np.array([err(own,k) for k in ks]),np.array([err(loo,k) for k in ks])


@register('02.03',19,k=('Соседей',3,1,35,1),mode=('Разбиение',0,['LOO','5 блоков','Без исключения']),view=('Показать',0,['Исключение по шагам','Iris: ошибка от k']))
def cv(rng,t,e,k,mode,view):
    if view:
        ks,own,loo=_iris_curves()
        kk=min(k,60)
        return scene('Смещённая и честная оценки','Ирисы Фишера: 150 цветков, 4 признака, 3 вида. Синяя кривая считает объект соседом самого себя, оранжевая — честный скользящий контроль LOO. При k = 1 первая равна нулю.',
            r'\operatorname{LOO}(k)=\frac1n\sum_{i=1}^n\big[a_k(x_i;X\setminus x_i)\ne y_i\big]',
            {'С собственным голосом':own[kk-1],'LOO':loo[kk-1],'Лучшее k по LOO':int(ks[np.argmin(loo)]),'Минимум LOO':loo.min()},
            ['k','С собственным голосом','LOO'],zip(ks,own,loo),activeRow=kk-1,
            comparison=dict(title='Доля ошибок на Iris',lines=[curve('С собственным голосом',ks,own),curve('LOO',ks,loo)],bounds=[1,60,0,.12],axes=['Число соседей k','Доля ошибок'],cursor=kk,cursorParam='k',focus=[kk,loo[kk-1]]),
            caption=['Сравниваем оценки',f'k = {kk}. С собственным голосом {own[kk-1]:.4f}, LOO {loo[kk-1]:.4f}.'])
    x,y,_=points(rng,{},n=10)
    x[10]=x[0]+[.09,.06]  # similar measurements, opposite labels
    d=cdist(x,x)
    groups=np.arange(len(x))%(20 if mode==0 else 5)
    if mode!=2:d[groups[:,None]==groups[None,:]]=np.inf
    avail=int(np.isfinite(d[t]).sum())
    k_eff=min(k,avail)
    predictions=[votes(d,y,j,0)[1].argmax(1) for j in range(1,avail+1)]
    pred=predictions[k_eff-1]
    sel=np.argsort(d[t])[:k_eff]
    return scene('Разделение объектов при проверке', 'Крестом отмечен проверяемый объект. При равном числе голосов здесь выбирается A. Идентификаторы блоков начинаются с нуля.'+(f' В текущей схеме доступно {avail} соседей (использовано k = {k_eff}).' if k>avail else ''),
        rf'E={int((pred!=y).sum())}/20',{'Ошибок':sum(pred!=y),'Ошибка':np.mean(pred!=y),'Номер блока':int(groups[t]) if mode!=2 else 'нет'},
        ['№','Блок','Класс','Прогноз'],[(i+1,g if mode!=2 else '—','AB'[a],'AB'[b]) for i,(g,a,b) in enumerate(zip(groups,y,pred))],
        axes=['Признак 1','Признак 2'],classNames=['A','B'],points=np.c_[x,y],focus=x[t],links=[[x[t],x[i]] for i in sel],active=t,dotParam='__t__',
        activeBar=k_eff-1,bars=[(f'Ошибка · k = {j+1}',np.mean(a!=y)) for j,a in enumerate(predictions)])


def _parzen_loo(x,y,kind,adapt,hs):
    d=cdist(x,x)
    np.fill_diagonal(d,np.inf)
    out=[]
    for h in hs:
        width=np.maximum(1e-9,np.sort(d)[:,min(3,len(x)-2),None]) if adapt else h
        w=kernel(d/width,kind)
        if kind==4:
            logs=-2*(d/width)**2
            w=np.exp(logs-logs.max(1,keepdims=True))
        s=w@np.eye(2)[y]
        out.append(np.mean(winner(s)!=y))
    return np.array(out)


@register('02.04',17,True,h=('Ширина h',1.8,.05,5,.05),kind=('Ядро',3,KERNELS),adapt=('Окно',0,['Фиксированное','До 4-го соседа']),data=('Данные',0,['18 точек','Компактный класс среди рассеянного','120 точек демо лекции']),u=('Запрос x',0,-3,3,.1),v=('Запрос y',0,-3,3,.1))
def parzen(rng,t,e,h,kind,adapt,data,u,v):
    x,y,ids=points(rng,e,[None,compact(),blobs()][data])
    def score(a):
        d=cdist(a,x)
        width=np.maximum(1e-9,np.sort(d)[:,min(3,len(x)-1),None]) if adapt else np.full((len(d),1),h)
        w=kernel(d/width,kind)
        if kind==4:
            logs=-2*(d/width)**2
            w=np.exp(logs-logs.max(1,keepdims=True))
        return w@np.eye(2)[y],w,width
    q=[u,v]
    hs=np.round(np.arange(.05,5.01,.05),2)
    loo=None if adapt else _parzen_loo(x,y,kind,0,hs)
    votes_,w,width=score([q])
    a,b=votes_[0]
    theta=np.linspace(0,2*np.pi,101)
    r=width[0,0]
    return scene('Вклад каждого соседа',('Гауссовы веса разделены на максимальный вес для этого запроса. Решение сохраняется. ' if kind==4 else '')+'Окружность отмечает h. '+('При переменной ширине h равно расстоянию до 4-го соседа (при разных расстояниях три соседа строго внутри, четвёртый на границе). ' if adapt else '')+'У гауссова ядра есть влияние и за её пределами. Серые области показывают ничью или отсутствие голосов.',
        rf'\sum_i w_i={a+b:.4g},\quad h={r:.4g}' if not adapt else rf'\sum_i w_i={a+b:.4g},\quad h=\rho_{{(4)}}={r:.4g}',
        {'A':a,'B':b,'Решение':('веса ниже точности' if kind==4 else 'пустое окно') if a+b==0 else {0:'A',1:'B',-1:'ничья'}[winner(votes_)[0]]},
        ['№','Класс','d/h','Вес'],[(i+1,'AB'[j],d/r,z) for i,j,d,z in zip(ids,y,cdist([q],x)[0],w[0])],
        **cloud(x,y,ids,focus=q,focusParam=['u','v'],stepLimit=len(x)-1,active=t%len(x),dotParam='__t__',heat=field(lambda a:winner(score(a)[0])),
          lines=[curve('Ширина',u+r*np.cos(theta),v+r*np.sin(theta))] if r<6 else [],
          comparison=None if adapt else dict(title='Ошибка LOO по ширине окна (ничья — ошибка)',lines=[curve('LOO',hs,loo)],bounds=[0,5,0,max(.05,loo.max())*1.06],axes=['Ширина h','Доля ошибок'],cursor=h,cursorParam='h',focus=[h,_parzen_loo(x,y,kind,0,[h])[0]])))


def kind_of(m,w,delta):
    if m<delta:return 'Ш'
    if m<-.1:return 'О'
    if m<=.1:return 'П'
    return 'Э' if w>0 else 'Н'


@register('02.06',15, True, mode=('Алгоритм',0,['STOLP','Потенциалы']),sample=('Данные',0,['Две пары облаков','Случайная выборка']),h=('Радиус',1,.2,3,.1),delta=('Порог шума',-.7,-1,0,.05))
def stolp(rng,t,e,mode,h,delta,sample):
    base=None
    if not sample:
        # The two diagonal islands of each class cannot be covered by one prototype.
        centers=np.repeat([[-2,-1.7],[1.5,1.3],[-1.5,1.7],[1.9,-1.6]],6,axis=0)
        base=np.c_[centers+rng.normal(0,.35,(24,2)),np.repeat([0,1],12)]
    x,y,ids=points(rng,e,base,n=12)
    require_binary(y)
    K=kernel(cdist(x,x)/h,4)
    logs=-2*(cdist(x,x)/h)**2
    np.fill_diagonal(logs,-np.inf)
    K0=np.exp(logs-logs.max(1,keepdims=True))
    sign=1-2*y
    margins=(K0@sign)*sign/np.maximum(K0.sum(1),1e-12)
    ok=margins>=delta
    weights=np.zeros(len(y))
    if not mode:
        for cls in [0,1]:
            j=np.argmax(np.where(y==cls,margins,-np.inf))
            weights[j]=1
            ok[j]=True
    frames=[(weights.copy(),None)]
    for step in range(16):
        m=(K@(sign*weights))*sign
        bad=(m<=0) if mode else (m<=0)&ok&(weights==0)
        if not bad.any() or step==15:break
        selected=np.argmin(np.where(bad,m,np.inf))
        weights[selected]+=1
        frames.append((weights.copy(),selected))
    weights,last=frames[min(t,step)]
    v=sign*weights
    return scene('Усиление голоса соседа' if mode else 'Число отобранных объектов',
        ('Усиливаем точку с наименьшим неположительным отступом. Эталоны — точки с положительным весом.' if mode else 'Начинаем с точки с наибольшим отступом LOO в каждом классе. Типы П, О, Ш проявляются при перекрытии классов (в «Случайной выборке»).')+
        ' В формуле y = 0 для A и 1 для B. Текущий M — перевес своего класса с учётом весов. Отступ LOO вычислен без самой точки при единичных весах и поделён на сумму голосов.',
        rf'\Gamma_A-\Gamma_B=\sum_i \gamma_i(1-2y_i)K(d_i/{h})',
        {'Эталонов':np.count_nonzero(weights),'Ошибок и ничьих':np.sum((K@v)*sign<=0)},
        ['№','Отступ LOO','Тип','Вес','Текущий M'],[(i+1,m,kind_of(m,w,delta),w,b) for i,m,w,b in zip(ids,margins,weights,(K@v)*sign)],
        **cloud(x,y,ids,stepLimit=step,active=last,emphasis=weights,heat=field(lambda a:winner(kernel(cdist(a,x)/h,4)@(np.eye(2)[y]*weights[:,None])))))


@register('02.07 X.02',10,h=('Ширина h',.8,.1,3,.1),kind=('Ядро',4,KERNELS),k=('Соседей k',5,1,12,1),n=('Число точек',60,12,80,1),poly=('Степень полинома МНК',3,1,9,1))
def nw(rng,t,e,h,kind,k,n,poly):
    x=rng.uniform(-3,3,80)[:n]
    y=np.sin(x)+rng.normal(0,.26,n)
    order=x.argsort()
    x,y=x[order],y[order]
    q=-3+t*.6
    u=np.r_[q,np.linspace(-3,3,121)]
    d=abs(u[:,None]-x)
    w=kernel(d/h,kind)
    # Stabilize Gaussian ratios even for tiny remote windows.
    if kind==4:
        logs=-2*(d/h)**2
        w=np.exp(logs-logs.max(1,keepdims=True))
    total=w.sum(1)
    z=np.divide(w@y,total,out=np.full(len(u),np.nan),where=total>0)
    mean=y[d.argsort(1)[:,:k]].mean(1)
    ls=np.polynomial.Polynomial.fit(x,y,poly)
    return scene('Локальное среднее',('Для устойчивости гауссовы веса разделены на максимум в каждой точке. Отношение сохраняется. ' if kind==4 else '')+'Шаг меняет точку запроса. При нулевом знаменателе кривая прерывается. Нормированные веса при ненулевой сумме складываются в единицу.',
        rf'\hat y({q:.2f})=\frac{{{w[0]@y:.5g}}}{{{total[0]:.5g}}}\approx {z[0]:.5g}' if total[0] else r'\sum_i w_i=0',
        {'kNN':mean[0],'Надарая — Ватсон':z[0],'МНК':ls(q),'Сумма весов':total[0],'Ненулевых весов':np.count_nonzero(w[0])},
        ['x','y','Вес','Вклад в числитель','Вклад в прогноз'],zip(x,y,w[0],w[0]*y,w[0]*y/total[0] if total[0] else [None]*n),points=np.c_[x,y,np.zeros(n)],**({'focus':[q,z[0]]} if total[0] else {}),
        focusParam={'param':'__t__','values':[-3+i*.6 for i in range(11)]},
        lines=[curve('Ядерная',u[1:],z[1:]),curve('kNN',u[1:],mean[1:]),curve(f'МНК, степень {poly}',u[1:],ls(u[1:]))])


@register('02.05',144,True,order=('Порядок просмотра',0,['Порядок 1','Порядок 2','Порядок 3']),h=('Радиус h',1,.2,3,.1))
def potentials(rng,t,e,order,h):
    """Slide 25: start from zero charges, visit objects in random order, charge every misclassified one."""
    centers=np.repeat([[-2,-1.7],[1.5,1.3],[-1.5,1.7],[1.9,-1.6]],6,axis=0)
    base=np.c_[centers+np.random.default_rng(3).normal(0,.35,(24,2)),np.repeat([0,1],12)]
    x,y,ids=points(rng,e,base)
    require_binary(y)
    sign=1-2*y
    K=kernel(cdist(x,x)/h,4)
    gamma=np.zeros(len(x))
    seq=np.random.default_rng(100+order).permutation(len(x))
    frames=[(gamma.copy(),None,None)]
    for sweep in range(6):
        changed=False
        for i in seq:
            m=(K[i]@(sign*gamma))*sign[i]
            if m<=0:
                gamma[i]+=1;changed=True
            frames.append((gamma.copy(),i,m))
        if not changed:break
    total=len(frames)-1
    pos=min(t,total)
    g,last,m=frames[pos]
    M=(K@(sign*g))*sign
    return scene('Заряды обучающих объектов','Каждый обучающий объект излучает потенциал с зарядом γ и радиусом h. Объекты просматриваются по одному в случайном порядке. Если объект классифицирован неверно (отступ не положителен), его заряд увеличивается на единицу. Другой порядок даёт другие заряды.',
        r'\Gamma_y(x)=\sum_{i:\,y_i=y}\gamma_i\,K\!\left(\frac{\rho(x,x_i)}{h}\right),\qquad \gamma_i\leftarrow\gamma_i+1\ \text{при}\ M_i\le0',
        {'Ненулевых зарядов':int(np.count_nonzero(g)),'Сумма зарядов':g.sum(),'Ошибок и ничьих':int(np.sum(M<=0)),'Просмотров':pos},
        ['№','Класс','γ','Отступ M'],[(i+1,'AB'[c],a,b) for i,c,a,b in zip(ids,y,g,M)],
        **cloud(x,y,ids,stepLimit=total,active=last if last is not None else -1,emphasis=g,
            heat=field(lambda a:winner(kernel(cdist(a,x)/h,4)@(np.eye(2)[y]*g[:,None])))),
        caption=['Просматриваем объекты',('Объект '+str(ids[last]+1)+(' получил заряд.' if m is not None and m<=0 else ' классифицирован верно, заряд не меняется.')) if last is not None else 'Все заряды равны нулю.'])


def _wave(n=100,seed=41):
    r=np.random.default_rng(seed)
    x=np.sort(r.uniform(-5,5,n))
    return x,np.sin(x)+.3*np.sin(3*x)+r.normal(0,.25,n)


def _nw(x,y,u,h,kind,adapt=False,k=5):
    d=abs(np.asarray(u)[:,None]-x)
    width=np.sort(d,axis=1)[:,[k]] if adapt else h
    w=kernel(d/width,kind)
    if kind==4:
        logs=-2*(d/width)**2
        w=np.exp(logs-logs.max(1,keepdims=True))
    tot=w.sum(1)
    return np.divide(w@y,tot,out=np.full(len(u),np.nan),where=tot>0)


@register('02.08',2,kind=('Ядро',4,KERNELS),adapt=('Ширина',0,['Фиксированная h','До (k+1)-го соседа']),k=('Соседей k',5,1,30,1))
def bandwidth(rng,t,e,kind,adapt,k):
    x,y=_wave()
    u=np.linspace(-5,5,301)
    hs=[.1,1,3]
    curves=[dict(curve(f'h = {h:g}' if not adapt else f'k = {k}',u,_nw(x,y,u,h,kind,adapt,k)),color=2+i) for i,h in enumerate(hs[:1 if adapt else 3])]
    grid=np.round(np.exp(np.linspace(np.log(.05),np.log(4),40)),3)
    def loo(h,kk):
        d=abs(x[:,None]-x);np.fill_diagonal(d,np.inf)
        w=kernel(d/h,kk)
        if kk==4:w=np.exp(-2*(d/h)**2)
        tot=w.sum(1)
        z=np.divide(w@y,tot,out=np.full(len(x),np.nan),where=tot>0)
        return np.mean((z-y)**2) if np.isfinite(z).all() else np.nan
    table=np.array([[loo(h,kk) for kk in range(5)] for h in grid])
    best=[grid[np.nanargmin(table[:,kk])] for kk in range(5)]
    view=min(t,2)
    comparison=[]
    for label,errors in zip(KERNELS,table.T):
        ok=np.isfinite(errors)
        comparison.append(curve(label,np.log10(grid[ok]),errors[ok]))
    if adapt:
        summary=f'Для каждого запроса ширину задаёт расстояние до соседа с номером {int(k)+1}. Внизу для сравнения остаётся ошибка LOO при фиксированных ширинах.'
        caption=['Переменная ширина',f'Измените k = {int(k)} и проследите, какие изгибы сохранятся.']
    else:
        summary='Меняйте ширину при одном ядре, затем ядро при одной ширине. Сравните сглаживание на верхнем графике и ошибку LOO на нижнем. Там показаны только ширины, для которых получены все 100 прогнозов.'
        caption=['Добавляем кривую',['Окно h = 0,1. Где заметен шум?','Сравните изгибы при h = 0,1 и h = 1.','Какие вершины сгладились при h = 3?'][view]]
    return scene('Форма ядра и ширина окна',summary,
        r'\operatorname{LOO}(h)=\frac1n\sum_{i=1}^n\big(a_h(x_i;X\setminus x_i)-y_i\big)^2',
        {'Лучшая h для ядра':best[kind],'LOO в минимуме':np.nanmin(table[:,kind]),'Разброс минимумов по ядрам':np.nanmax(np.nanmin(table,0))-np.nanmin(np.nanmin(table,0))},
        ['Ядро','Лучшая h','Минимум LOO'],[(KERNELS[kk],best[kk],np.nanmin(table[:,kk])) for kk in range(5)],activeRow=kind,
        points=np.c_[x,y,np.zeros(len(x))],lines=curves[:view+1] if not adapt else curves,axes=['x','y'],
        comparison=dict(title='LOO по ширине окна для пяти ядер',lines=comparison,bounds=[np.log10(.05),np.log10(4),0,.6],axes=['lg h','LOO, MSE'],cursor=np.log10(best[kind])),
        stepLimit=0 if adapt else 2,caption=caption)


@register('02.10',4,data=('Данные',0,['120 точек демо лекции','Компактный класс среди рассеянного']))
def compare_metric(rng,t,e,data):
    xy=[blobs(),compact()][data]
    x,y=xy[:,:2],xy[:,2].astype(int)
    d=cdist(x,x);np.fill_diagonal(d,np.inf)
    rows=[]
    ks=range(1,31)
    errs=[np.mean(winner(votes(d,y,k,0)[1])!=y) for k in ks]
    rows.append(('1NN',1,errs[0]))
    kb=int(np.argmin(errs))+1
    rows.append(('kNN',f'k = {kb}',min(errs)))
    werr=[np.mean(winner(votes(d,y,k,2)[1])!=y) for k in ks]
    rows.append(('Взвешенный kNN',f'k = {int(np.argmin(werr))+1}',min(werr)))
    hs=np.round(np.arange(.1,3.01,.1),2)
    perr=_parzen_loo(x,y,3,0,hs)
    rows.append(('Окно Парзена',f'h = {hs[np.argmin(perr)]:g}',perr.min()))
    aerr=_parzen_loo(x,y,3,1,[1])[0]
    rows.append(('Парзен, переменная ширина','до 4-го соседа',aerr))
    names=[r[0] for r in rows]
    t=min(t,len(rows)-1)

    def predict_grid(query):
        distances=cdist(query,x)
        if t<3:
            k=(1,kb,int(np.argmin(werr))+1)[t]
            return winner(votes(distances,y,k,2 if t==2 else 0)[1])
        width=(hs[np.argmin(perr)] if t==3
               else np.maximum(1e-9,np.partition(distances,3,axis=1)[:,3,None]))
        return winner(kernel(distances/width,3)@np.eye(2)[y])

    return scene('Сравнение метрических методов','Все методы используют одну формулу Γ_y(x)=Σ[yᵢ=y]w(i,x) и различаются весом. Фон показывает решение выделенного метода на всей выборке. Столбцы показывают ошибку LOO с исключением каждой проверяемой точки. Ничья считается ошибкой.',
        r'a(x)=\arg\max_y\sum_{i=1}^{n}[y_i=y]\,w(i,x)',
        {'Лучший метод':rows[int(np.argmin([r[2] for r in rows]))][0],'Ошибка лучшего':min(r[2] for r in rows)},
        ['Метод','Параметр','LOO'],rows,activeRow=t,bars=[(n,r[2]) for n,r in zip(names,rows)],activeBar=t,
        points=np.c_[x,y],classNames=['A','B'],axes=['Признак 1','Признак 2'],
        heat=field(predict_grid),
        caption=['Сравниваем методы',f'{rows[t][0]}: {rows[t][1]}, ошибка LOO {rows[t][2]:.4f}.'])
