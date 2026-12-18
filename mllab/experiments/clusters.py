import numpy as np
from scipy.spatial.distance import cdist
from scipy.cluster.hierarchy import linkage,dendrogram
from scipy.special import expit
from sklearn.datasets import make_moons
from sklearn.cluster import DBSCAN
from sklearn.metrics import adjusted_rand_score
from . import register,scene,curve,field,points,cloud

def dataset(rng,shape):
    seed=int(rng.integers(1,2**30))
    if shape:
        x,y=make_moons(n_samples=52,noise=.11,random_state=seed)
        return (x-[.5,.25])*1.9,y
    x,y,_=points(rng,{},n=26)
    return x,y

@register('07.01 07.02 07.05',12,True,k=('Число групп',2,2,5,1),shape=('Геометрия',1,['Облака','Луны']),labels=('Известных меток',0,0,16,1),start=('Старт',0,['Разнесённый','Близкие центры','Случайный']),compare=('Вторая схема',0,['Скрыта','Single с запретами']))
def lloyd(rng,t,e,k,shape,labels,start,compare):
    x,y=dataset(rng,shape)
    x,y,ids=points(rng,{j:v for j,v in e.items() if int(j)>=0},np.c_[x,y])
    k=min(len(x),k)
    marked=rng.permutation(len(y))[:labels]
    init=[np.linspace(0,len(y)-1,k).astype(int),cdist(x,x[:1])[:,0].argsort()[:k],rng.choice(len(y),k,replace=False)][start]
    mu=x[init].copy()
    for i in range(k):
        if e.get(str(-1-i)):mu[i]=e[str(-1-i)][:2]
    log=[]
    for i in range(t+1):
        dist=cdist(x,mu)
        z=dist.argmin(1)
        z[marked]=y[marked]
        objective=np.sum((x-mu[z])**2)
        log.append([i,objective,*np.bincount(z,minlength=k)])
        next_mu=mu.copy()
        for j in range(k):
            if (z==j).any():next_mu[j]=x[z==j].mean(0)
        stable=np.allclose(next_mu,mu,rtol=0,atol=1e-10)
        if i==t or (stable and not compare):break
        mu=next_mu
    p=cdist(x,x)
    same=z[:,None]==z
    mask=np.triu(np.ones_like(p,dtype=bool),1)
    avg=lambda b:p[b].mean() if b.any() else None
    secondary=None
    if compare:
        # Single linkage by increasing edge length, with incompatible labels vetoed.
        group=np.arange(len(x))
        tags=np.full(len(x),-1)
        tags[marked]=y[marked]
        left,right=np.triu_indices(len(x),1)
        joins=[]
        target=len(x)-k if t==12 else min(len(x)-k,4*t)
        for edge in np.argsort(p[left,right],kind='stable'):
            if len(joins)>=target:break
            a,b=left[edge],right[edge]
            i,j=group[a],group[b]
            if i==j or (tags[i]>=0 and tags[j]>=0 and tags[i]!=tags[j]):continue
            group[group==j]=i
            tags[i]=max(tags[i],tags[j])
            joins.append([x[a],x[b]])
        labels_single=np.unique(group,return_inverse=True)[1]
        secondary=dict(title=f'Single с запретами · групп {len(set(group))} · слияний {len(joins)}',
                       points=np.c_[x,labels_single],links=joins,assignment=labels_single,
                       emphasis=np.isin(np.arange(len(y)),marked).astype(int))
    return scene('Назначить точки и пересчитать центры','Цвет — номер группы. Буква в подсказке — эталонная метка. Фон показывает ближайший центр. Кресты — центры. Кольцами отмечены фиксированные ответы. Если группа пуста, её центр остаётся на месте. ARI вычисляется по полной исходной разметке только для анализа после шага.',
        rf'J=\sum_i\|x_i-\mu_{{z_i}}\|^2={objective:.3f}',
        {'SSE':objective,'Внутри':avg(mask&same),'Между':avg(mask&~same),'ARI':adjusted_rand_score(y,z)},
        ['Шаг','SSE',*[f'n{j+1}' for j in range(k)]],log,
        stepLimit=len(log)-1 if stable and not compare else 12,comparison=secondary,**cloud(x,z,ids,heat=field(lambda u:cdist(u,mu).argmin(1)),centers=mu,originalLabels=y,clusterMode=True,activeRow=t,emphasis=np.isin(np.arange(len(y)),marked).astype(int),links=list(zip(x,mu[z]))))


