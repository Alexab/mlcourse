"""Scenes of lecture 08 added by the rework: smooth losses, margins of AdaBoost,
stochastic ensembles, mixture of experts and the summary comparison."""
import re
import numpy as np
from functools import lru_cache
from scipy.special import expit
from sklearn.tree import DecisionTreeClassifier
from . import register,scene,curve,field
from .ensemble import Stump


def _ru(text):
    return re.sub(r'(?<=\d)\.(?=\d)',',',text)


LOSSES=[('E(M) = e^(−M) · AdaBoost',lambda m:np.exp(-m)),
        ('L(M) = log₂(1+e^(−M)) · LogitBoost',lambda m:np.log2(1+np.exp(-m))),
        ('Q(M) = (1−M)² · GentleBoost',lambda m:(1-m)**2),
        ('G(M) = exp(−cM(M+s)) · BrownBoost',lambda m:np.exp(-.25*m*(m+1.5))),
        ('S(M) = 2/(1+e^M) · сигмоидная',lambda m:2/(1+np.exp(m))),
        ('V(M) = (1−M)₊ · SVM',lambda m:np.maximum(0,1-m))]


@register('08.02',5,noise=('Отступ шумового объекта M',-2,-4,0,.25))
def boost_losses(rng,t,e,noise):
    m=np.linspace(-4,3,281)
    name,f=LOSSES[t]
    lines=[dict(curve('[M < 0]',m,(m<0).astype(float)),color=1)]+[dict(curve(n,m,np.clip(g(m),0,4.5)),color=0 if i==t else 2) for i,(n,g) in enumerate(LOSSES) if i==t]
    rows=[[n.split(' · ')[1],float(g(np.array(noise))),float(g(np.array(1.))),'да' if np.all(g(m)>=(m<0)-1e-12) else 'нет'] for n,g in LOSSES]
    return scene('Сравнение потерь по отступу','Пороговая функция [M < 0] считает ошибки. На рисунке значения выше 4,5 обрезаны. Точный штраф указан в таблице. Для G берём c = 0,25 и s = 1,5.',
        r'G(-2)=e^{-0.25}<1=[-2<0]' if t==3 else r'Q_T=\sum_i[M_i<0]\le\tilde Q_T=\sum_i\mathscr L(M_i)',
        {'Потеря':name.split(' · ')[1],'Штраф шумового объекта':float(f(np.array(noise))),'Штраф при M = 1':float(f(np.array(1.)))},
        ['Бустинг','Штраф при выбранном M','Штраф при M = 1','Оценка сверху'],rows,activeRow=t,
        lines=lines,markers=[[noise,min(4.5,float(f(np.array(noise))))]],bounds=[-4,3,0,4.6],axes=['Отступ M','Потеря'],
        caption=['Меняем потерю',_ru(f'{name}. При отступе {noise:g} штраф {float(f(np.array(noise))):.2f}. ')+('Экспонента сильно наказывает отрицательные отступы: бустинг «учится на шуме».' if t==0 else 'Не всякая гладкая потеря лежит выше пороговой.' if t==3 else 'Рост штрафа на шумовом объекте медленнее, чем у экспоненты.')])


def _margin_data(seed,n):
    r=np.random.default_rng(seed)
    x=r.uniform(-2,2,(n,2))
    y=np.where(x[:,0]**2+.6*x[:,1]**2+.3*x[:,0]*x[:,1]<1.6,1,-1)
    flip=r.random(n)<.03
    return x,np.where(flip,-y,y)


T_GRID=[1,2,5,10,20,50,100,200,500]


@lru_cache(None)
def _boost_path():
    x,y=_margin_data(1,200)
    u,v=_margin_data(2,2000)
    w=np.full(len(y),1/len(y))
    F=np.zeros(len(y));G=np.zeros(len(v));A=0.
    hist={}
    cand=[]   # precompute all stumps over the two features
    for j in range(2):
        vals=np.unique(x[:,j]);cuts=(vals[1:]+vals[:-1])/2
        for c in cuts:cand.append((j,c))
    H=np.array([np.where(x[:,j]>c,1,-1) for j,c in cand])
    HU=np.array([np.where(u[:,j]>c,1,-1) for j,c in cand])
    models=[]
    for t in range(1,T_GRID[-1]+1):
        err=(H!=y)@w
        k=np.argmin(np.minimum(err,1-err));s=1 if err[k]<=.5 else -1
        N=min(err[k],1-err[k])
        n=1/len(y)
        alpha=.5*np.log((1-N+n)/(N+n))   # smoothed for N = 0 (slide 14)
        h=s*H[k];F+=alpha*h;G+=alpha*s*HU[k];A+=alpha
        models.append((alpha,s,cand[k]))
        w=w*np.exp(-alpha*y*h);w/=w.sum()
        if t in T_GRID:hist[t]=(np.mean(y*F<=0),np.mean(v*G<=0),np.sort(y*F/A),list(models))
    return x,y,hist


