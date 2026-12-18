import numpy as np
from scipy.spatial.distance import cdist
from . import register,scene,curve,field,cloud,points,require_binary

KERNELS=['Прямоугольное','Треугольное','Епанечникова','Квартическое','Гауссово']
def kernel(u,k):
    t=np.abs(u)
    if k==4: return np.exp(-.5*t**2)/np.sqrt(2*np.pi)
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
        **cloud(x,y,ids,focus=[0,0],stepLimit=len(x)-1,active=order[min(t,len(x)-1)],lines=[curve('ρ = 1',*v.T),curve('Сосед',*np.vstack(([0,0],x[order[min(t,len(x)-1)]])).T)]))


def votes(d,y,k,mode):
    order=np.argsort(d,axis=1,kind='stable')
    rank=order.argsort(axis=1)
    w=(rank<k).astype(float)
    if mode==1:
        w*=np.where((d==0).any(1,keepdims=True),d==0,1/np.maximum(d,1e-12))
    if mode==2:w*=.6**rank
    return w,w@np.eye(2)[y]


def winner(s):
    return np.where(np.isclose(s[:,0],s[:,1],rtol=1e-9,atol=0),-1,s.argmax(1))


@register('02.02',12,True,k=('Соседей k',3,1,12,1),mode=('Веса',0,['Равные','1 / расстояние','0,6 в степени ранга − 1']),u=('Запрос x',0,-3,3,.1),v=('Запрос y',0,-3,3,.1))
def knn(rng,t,e,k,mode,u,v):
    x,y,ids=points(rng,e,[[1,0,0],[0,2,1],[0,-3,1]])
    k=min(k,len(x))
    q=[u,v]
    dist=cdist([q],x)
    w,s=votes(dist,y,k,mode)
    a,b=s[0]
    idx=np.argsort(dist[0],kind='stable')
    count=min(k,t)
    contributions=w[0,idx[:count]]@np.eye(2)[y[idx[:count]]]
    partial_a,partial_b=contributions
    return scene('Кто определяет ответ?', 'Серая область ничьей не получает класс. При совпадении с запросом в режиме 1/d голосуют только совпавшие соседи. В начале связи скрыты. Шаги 1…k открывают их по рангу. Итог учитывает все k.',
        rf'\Gamma_A^{{({count})}}={partial_a:.3f},\quad\Gamma_B^{{({count})}}={partial_b:.3f}',
        {'Фактическое k':k,'Решение':{0:'A',1:'B',-1:'ничья'}[winner(s)[0]],'Перевес A':a-b,'Открыто A':partial_a,'Открыто B':partial_b},
        ['№','Класс','d','Ранг','Вес'],[(i+1,'AB'[j],r,l+1,z) for i,j,r,l,z in zip(ids,y,dist[0],idx.argsort(),w[0])],
        **cloud(x,y,ids,focus=q,stepLimit=k,bars=[('A · открыто',partial_a),('B · открыто',partial_b)],links=[[q,x[i]] for i in idx[:count]],active=idx[count-1] if count else -1,
            heat=field(lambda a:winner(votes(cdist(a,x),y,k,mode)[1]))))


@register('02.03',19,k=('Соседей',3,1,11,1),mode=('Разбиение',0,['LOO','5 блоков','Без исключения']))
def cv(rng,t,e,k,mode):
    x,y,_=points(rng,{},n=10)
    x[10]=x[0]+[.09,.06]  # similar measurements, opposite labels
    d=cdist(x,x)
    groups=np.arange(len(x))%(20 if mode==0 else 5)
    if mode!=2:d[groups[:,None]==groups[None,:]]=np.inf
    predictions=[votes(d,y,j,0)[1].argmax(1) for j in range(1,12)]
    pred=predictions[k-1]
    sel=np.argsort(d[t])[:k]
    return scene('Кто попал в обучение?', 'Крестом отмечен проверяемый объект. При равном числе голосов здесь выбирается A. Идентификаторы блоков начинаются с нуля.',
        rf'E={int((pred!=y).sum())}/20',{'Ошибок':sum(pred!=y),'Ошибка':np.mean(pred!=y),'Номер блока':int(groups[t]) if mode!=2 else 'нет'},
        ['№','Блок','Класс','Прогноз'],[(i+1,g if mode!=2 else '—','AB'[a],'AB'[b]) for i,(g,a,b) in enumerate(zip(groups,y,pred))],
        axes=['Признак 1','Признак 2'],classNames=['A','B'],points=np.c_[x,y],focus=x[t],links=[[x[t],x[i]] for i in sel],active=t,
        activeBar=k-1,bars=[(f'Ошибка · k = {j+1}',np.mean(a!=y)) for j,a in enumerate(predictions)])