@register('07.03',51,eps=('Радиус ε',.65,.1,2,.05),m=('Минимум точек',4,2,12,1),shape=('Данные',1,['Облака','Луны']))
def db(rng,t,e,eps,m,shape):
    x,y=dataset(rng,shape)
    d=cdist(x,x)
    near=d<=eps
    model=DBSCAN(eps=eps,min_samples=m).fit(x)
    core=near.sum(1)>=m
    z=model.labels_
    theta=np.linspace(0,2*np.pi,80)
    status=np.where(core,'ядро',np.where(z<0,'шум','граница'))
    return scene('Плотность вокруг объекта','Радиус включает сам объект. Через ядра можно продолжать цепочку, через граничные точки — нет. Объектам шума присвоена метка −1.',
        rf'|N_\varepsilon(x_{{{t+1}}})|={near[t].sum()}',
        {'Статус':status[t],'Групп':len(set(z)-{-1}),'Шум':sum(z<0),'Ядер':sum(core)},
        ['№','Размер','Тип','Группа'],zip(np.arange(1,len(x)+1),near.sum(1),status,z),active=t,
        points=np.c_[x,z],links=[[x[t],q] for q in x[near[t]]],emphasis=core.astype(int),
        lines=[curve('ε',x[t,0]+eps*np.cos(theta),x[t,1]+eps*np.sin(theta))])


@register('07.04 X.13',9,kind=('Связь',2,['single','complete','average','centroid','ward']))
def hierarchy(rng,t,e,kind):
    x,y,_=points(rng,{},n=5)
    method=['single','complete','average','centroid','ward'][kind]
    z=linkage(x,method=method)
    d=dendrogram(z,no_plot=True)
    # Replay the linkage order, including inversions of centroid linkage.
    members={i:[i] for i in range(len(x))}
    for j,(a,b,_,_) in enumerate(z[:t]):
        members[j+len(x)]=members.pop(int(a))+members.pop(int(b))
    groups=np.zeros(len(x),int)
    for j,ids in enumerate(members.values()):groups[ids]=j
    u=list(members)
    # A horizontal cut must be strictly above every completed merge and
    # strictly below every pending merge. Inversions can make this impossible.
    low=max(z[:t,2],default=0.)
    high=min(z[t:,2],default=low+max(.04,.12*low))
    cut=.5*(low+high) if low<high else None
    def distance(i,j):
        if i==j:return 0.
        a,b=x[members[i]],x[members[j]]
        if kind<3:return [np.min,np.max,np.mean][kind](cdist(a,b))
        d=np.linalg.norm(a.mean(0)-b.mean(0))
        return d if kind==3 else d*np.sqrt(2*len(a)*len(b)/(len(a)+len(b)))
    current=[[distance(i,j) for j in u] for i in u]
    note='Цвет листьев совпадает с группами точек. Штрих показывает срез между слияниями.' if cut is not None else 'Высоты инвертированы или совпадают. Для этого шага горизонтальный срез невозможен. Цвета отражают порядок слияний.'
    return scene('Срез дендрограммы','Листья 0–9 соответствуют номерам объектов. Новые узлы нумеруются с 10. '+note,
        rf'k=10-{t}={len(u)}',{'Связь':method,'Срез':cut,'Высота':z[t-1,2] if t else 0,'Инверсии':sum(np.diff(z[:,2])<0)},
        ['Новый узел','Левый','Правый','Высота','Размер'],[[10+j,*r] for j,r in enumerate(z)],activeRow=t-1,points=np.c_[x,groups],labels=list(range(len(x))),matrix=cdist(x,x),
        matrixAxes=list(range(len(x))),matrixTitle='Расстояния между объектами',
        distances=dict(axes=u,values=current),
        dendro={'path':list(zip(d['icoord'],d['dcoord'])),'labels':d['leaves'],'groups':groups,'h':cut})