@register('08.04',8,theta=('Запас θ',.05,0,.3,.01))
def boost_margins(rng,t,e,theta):
    x,y,hist=_boost_path()
    T=T_GRID[t]
    tr,te,marg,models=hist[T]
    nu=np.mean(marg<=theta)
    def classify(z):
        g=sum(a*s*np.where(z[:,j]>c,1,-1) for a,s,(j,c) in models)
        return (g>0).astype(int)
    q=np.linspace(0,1,len(marg))
    lines=[]
    rows=[[TT,hist[TT][0],hist[TT][1],np.mean(hist[TT][2]<=theta)] for TT in T_GRID]
    first=hist[T_GRID[0]][2]
    return scene('Ошибки обучения и контроля по шагам бустинга','AdaBoost над пнями, 200 обучающих объектов, 3 % меток инвертированы. Контроль — 2000 новых объектов. Шаг — число пней T.',
        r'P[ya(x)<0]\le\nu_\theta+C\sqrt{\frac{\ln|B|\ln\ell}{\ell\theta^2}+\frac1\ell\ln\frac1\eta}',
        {'T':T,'Ошибка на обучении':tr,'Ошибка на контроле':te,'ν_θ':nu,'Минимальный отступ':marg[0]},
        ['T','Обучение','Контроль','ν_θ'],rows,activeRow=t,
        points=np.c_[x,(y>0).astype(int)],heat=field(classify,(-2,2,-2,2)),bounds=[-2,2,-2,2],
        comparison=dict(title='Распределение нормированных отступов: доля объектов с отступом не больше m',axes=['m','Доля'],cursor=theta,
                        lines=[curve('T = 1',first,q),curve(f'T = {T}',marg,q)]),
        caption=['Наращиваем композицию',_ru(f'T = {T}: ошибка на обучении {tr:.3f}, на контроле {te:.3f}. ')+('Кривая отступов сдвигается вправо: бустинг раздвигает классы.' if T>=20 else 'Композиция ещё короткая.')])


def _bag_data():
    from sklearn.datasets import make_classification
    x,y=make_classification(600,n_features=12,n_informative=2,n_redundant=0,n_repeated=0,n_clusters_per_class=2,flip_y=.05,class_sep=.9,random_state=4)
    return x[:150],y[:150],x[150:],y[150:]


BAG_T=[1,2,5,10,20,50,100]
BAG_METHODS=['Одно дерево','Бэггинг','RSM','Случайный лес']


@lru_cache(None)
def _bag_runs(eps1,eps2):
    x,y,u,v=_bag_data()
    r=np.random.default_rng(0)
    out={}
    for m in range(4):
        votes=np.zeros(len(v));kept=0;curve_=[]
        for t in range(1,BAG_T[-1]+1):
            rows=r.integers(0,len(x),len(x)) if m in (1,3) else np.arange(len(x))
            cols=np.sort(r.choice(12,6,replace=False)) if m==2 else np.arange(12)
            tree=DecisionTreeClassifier(max_features='sqrt' if m==3 else None,random_state=int(r.integers(1e9))).fit(x[rows][:,cols],y[rows])
            oob=np.setdiff1d(np.arange(len(x)),rows)
            e1=1-tree.score(x[rows][:,cols],y[rows])
            e2=1-tree.score(x[oob][:,cols],y[oob]) if len(oob) else 0
            if m==0 or (e1<=eps1 and e2<=eps2) or kept==0:
                votes+=2*tree.predict(u[:,cols])-1;kept+=1
            if t in BAG_T:curve_.append((t,np.mean((votes>0)!=v),kept))
            if m==0:
                curve_=[(TT,np.mean((votes>0)!=v),1) for TT in BAG_T];break
        out[m]=curve_
    return out