@register('02.04',17,True,h=('Ширина h',1.8,.1,4,.1),kind=('Ядро',3,KERNELS),adapt=('Окно',0,['Фиксированное','До 4-го соседа']),u=('Запрос x',0,-3,3,.1),v=('Запрос y',0,-3,3,.1))
def parzen(rng,t,e,h,kind,adapt,u,v):
    x,y,ids=points(rng,e)
    def score(a):
        d=cdist(a,x)
        width=np.maximum(1e-9,np.sort(d)[:,min(3,len(x)-1),None]) if adapt else np.full((len(d),1),h)
        w=kernel(d/width,kind)
        if kind==4:
            logs=-.5*(d/width)**2
            w=np.exp(logs-logs.max(1,keepdims=True))
        return w@np.eye(2)[y],w,width
    q=[u,v]
    votes_,w,width=score([q])
    a,b=votes_[0]
    theta=np.linspace(0,2*np.pi,101)
    r=width[0,0]
    return scene('Вклад каждого соседа',('Гауссовы веса разделены на максимальный вес для этого запроса. Решение сохраняется. ' if kind==4 else '')+'Окружность отмечает h. У гауссова ядра есть влияние и за её пределами. Серые области показывают ничью или отсутствие голосов.',
        rf'\sum_i w_i={a+b:.4g},\quad h={r:.4g}',
        {'A':a,'B':b,'Решение':('веса ниже точности' if kind==4 else 'пустое окно') if a+b==0 else {0:'A',1:'B',-1:'ничья'}[winner(votes_)[0]]},
        ['№','Класс','d/h','Вес'],[(i+1,'AB'[j],d/r,z) for i,j,d,z in zip(ids,y,cdist([q],x)[0],w[0])],
        **cloud(x,y,ids,focus=q,stepLimit=len(x)-1,active=t%len(x),heat=field(lambda a:winner(score(a)[0])),
          lines=[curve('Ширина',u+r*np.cos(theta),v+r*np.sin(theta))] if r<6 else []))


@register('02.05 02.06',15, True, mode=('Алгоритм',0,['STOLP','Потенциалы']),sample=('Данные',0,['Две пары облаков','Случайная выборка']),h=('Радиус',1,.2,3,.1),delta=('Порог шума',-.7,-1,0,.05))
def stolp(rng,t,e,mode,h,delta,sample):
    base=None
    if not sample:
        # The two diagonal islands of each class cannot be covered by one prototype.
        centers=np.repeat([[-2,-1.7],[1.5,1.3],[-1.5,1.7],[1.9,-1.6]],6,axis=0)
        base=np.c_[centers+rng.normal(0,.35,(24,2)),np.repeat([0,1],12)]
    x,y,ids=points(rng,e,base,n=12)
    require_binary(y)
    K=kernel(cdist(x,x)/h,4)
    logs=-.5*(cdist(x,x)/h)**2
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
    return scene('Чей голос усиливаем?' if mode else 'Сколько объектов оставить?',
        ('Усиливаем точку с наименьшим неположительным отступом. Эталоны — точки с положительным весом.' if mode else 'Начинаем с точки с наибольшим отступом LOO в каждом классе.')+
        ' В формуле y = 0 для A и 1 для B. Текущий M — перевес своего класса с учётом весов. Отступ LOO вычислен без самой точки при единичных весах и поделён на сумму голосов.',
        rf'\Gamma_A-\Gamma_B=\sum_i \gamma_i(1-2y_i)K(d_i/{h})',
        {'Эталонов':np.count_nonzero(weights),'Ошибок и ничьих':np.sum((K@v)*sign<=0)},
        ['№','Отступ LOO','Вес','Текущий M'],[(i+1,m,w,b) for i,m,w,b in zip(ids,margins,weights,(K@v)*sign)],
        **cloud(x,y,ids,stepLimit=step,active=last,emphasis=weights,heat=field(lambda a:winner(kernel(cdist(a,x)/h,4)@(np.eye(2)[y]*weights[:,None])))))


@register('02.07 X.02',10,h=('Ширина h',.8,.1,3,.1),kind=('Ядро',4,KERNELS),k=('Соседей k',5,1,12,1),n=('Число точек',25,12,80,1))
def nw(rng,t,e,h,kind,k,n):
    x=rng.uniform(-3,3,80)[:n]
    y=np.sin(1.7*x)+rng.normal(0,.26,n)
    order=x.argsort()
    x,y=x[order],y[order]
    q=-3+t*.6
    u=np.r_[q,np.linspace(-3,3,121)]
    d=abs(u[:,None]-x)
    w=kernel(d/h,kind)
    # Stabilize Gaussian ratios even for tiny remote windows.
    if kind==4:
        logs=-.5*(d/h)**2
        w=np.exp(logs-logs.max(1,keepdims=True))
    total=w.sum(1)
    z=np.divide(w@y,total,out=np.full(len(u),np.nan),where=total>0)
    mean=y[d.argsort(1)[:,:k]].mean(1)
    return scene('Локальное среднее',('Для устойчивости гауссовы веса разделены на максимум в каждой точке. Отношение сохраняется. ' if kind==4 else '')+'Шаг меняет точку запроса. При нулевом знаменателе кривая прерывается. Нормированные веса при ненулевой сумме складываются в единицу.',
        rf'\hat y({q:.2f})=\frac{{{w[0]@y:.5g}}}{{{total[0]:.5g}}}\approx {z[0]:.5g}' if total[0] else r'\sum_i w_i=0',
        {'kNN':mean[0],'Надарая — Ватсон':z[0],'Сумма весов':total[0],'Ненулевых весов':np.count_nonzero(w[0])},
        ['x','y','Вес','Вклад в числитель','Вклад в прогноз'],zip(x,y,w[0],w[0]*y,w[0]*y/total[0] if total[0] else [None]*n),points=np.c_[x,y,np.zeros(n)],**({'focus':[q,z[0]]} if total[0] else {}),
        lines=[curve('Ядерная',u[1:],z[1:]),curve('kNN',u[1:],mean[1:])])
