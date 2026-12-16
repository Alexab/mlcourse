import numpy as np
from scipy.spatial.distance import cdist
from scipy.cluster.hierarchy import linkage,cut_tree,dendrogram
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

@register('07.01 07.02 07.05',12,True,k=('Число групп',2,2,5,1),shape=('Геометрия',1,['Облака','Луны']),labels=('Известных меток',0,0,16,1),start=('Старт',0,['Разнесённый','Близкие центры','Случайный']))
def lloyd(rng,t,e,k,shape,labels,start):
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
        if i<t:
            for j in range(k):
                if (z==j).any():mu[j]=x[z==j].mean(0)
    p=cdist(x,x)
    same=z[:,None]==z
    mask=np.triu(np.ones_like(p,dtype=bool),1)
    avg=lambda b:p[b].mean() if b.any() else None
    return scene('Назначить точки и пересчитать центры','Кресты — центры. Кольцами отмечены фиксированные ответы. Если группа пуста, её центр остаётся на месте. ARI вычисляется по полной исходной разметке только для анализа после шага.',
        rf'J=\sum_i\|x_i-\mu_{{z_i}}\|^2={objective:.3f}',
        {'SSE':objective,'Внутри':avg(mask&same),'Между':avg(mask&~same),'ARI':adjusted_rand_score(y,z)},
        ['Шаг','SSE',*[f'n{j+1}' for j in range(k)]],log,
        **cloud(x,z,ids,heat=field(lambda u:cdist(u,mu).argmin(1)),centers=mu,originalLabels=y,clusterMode=True,activeRow=t,emphasis=np.isin(np.arange(len(y)),marked).astype(int),links=list(zip(x,mu[z]))))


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
    u=np.array([i for i in members])
    return scene('Срез дендрограммы','Номера листьев начинаются с 0. Новые узлы имеют номера 10, 11 и далее. Матрица содержит исходные попарные расстояния. Ветвь проходит через высоту объединения.',
        rf'k=10-{t}={len(u)}',{'Связь':method,'Высота':z[t-1,2] if t else 0,'Инверсии':sum(np.diff(z[:,2])<0)},
        ['Новый узел','Левый','Правый','Высота','Размер'],[[10+j,*r] for j,r in enumerate(z)],active=t-1,points=np.c_[x,groups],matrix=cdist(x,x),
        dendro={'path':list(zip(d['icoord'],d['dcoord'])),'labels':d['leaves'],'h':z[t-1,2] if t else 0})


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
        points=np.c_[x,seen],emphasis=original.astype(int),active=i)


@register('07.07',20,mode=('Цель',0,['TSVM','XR']),strength=('Сила ограничения',1,0,5,.1),target=('Ожидаемая доля B',.3,.05,.95,.05))
def semi(rng,t,e,mode,strength,target):
    x=np.r_[rng.normal(-1.3,.43,12),rng.normal(1.2,.43,8)]
    def parts(b):
        s=np.array([-2-b,2-b])
        u=x-b
        p=expit(u).mean()
        if mode:
            a=np.logaddexp(0,-s*[-1,1]).mean()
            penalty=-target*np.log(p)-(1-target)*np.log(1-p)
        else:
            a=np.maximum(0,1-s*[-1,1]).mean()
            penalty=np.maximum(0,1-abs(u)).mean()
        return [b,a,penalty,a+strength*penalty,p]
    rows=np.array([parts(b) for b in np.linspace(-2,2,21)])
    b=rows[t,0]
    return scene('Где провести границу?','Две размеченные точки −2 и +2. Перебираем сдвиг b оценки s = x − b. Для XR одна группа включает все неразмеченные наблюдения. Штраф — перекрёстная энтропия целевой и прогнозной долей.',
      rf'Q={rows[t,1]:.3f}+{strength}\cdot {rows[t,2]:.3f}',{'Порог':b,'Q':rows[t,3],'Лучший на сетке':rows[rows[:,3].argmin(),0],'Средняя P(B)':rows[t,4]},
      ['b','Метки','Штраф','Q','P(B)'],rows,active=t,lines=[curve('Q',rows[:,0],rows[:,3])],focus=[b,rows[t,3]],points=np.c_[x,np.zeros(20),np.full(20,-1)])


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
    return scene('Цепочка прототипов','Победитель и соседи смещаются к текущей точке.',r'w_j\gets w_j+\eta h_{jc}(x-w_j)',{'Среднее расстояние':cdist(x,w).min(1).mean()},['№','x','y'],[[j,*v] for j,v in enumerate(w)],points=np.c_[x,y],centers=w,lines=[curve('Карта',*w.T)])