@register('08.08',6,method=('Метод',3,BAG_METHODS),eps2=('Порог ε₂ на out-of-bag',1,.2,1,.05))
def bag_compare(rng,t,e,method,eps2):
    runs=_bag_runs(1.,round(eps2,2))
    T=BAG_T[t]
    x,y,u,v=_bag_data()
    rows=[[BAG_METHODS[m],*[c[1] for c in runs[m]]] for m in range(4)]
    err,kept=runs[method][t][1],runs[method][t][2]
    return scene('Бэггинг, RSM и случайный лес','150 обучающих объектов, 12 признаков, из них 2 информативных, 5 % меток шумовые. Контроль — 450 объектов. Шаг — число деревьев T.',
        r'a(x)=\mathrm{sign}\sum_{t=1}^Tb_t(x),\qquad b_t=\mu(\mathscr G_t,U_t)',
        {'Метод':BAG_METHODS[method],'T':T,'Включено деревьев':kept,'Ошибка на контроле':err},
        ['Метод',*[f'T = {TT}' for TT in BAG_T]],rows,activeRow=method,
        comparison=None,bars=[(BAG_METHODS[m],runs[m][t][1]) for m in range(4)],barScale=.5,activeBar=method,
        lines=[curve(BAG_METHODS[m],np.log10(BAG_T),[c[1] for c in runs[m]]) for m in range(4)],bounds=[0,2,0,.5],axes=['lg T','Ошибка на контроле'],
        caption=['Наращиваем композицию',_ru(f'{BAG_METHODS[method]}, T = {T}: ошибка {err:.3f}. ')+('Одно дерево не меняется с T.' if method==0 else 'Голосование уменьшает разброс глубоких деревьев.')])


def _regimes():
    r=np.random.default_rng(3)
    x=np.sort(r.uniform(0,10,80))
    y=np.where(x<4,2.5*(1-np.exp(-x/1.2))*1.0+.2*x,3.4-.05*(x-4))+r.normal(0,.15,len(x))
    return x,y


ME_STEPS=[0,1,2,3,5,8,12,20]


@lru_cache(None)
def _me_path():
    x,y=_regimes()
    X=np.c_[np.ones_like(x),x]
    W=np.array([[0.,1.],[2.,0.]])   # two linear experts
    gam=np.array([0.,0.])           # gate g_1 = σ(γ0 + γ1·x)
    s2=1.
    path=[]
    for it in range(ME_STEPS[-1]+1):
        g1=expit(gam[0]+gam[1]*x);G=np.c_[g1,1-g1]
        B=X@W.T
        lik=G*np.exp(-(B-y[:,None])**2/(2*s2))
        R=lik/lik.sum(1,keepdims=True)
        pred=(G*B).sum(1)
        path.append((W.copy(),gam.copy(),G,R,np.mean((pred-y)**2)))
        # M-step: weighted least squares for each expert
        for k in range(2):
            Wk=R[:,k]
            W[k]=np.linalg.solve(X.T@(X*Wk[:,None])+1e-6*np.eye(2),X.T@(Wk*y))
        # gate: a few Newton steps of logistic regression on the responsibilities
        Z=np.c_[np.ones_like(x),(x-5)/3]
        g=np.array([gam[0]+gam[1]*5,gam[1]*3])
        for _ in range(5):
            p=expit(Z@g);H=Z.T@(Z*(p*(1-p))[:,None])+1e-3*np.eye(2)
            g-=np.linalg.solve(H,Z.T@(p-R[:,0]))
        gam=np.array([g[0]-g[1]*5/3,g[1]/3])
        s2=max(.02,float(np.sum(R*(X@W.T-y[:,None])**2)/len(x)))
    return x,y,path