@register('07.06',10,mode=('Передача меток',0,['Self-training','Co-training','Co-learning']),thr=('Минимальный перевес',.3,0,1,.05),n=('Известно в начале',6,2,14,2),flip=('Ошибка разметки',0,['Нет','Одна']))
def pseudo(rng,t,e,mode,thr,n,flip):
    x,y=dataset(rng,1)
    seen=np.full(len(y),-1)
    for j in [0,1]:
        a=np.flatnonzero(y==j)[:n//2];seen[a]=j
    if flip:seen[np.flatnonzero(seen>=0)[0]]^=1
    original=seen>=0
    history=[]
    for i in range(t+1):
        known=seen>=0
        scores=[]
        for cols in [[0,1],[0],[1]]:
            w=np.exp(-cdist(x[:,cols],x[known][:,cols])**2/1.5)
            scores.append(w@(2*seen[known]-1)/w.sum(1))
        s=[scores[0],scores[1+(i%2)],np.mean(scores,0)][mode]
        candidates=np.flatnonzero((~known)&(abs(s)>thr))
        history.append([i,sum(known),sum(known&~original&(y!=seen)),len(candidates)])
        if t==i or not len(candidates):break
        take=candidates[np.argsort(-abs(s[candidates]))[:4]]
        seen[take]=(s[take]>0).astype(int)
    return scene('Уверенность и ошибки псевдоразметки','Серые точки пока без ответа. Учебная схема co-training чередует две проекции, co-learning усредняет три оценки. За шаг добавляется до четырёх объектов. Подлинные ответы используются только для диагностики.',
        rf'|\Gamma_B-\Gamma_A|>{thr}',{'Меченых':sum(known),'Ошибочных псевдометок':history[-1][2],'Кандидатов':len(candidates)},['Шаг','Известно','Ошибки','Кандидаты'],history,
        stepLimit=i if not len(candidates) else 10,classNames=['A','B'],points=np.c_[x,seen],emphasis=original.astype(int),activeRow=i)


@register('07.07 07.08',20,subgroup=('Группа XR',0,['Все','Только x ≥ 0','Только x < 0']),mode=('Цель',0,['TSVM','XR']),strength=('Сила ограничения',1,0,5,.1),target=('Ожидаемая доля B',.3,.05,.95,.05))
def semi(rng,t,e,mode,strength,target,subgroup):
    x=np.r_[rng.normal(-1.3,.43,12),rng.normal(1.2,.43,8)]
    mask=[np.ones(len(x),bool),x>=0,x<0][subgroup if mode else 0]
    if not mask.any():raise ValueError('Группа XR пуста')
    def parts(b):
        s=np.array([-2-b,2-b])
        u=x-b
        p=expit(u[mask]).mean()
        if mode:
            a=np.logaddexp(0,-s*[-1,1]).mean()
            penalty=-target*np.log(p)-(1-target)*np.log(1-p)
        else:
            a=np.maximum(0,1-s*[-1,1]).mean()
            penalty=np.maximum(0,1-abs(u)).mean()
        return [b,a,penalty,a+strength*penalty,p]
    rows=np.array([parts(b) for b in np.linspace(-2,2,21)])
    b=rows[t,0]
    return scene('Где провести границу?','Две размеченные точки −2 и +2. Перебираем сдвиг b оценки s = x − b. В режиме XR кольцами выделена группа для ограничения средней вероятности. Цвет точек показывает сторону порога.',
      rf'Q={rows[t,1]:.3f}+{strength}\cdot {rows[t,2]:.3f}',{'Порог':b,'Q':rows[t,3],'Лучший на сетке':rows[rows[:,3].argmin(),0],'Средняя P(B)':rows[t,4],'Правее порога':int(sum(x>b)),'Размер группы':int(mask.sum())},
      ['b','Метки','Штраф','Q','P(B)'],rows,activeRow=t,lines=[curve('Q(b)',rows[:,0],rows[:,3]),curve('Порог b',[b,b],[0,rows[:,3].max()])],focus=[b,rows[t,3]],points=np.c_[x,np.zeros(20),(x>b).astype(int)],emphasis=mask.astype(int) if mode else None)


@register('X.14',10,scale=('Разброс σ',.8,.15,2,.05))
def em(rng,t,e,scale):
    x=np.r_[rng.normal(-1,.6,25),rng.normal(1,.4,20)]
    mu=np.array([-2.,-.3])
    log=[]
    for i in range(t+1):
        p=np.exp(-.5*((x[:,None]-mu)/scale)**2)
        r=p/p.sum(1,keepdims=True)
        log.append([i,*mu,np.log(p.mean(1)/(np.sqrt(2*np.pi)*scale)).sum()])
        if i<t:mu=(r.T@x)/r.sum(0)
    return scene('Два колокола','Веса и дисперсии компонент фиксированы. Высота точки показывает ответственность второй компоненты.',r'\mu_k=\sum_i r_{ik}x_i/\sum_i r_{ik}',{'μ₁':mu[0],'μ₂':mu[1]},['Шаг','μ₁','μ₂','log L'],log,points=np.c_[x,r[:,1],r.argmax(1)],centers=np.c_[mu,[0,0]])


@register('X.15',50,radius=('Ширина соседства',1,.1,4,.1))
def som(rng,t,e,radius):
    x,y=dataset(rng,1)
    w=rng.normal(0,.3,(10,2))
    for j in range(t):
        k=np.linalg.norm(w-x[j],axis=1).argmin()
        w+=.45*np.exp(-.5*((np.arange(10)-k)/radius)**2)[:,None]*(x[j]-w)
    return scene('Цепочка прототипов','Победитель и соседи смещаются к текущей точке.',r'w_j\gets w_j+\eta h_{jc}(x-w_j)',{'Среднее расстояние':cdist(x,w).min(1).mean()},['№','x','y'],[[j,*v] for j,v in enumerate(w)],points=np.c_[x,y],active=t-1,centers=w,lines=[curve('Карта',*w.T)])