@register('08.09',7)
def mixture_steps(rng,t,e):
    x,y,path=_me_path()
    it=ME_STEPS[t]
    W,gam,G,R,mse=path[it]
    u=np.linspace(0,10,201)
    gu=expit(gam[0]+gam[1]*u)
    b1,b2=W[0,0]+W[0,1]*u,W[1,0]+W[1,1]*u
    return scene('Смесь двух экспертов','80 измерений: переходный процесс и установившийся режим. Два линейных эксперта и функция компетентности g(x). Шаг — номер итерации: Е-шаг вычисляет ответственности, М-шаг обновляет обе прямые и g. На графике g умножена на 4.',
        r'a(x)=g(x)b_1(x)+(1-g(x))b_2(x),\qquad g(x)=\sigma(\gamma_0+\gamma_1x)',
        {'Итерация':it,'MSE смеси':mse,'Граница компетентности x':-gam[0]/gam[1] if abs(gam[1])>1e-9 else None},
        ['Эксперт','Сдвиг','Наклон','Доля ответственности'],[[k+1,*W[k],R[:,k].mean()] for k in range(2)],
        points=np.c_[x,y,(R[:,1]>.5).astype(int)],bounds=[0,10,-.5,4.5],axes=['Время x','Показание y'],
        lines=[curve('Эксперт 1',u,b1),curve('Эксперт 2',u,b2),curve('Смесь',u,gu*b1+(1-gu)*b2),curve('g(x) × 4',u,4*gu)],
        caption=['Чередуем шаги',_ru(f'Итерация {it}: MSE {mse:.3f}. ')+('Старт: компетентность одинакова.' if it==0 else 'Эксперты делят ось: каждый отвечает за свой режим.' if it>=5 else 'Ответственность объектов перераспределяется.')])


# The table in 08.10 uses a fixed sample, estimators and five equal folds.
# Cache correct counts, not rounded scores. tests/test_ensemble_summary.py
# independently recomputes them. Other releases use live cross-validation.
_FOLD_HITS = (
    (53, 55, 56, 52, 52),
    (52, 56, 55, 56, 50),
    (53, 57, 55, 56, 50),
    (52, 55, 55, 53, 51),
    (52, 56, 56, 53, 52),
)


@lru_cache(None)
def _summary():
    import sklearn
    from sklearn.ensemble import AdaBoostClassifier,GradientBoostingClassifier,BaggingClassifier,RandomForestClassifier
    from sklearn.datasets import make_moons
    from sklearn.model_selection import cross_val_score
    x,y=make_moons(300,noise=.3,random_state=1)
    models=[('Одно дерево',DecisionTreeClassifier(random_state=0)),
            ('AdaBoost над пнями',AdaBoostClassifier(DecisionTreeClassifier(max_depth=1),n_estimators=100,random_state=0)),
            ('Градиентный бустинг',GradientBoostingClassifier(n_estimators=100,max_depth=2,random_state=0)),
            ('Бэггинг деревьев',BaggingClassifier(DecisionTreeClassifier(),n_estimators=100,random_state=0)),
            ('Случайный лес',RandomForestClassifier(100,random_state=0))]
    out=[]
    for i,(name,m) in enumerate(models):
        scores=(np.array(_FOLD_HITS[i])/60 if sklearn.__version__=='1.7.2'
                else cross_val_score(m,x,y,cv=5))
        out.append((name,scores.mean(),m))
    return x,y,out


@lru_cache(maxsize=5)
def _summary_model(t):
    from sklearn.base import clone
    x,y,out=_summary()
    return clone(out[t][2]).fit(x,y)


@register('08.10',4)
def ensemble_summary(rng,t,e):
    x,y,out=_summary()
    name,acc,_=out[t]
    m=_summary_model(t)
    what=['—','Смещение и разброс','Смещение и разброс','Разброс','Разброс и корреляцию']
    how=['—','Последовательное исправление ошибок','Последовательное исправление ошибок','Случайные подвыборки','Случайные подвыборки и признаки']
    rows=[[n,h,w,a] for (n,a,_),h,w in zip(out,how,what)]
    return scene('Композиции на одних данных','300 объектов «две луны» с шумом. Доля верных ответов — на пятикратном скользящем контроле. Шаг меняет метод.',
        r'a(x)=C\big(F(b_1(x),\dots,b_T(x))\big)',
        {'Метод':name,'Доля верных (CV)':acc},
        ['Метод','Способ сделать b_t различными','Что уменьшает','Доля верных (CV)'],rows,activeRow=t,
        points=np.c_[x,y],heat=field(m.predict,(-2,3,-1.6,2.1)),bounds=[-2,3,-1.6,2.1],
        caption=['Меняем метод',_ru(f'{name}: доля верных {acc:.3f}.')])
