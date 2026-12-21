import re
import numpy as np
from sklearn.svm import SVC, SVR
from scipy.special import expit
from . import register,scene,curve,field,cloud,points,require_binary

def _line_handles(w,b,span=2.7):
    norm=np.linalg.norm(w)
    if norm<=1e-8:return None
    n=w/norm; d=np.array([-n[1],n[0]])
    mid=-b*w/norm**2
    lo,hi=-span*1.5,span*1.5
    for c,u in zip(mid,d):
        if abs(u)>1e-9:
            t1,t2=(-span-c)/u,(span-c)/u
            lo=max(lo,min(t1,t2));hi=min(hi,max(t1,t2))
    if lo>=hi:lo,hi=-2.,2.
    p1=mid+(lo+.1*(hi-lo))*d; p2=mid+(hi-.1*(hi-lo))*d
    return dict(p1=[float(p1[0]),float(p1[1])],p2=[float(p2[0]),float(p2[1])],kind='normal_bias',params=['angle','bias'],activate={'line':1})


def _svm_core(rng,t,e,C,outlier,line,angle,bias):
    xx=rng.uniform(-2.5,2.5,(12,2))
    yy=np.arange(12)%2
    xx[:,0]=(2*yy-1)*(.65+.8*abs(xx[:,0]))
    xx[1]=[outlier,0]
    x,y,ids=points(rng,e,np.c_[xx,yy])
    require_binary(y)
    m=SVC(kernel='linear',C=C,tol=1e-8).fit(x,y)
    alpha=np.zeros(len(y))
    alpha[m.support_]=abs(m.dual_coef_[0])
    w=m.coef_[0]; b=m.intercept_[0]
    if line:
        w=np.array([np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))])
        b=bias
    margins=(2*y-1)*(x@w+b)
    slacks=np.maximum(0,1-margins)
    norm=np.linalg.norm(w)
    i=t%len(y)
    lines=[]
    if norm>1e-8:
        for j in [0,-1,1]:
            mid=(j-b)*w/norm**2
            direction=np.array([-w[1],w[0]])*7/norm
            lines.append(curve(f's = {j}',*np.vstack([mid-direction,mid+direction]).T))
    return x,y,ids,m,alpha,w,b,margins,slacks,norm,i,lines,_line_handles(w,b)


@register('04.01',11,True,C=('Штраф C',1,.05,12,.05),line=('Прямая',0,['Оптимум','Своя']),outlier=('Положение выброса',2,-3,3,.1),angle=('Наклон нормали, °',0,-90,90,1),bias=('Сдвиг',0,-2,2,.1))
def svm_band(rng,t,e,C,line,outlier,angle,bias):
    x,y,ids,m,alpha,w,b,margins,slacks,norm,i,lines,handles=_svm_core(rng,t,e,C,outlier,line,angle,bias)
    width=2/norm if norm>1e-8 else None
    return scene('Ширина разделяющей полосы',
        'Синее кольцо отмечает выбранную точку. Отступ M меньше единицы означает нарушение ξ = 1 − M. Перетаскивайте маркеры на прямой, чтобы самостоятельно построить самую широкую полосу (в режиме «Своя» длина нормали равна 1).',
        rf'J=\tfrac12\cdot {norm:.3f}^2+{C}\cdot {slacks.sum():.3f}',
        {'Ширина':width,'Функционал':.5*norm**2+C*slacks.sum(),'M':margins[i],'ξ':slacks[i]},
        ['№','M','ξ','Cξ'],[(j+1,r,z,C*z) for j,r,z in zip(ids,margins,slacks)],
        **cloud(x,y,ids,stepLimit=len(y)-1,heat=field(lambda u:(u@w+b>=0).astype(int)),active=i,dotParam='__t__',
                emphasis=slacks,lines=lines,lineHandles=handles),
        caption=['Строим полосу',f'Точка {ids[i]+1}: отступ M = {margins[i]:.2f}, нарушение ξ = {slacks[i]:.2f}. Ширина полосы {width:.2f}.' if width else 'Нулевая нормаль.'])


@register('04.03 X.05',11,True,C=('Штраф C',1,.05,12,.05),outlier=('Положение выброса',2,-3,3,.1),line=('Прямая',0,['Оптимум','Своя']),angle=('Наклон нормали, °',0,-90,90,1),bias=('Сдвиг',0,-2,2,.1))
def svm(rng,t,e,C,outlier,line,angle,bias):
    x,y,ids,m,alpha,w,b,margins,slacks,norm,i,lines,handles=_svm_core(rng,t,e,C,outlier,line,angle,bias)
    return scene('Геометрия условий ККТ','Нажмите на любую точку на графике, чтобы проверить условия ККТ. Режим «Своя» использует нормаль единичной длины; коэффициенты α относятся только к оптимуму. Ненулевые α отмечены кольцами.',
        rf'J=\tfrac12\cdot {norm:.3f}^2+{C}\cdot {slacks.sum():.3f}',
        {'Ширина':2/norm if norm>1e-8 else None,'Функционал':.5*norm**2+C*slacks.sum(),'Опорных':len(m.support_) if not line else None,
         'Σαy':alpha@(2*y-1) if not line else None,'Двойственная цель':alpha.sum()-.5*norm**2 if not line else None,'M':margins[i],'ξ':slacks[i],'α':alpha[i] if not line else None},
        ['№','M','ξ','Cξ','α','α(M−1+ξ)','(C−α)ξ','y'],
        [(j+1,r,z,C*z,None if line else a,None if line else a*(r-1+z),None if line else (C-a)*z,sign) for j,r,z,a,sign in zip(ids,margins,slacks,alpha,2*y-1)],
        **cloud(x,y,ids,stepLimit=len(y)-1,heat=field(lambda u:(u@w+b>=0).astype(int)),active=i,dotParam='__t__',
                emphasis=alpha if not line else np.zeros(len(x)),lines=lines,lineHandles=handles))


@register('04.04',7,True,kind=('Ядро',1,['Линейное','Квадратичное','RBF','Полиномиальное']),C=('Штраф C',2,.1,10,.1),gamma=('γ',.5,.1,3,.1),degree=('Степень',3,2,5,1))
def quadratic(rng,t,e,kind,C,gamma,degree):
    from sklearn.metrics.pairwise import pairwise_kernels
    x,y,ids=points(rng,e,[[a,b,int(a*b>0)] for a in [-2,-1,1,2] for b in [-1,1]])
    require_binary(y)
    kernel=['linear','poly','rbf','poly'][kind]
    kw=dict(gamma=1. if kind==1 else gamma,coef0=0. if kind==1 else 1.,degree=2 if kind==1 else degree)
    m=SVC(kernel=kernel,C=C,**kw).fit(x,y)
    g=pairwise_kernels(x,metric=kernel,filter_params=True,**kw)
    f=np.c_[x[:,0]**2,np.sqrt(2)*x[:,0]*x[:,1],x[:,1]**2]
    i=t%len(y)
    a=np.zeros(len(y));a[m.support_]=m.dual_coef_[0]
    # The matrix uses the same editable observations, not the display grid.
    extra=[]
    if kind==2:
        from sklearn.model_selection import StratifiedKFold
        folds=min(3,int(np.bincount(y).min()))
        if folds>=2:
            boxes=list(StratifiedKFold(folds,shuffle=True,random_state=42).split(x,y))
            grid=[[np.mean([SVC(C=c,gamma=h).fit(x[tr],y[tr]).score(x[va],y[va])
                    for tr,va in boxes]) for h in (.1,.5,1,3)] for c in (.1,1,3,10)]
            extra=[['Средняя доля верных · C по строкам 0,1 / 1 / 3 / 10 и γ по столбцам 0,1 / 0,5 / 1 / 3',grid]]
    return scene('Скалярные произведения','Для однородного квадратичного ядра три столбца φ образуют явное отображение. В остальных режимах они служат для сравнения. Под полем точек показана матрица Грама для первых 12 точек или всей выборки, если она меньше.',
          r'f_i=\sum_j\alpha_j y_jK_{ij}+b',{'Опорных':len(m.support_),'b':m.intercept_[0],'f':g[i]@a+m.intercept_[0],'Макс. |K−ΦΦᵀ|':abs(g-f@f.T).max()},
          ['№','x²','√2 xy','y²','αy','Вклад в f'],[(j+1,*v,z,z*k) for j,v,z,k in zip(ids,f,a,g[i])],
          **cloud(x,y,ids,stepLimit=len(y)-1,heat=field(m.predict),matrix=g[:12,:12],matrixBox=[i,0,1,12],matrixAxes=[j+1 for j in ids[:12]],matrices=extra,active=i,dotParam='__t__',emphasis=abs(a)))


def _elastic_svm(x,y,c,iterations=3000):
    """FISTA for ‖w‖₁ + ½‖w‖² + C Σ (1 − M)²₊ with a free intercept."""
    X=np.c_[x,np.ones(len(x))]
    step=1/(2*c*np.linalg.norm(X,2)**2+1)
    w=np.zeros(X.shape[1]);z=w.copy();k=1.
    for _ in range(iterations):
        slack=np.maximum(0,1-y*(X@z))
        grad=-2*c*X.T@(y*slack);grad[:-1]+=z[:-1]
        v=z-step*grad
        new=v.copy();new[:-1]=np.sign(v[:-1])*np.maximum(abs(v[:-1])-step,0)
        k2=(1+np.sqrt(1+4*k*k))/2
        z=new+(k-1)/k2*(new-w);w=new;k=k2
    return w[:-1]


from functools import lru_cache


@lru_cache(maxsize=None)
def _paths(penalty):
    from sklearn.datasets import make_classification
    from sklearn.svm import LinearSVC
    x,y=make_classification(250,n_features=15,n_informative=4,n_redundant=2,random_state=0,shuffle=False)
    x=(x-x.mean(0))/x.std(0)
    grid=10**np.linspace(-3,1,9)
    out=[]
    for c in grid:
        if penalty<2:
            m=LinearSVC(penalty=['l2','l1'][penalty],C=c,dual=False,max_iter=20000).fit(x,y)
        else:
            out.append(_elastic_svm(x,2*y-1,c));continue
        out.append(m.coef_[0])
    return grid,np.array(out)


PENALTIES=['L2','L1 (LASSO)','Elastic Net']


@register('04.07',8,mu=('Порог склейки μ',1,.1,3,.1),view=('Вид',0,['Два одинаковых признака','Пути весов']),penalty=('Регуляризатор',1,PENALTIES))
def allocation(rng,t,e,mu,view,penalty):
    if view:
        grid,W=_paths(penalty)
        lg=np.log10(grid);w=W[t]
        names=['информативный']*4+['избыточный']*2+['шумовой']*9
        nz=np.abs(W)>1e-6
        return scene('Пути весов','250 объектов, 15 признаков: первые 4 информативные, 5–6 — их линейные комбинации, остальные — шум (демо 04). По оси — lg C; C обратно пропорционально штрафу μ.',
            rf'C={grid[t]:.3g},\quad \#\{{j: w_j\ne0\}}={int(nz[t].sum())}',
            {'C':grid[t],'Ненулевых весов':int(nz[t].sum()),'Ненулевых шумовых':int(nz[t,6:].sum()),'Норма L1':float(abs(w).sum())},
            ['Признак','Тип','Вес'],[(j+1,names[j],w[j]) for j in range(15)],
            comparison=dict(title='Веса признаков от lg C',axes=['lg C','w'],cursor=lg[t],cursorParam={'param':'__t__','values':[float(v) for v in lg]},lines=[dict(curve(f'{j+1} · {names[j]}',lg,W[:,j]),color=2+min(j,6)) for j in range(15)]),
            lines=[dict(curve(f'{j+1}',lg,W[:,j]),color=2+min(j,6)) for j in range(15)],axes=['lg C','w'],cursor=lg[t],cursorParam={'param':'__t__','values':[float(v) for v in lg]},
            caption=['Ослабляем штраф',_ru(f'C = {grid[t]:.3g}: ненулевых весов {int(nz[t].sum())} из 15, из них шумовых {int(nz[t,6:].sum())}. '+('L2 не обнуляет веса: все растут одновременно.' if penalty==0 else 'L1 включает признаки по одному.' if penalty==1 else 'Elastic Net включает коррелированные признаки группами.'))])
    grid=np.linspace(0,2,9)
    w=grid[t]
    smooth=np.linspace(0,2,161)
    z=np.linspace(-3,3,241)
    sfm=np.where(abs(z)<=mu,2*mu*abs(z),z*z+mu*mu)
    comparison=dict(title='Штраф за одну координату w',axes=['Вес','Штраф'],cursor=w,cursorParam={'param':'__t__','values':[float(v) for v in grid]},lines=[
        curve('L1',z,abs(z)),curve('L2²',z,z*z),curve('SFM',z,sfm),
        curve('RFM со сдвигом',z,np.log1p(mu*z*z))])
    return scene('Два одинаковых признака','На верхнем графике суммируем штрафы за два веса. Внизу виден вклад только первого веса. Порог μ меняет только нижние кривые SFM и RFM. SFM записан как на слайде: 2μ|w| у нуля и μ² + w² дальше.',
        rf'w_1={w:g},\quad w_2=2-{w:g}={2-w:g},\quad w_1^2+w_2^2={w*w+(2-w)**2:g}',
        {'Первый вес':w,'Второй вес':2-w,'L1':2,'L2²':w*w+(2-w)**2},
        ['w₁','w₂','L1','L2²'],[(x,2-x,2,x*x+(2-x)**2) for x in grid],
        activeRow=t,cursor=w,cursorParam={'param':'__t__','values':[float(v) for v in grid]},axes=['Первый вес','Суммарный штраф'],
        lines=[curve('L1',grid,np.full_like(grid,2)),curve('L2²',smooth,smooth**2+(2-smooth)**2)],
        markers=[[w,2],[w,w*w+(2-w)**2]],comparison=comparison)


@register('04.08',14,True,h=('Окно сравнения',.5,.1,2,.1),epsilon=('Полуширина ε',.25,0,1,.05),C=('Штраф C',2,.1,10,.1),gamma=('γ',.7,.1,3,.1))
def svr(rng,t,e,epsilon,C,gamma,h):
    x=np.linspace(-3,3,15)
    y=np.sin(1.7*x)+rng.normal(0,.3,len(x))
    xys,_,ids=points(rng,e,np.c_[x,y,np.zeros(len(y))])
    x,y=xys.T
    t=t%len(y)
    m=SVR(C=C,epsilon=epsilon,gamma=gamma,tol=1e-8).fit(x[:,None],y)
    u=np.linspace(-3,3,121)
    d=((x-u[:,None])/h)**2
    weights=np.exp(-.5*(d-d.min(axis=1,keepdims=True)))
    nw=weights@y/weights.sum(1)
    z=m.predict(u[:,None]);r=y-m.predict(x[:,None])
    loss=np.maximum(0,abs(r)-epsilon)
    return scene('Коридор допустимой ошибки','На границе трубки потеря равна нулю, но объект может оставаться опорным.',
        rf'L=\max(0,{abs(r[t]):.3f}-{epsilon})={loss[t]:.3f}',{'Опорных':len(m.support_),'Сумма штрафов':C*sum(loss)},
        ['x','y','Остаток','Потеря'],zip(x,y,r,loss),
        ids=ids,stepLimit=len(y)-1,regression=True,points=np.c_[x,y,np.isin(np.arange(len(x)),m.support_)],active=t,dotParam='__t__',
        lines=[curve('SVR',u,z),curve('Надарая — Ватсон',u,nw),curve('+ ε',u,z+epsilon),curve('− ε',u,z-epsilon)])


@register('X.06',10,a=('Наклон',1,.2,4,.1),b=('Сдвиг',0,-3,3,.1))
def platt(rng,t,e,a,b):
    x=np.linspace(-4,4,101)
    p=expit(a*x+b)
    ref=expit(x)
    return scene('Шкала вероятностей','Положительный наклон сохраняет ранжирование. Калибровочные параметры подбирают по отдельным прогнозам.',
                 rf'p=\sigma({a}s+({b}))',{'Порог 0,5':-b/a,'Вероятность':p[10*t]},['Балл','p','σ(s)','|Разница|'],zip(x[::10],p[::10],ref[::10],abs(p-ref)[::10]),active=t,lines=[curve('p',x,p)]+([curve('σ(s)',x,ref)] if a!=1 or b!=0 else []),focus=[x[t*10],p[t*10]])


def _ru(text):
    """Decimal commas for captions."""
    return re.sub(r'(?<=\d)\.(?=\d)',',',text)


def _demo01():
    """Data of lecture demo 01: make_blobs(90, std 1.7, random_state 2), centred and scaled."""
    from sklearn.datasets import make_blobs
    x,y=make_blobs(90,centers=2,cluster_std=1.7,random_state=2)
    return (x-x.mean(0))/x.std(0).max()*1.6,y


def _moons():
    from sklearn.datasets import make_moons
    x,y=make_moons(150,noise=.22,random_state=0)
    return (x-[.5,.25])*2,y


def _band(w,b):
    norm=np.linalg.norm(w)
    out=[]
    if norm>1e-8:
        for j in [0,-1,1]:
            mid=(j-b)*w/norm**2
            direction=np.array([-w[1],w[0]])*9/norm
            out.append(curve(f's = {j}',*np.vstack([mid-direction,mid+direction]).T))
    return out


def _cv_error(make,x,y,folds=5):
    from sklearn.model_selection import StratifiedKFold
    boxes=StratifiedKFold(folds,shuffle=True,random_state=0).split(x,y)
    return float(np.mean([1-make().fit(x[tr],y[tr]).score(x[va],y[va]) for tr,va in boxes]))


C_GRID=10**np.linspace(-2,2,9)


@register('04.02',8)
def soft_c(rng,t,e):
    x,y=_demo01()
    rows=[]
    for c in C_GRID:
        m=SVC(kernel='linear',C=c).fit(x,y)
        rows.append((c,2/np.linalg.norm(m.coef_[0]),len(m.support_),1-m.score(x,y),_cv_error(lambda:SVC(kernel='linear',C=c),x,y)))
    c=C_GRID[t];m=SVC(kernel='linear',C=c).fit(x,y)
    w,b=m.coef_[0],m.intercept_[0]
    margins=(2*y-1)*(x@w+b)
    lg=np.log10(C_GRID);r=np.array(rows)
    best=int(np.argmin(r[:,4]))
    return scene('Параметр сложности C','90 точек демо лекции. Шаг увеличивает C в 10^0,5 раз. Кольцами отмечены опорные объекты. Нижний график — ошибки на обучении и на скользящем контроле.',
        rf'\tfrac12\|w\|^2+{c:.3g}\sum_i(1-M_i)_+\to\min',
        {'C':c,'Ширина полосы':2/np.linalg.norm(w),'Опорных':len(m.support_),'Нарушителей (M < 1)':int((margins<1-1e-6).sum()),
         'Ошибка обучения':rows[t][3],'Ошибка CV':rows[t][4],'Лучшее C по CV':C_GRID[best]},
        ['C','Ширина','Опорных','Ошибка обучения','Ошибка CV'],rows,activeRow=t,
        **cloud(x,y,list(range(len(y))),heat=field(lambda u:(u@w+b>=0).astype(int)),emphasis=np.isin(np.arange(len(y)),m.support_).astype(float),lines=_band(w,b)),
        comparison=dict(title='Ошибки при разных C',axes=['lg C','Доля ошибок'],cursor=lg[t],cursorParam={'param':'__t__','values':[float(v) for v in lg]},lines=[curve('Обучение',lg,r[:,3]),curve('Скользящий контроль',lg,r[:,4])]),
        caption=['Увеличиваем C',_ru(f'C = {c:.3g}: полоса шириной {2/np.linalg.norm(w):.2f}, опорных объектов {len(m.support_)}. '+('Малое C — сильная регуляризация: полоса широкая, опорных много.' if t<3 else 'Большое C — слабая регуляризация: полоса узкая, нарушений мало.' if t>5 else 'Средние значения C обычно дают лучшую ошибку на контроле.'))])


G_GRID=10**np.linspace(-2,2,9)


@register('04.05',8,kind=('Ядро',2,['Линейное','Полиномиальное, d = 3','RBF']),C=('Штраф C',1,.1,10,.1))
def gamma_moons(rng,t,e,kind,C):
    x,y=_moons()
    kernel=['linear','poly','rbf'][kind]
    def make(g):return SVC(kernel=kernel,C=C,gamma=g,degree=3,coef0=1)
    rows=[]
    # A cubic polynomial with large γ explodes and the solver stalls: shift its grid down tenfold.
    grid=G_GRID/10 if kind==1 else G_GRID
    for g in grid:
        m=make(g).fit(x,y)
        rows.append((g,len(m.support_),1-m.score(x,y),_cv_error(lambda:make(g),x,y)))
    g=grid[t];m=make(g).fit(x,y)
    lg=np.log10(grid);r=np.array(rows)
    explanation=[
        'Линейное ядро не использует γ. При фиксированном C строки таблицы совпадают. Измените C или выберите другое ядро.',
        'В полиномиальном ядре γ масштабирует скалярное произведение перед прибавлением единицы и возведением в куб.',
        'При росте γ ядро RBF становится уже. Влияние каждой опорной точки быстрее убывает с расстоянием.',
    ][kind]
    metrics={'Опорных':len(m.support_),'Ошибка обучения':rows[t][2],'Ошибка CV':rows[t][3]}
    if kind:
        metrics={'γ':g,**metrics,'Лучшее γ по CV':grid[int(np.argmin(r[:,3]))]}
    return scene('Параметры ядра и граница классов','150 точек из двух групп в форме полумесяцев. '+explanation,
        rf"K(x,x')=\exp(-{g:.3g}\|x-x'\|^2)" if kind==2 else (r"K(x,x')=\langle x,x'\rangle" if kind==0 else rf"K(x,x')=({g:.3g}\langle x,x'\rangle+1)^3"),
        metrics,
        ['γ','Опорных','Ошибка обучения','Ошибка CV'],rows,activeRow=t,
        **cloud(x,y,list(range(len(y))),heat=field(m.predict),emphasis=np.isin(np.arange(len(y)),m.support_).astype(float)),
        comparison=dict(title='Ошибки при разных γ',axes=['lg γ','Доля ошибок'],cursor=lg[t],cursorParam={'param':'__t__','values':[float(v) for v in lg]},lines=[curve('Обучение',lg,r[:,2]),curve('Скользящий контроль',lg,r[:,3])]),
        caption=['Линейное ядро',explanation] if not kind else ['Увеличиваем γ',_ru(f'γ = {g:.3g}: опорных {len(m.support_)}, ошибка CV {rows[t][3]:.3f}. '+('Узкое ядро. Проверьте, остались ли ошибки на обучении и как изменилась ошибка контроля.' if kind==2 and t>6 else 'Широкое ядро. Сравните изгиб границы с линейным ядром при том же C.' if kind==2 and t<2 else 'Сравните ошибку обучения и контроля.'))])


def _rvm(phi,target,iterations):
    """Tipping's sparse Bayesian regression on ±1 targets. Returns weights, mask and history."""
    n,m=phi.shape
    alpha=np.full(m,1.);beta=1/max(np.var(target),.1)
    keep=np.ones(m,bool);history=[]
    mu=np.zeros(m)
    for it in range(iterations+1):
        P=phi[:,keep]
        sigma=np.linalg.inv(np.diag(alpha[keep])+beta*P.T@P)
        mu_k=beta*sigma@P.T@target
        history.append((it,int(keep.sum()),float(np.mean(np.sign(P@mu_k)!=target))))
        if it==iterations:break
        gamma=1-alpha[keep]*np.diag(sigma)
        alpha[keep]=gamma/np.maximum(mu_k**2,1e-12)
        beta=(n-gamma.sum())/max(np.sum((target-P@mu_k)**2),1e-12)
        idx=np.flatnonzero(keep);keep[idx[alpha[idx]>1e6]]=False
        if not keep.any():keep[idx[np.argmin(alpha[idx])]]=True
    mu[keep]=mu_k
    return mu,keep,history


@register('04.06',9,outliers=('Выбросов в чужом классе',3,0,8,1),gamma=('γ ядра',.5,.1,2,.1))
def rvm(rng,t,e,outliers,gamma):
    from sklearn.metrics.pairwise import rbf_kernel
    x,y=_demo01()
    x=x[::2].copy();y=y[::2].copy()
    centres=np.array([x[y==k].mean(0) for k in (0,1)])
    for j in range(int(outliers)):
        k=j%2
        x=np.vstack([x,centres[1-k]+rng.normal(0,.4,2)]);y=np.append(y,k)
    target=2.*y-1
    phi=rbf_kernel(x,x,gamma=gamma)
    its=[0,1,2,4,8,16,32,64,128,256][t]
    mu,keep,history=_rvm(phi,target,its)
    history=[h for h in history if h[0] in (0,1,2,4,8,16,32,64,128,256)]
    svm=SVC(kernel='rbf',gamma=gamma,C=1).fit(x,y)
    noise=np.arange(len(y))>=len(y)-int(outliers)
    emphasis=np.where(keep,1.,0.)
    return scene('Опорные против релевантных','45 точек демо 01 и выбросы в области чужого класса. SVM с RBF-ядром и C = 1 против RVM на тех же базисных функциях K(x, xᵢ). Шаг удваивает число итераций пересчёта дисперсий весов. Кольца — релевантные объекты RVM.',
        r'p(\lambda)\propto\exp\Big(-\sum_i\frac{\lambda_i^2}{2\alpha_i}\Big),\quad \alpha_i\to0\ \Rightarrow\ \lambda_i\to0',
        {'Итерация':its,'Релевантных (RVM)':int(keep.sum()),'Опорных (SVM)':len(svm.support_),'Выбросов среди опорных SVM':int(noise[svm.support_].sum()),
         'Выбросов среди релевантных':int((noise&keep).sum()),'Ошибка обучения RVM':history[-1][2],'Ошибка обучения SVM':1-svm.score(x,y)},
        ['Итерация','Релевантных','Ошибка обучения'],history,activeRow=len(history)-1,
        **cloud(x,y,list(range(len(y))),heat=field(lambda u:(rbf_kernel(u,x,gamma=gamma)@mu>=0).astype(int)),emphasis=emphasis),
        caption=['Пересчитываем дисперсии',f'Итерация {its}: ненулевых весов {int(keep.sum())} из {len(y)}. У SVM опорных {len(svm.support_)}, из них выбросов {int(noise[svm.support_].sum())}.'])


def _quantile_line(x,y,q):
    from scipy.optimize import linprog
    n=len(x);A=np.c_[x,np.ones(n),np.eye(n),-np.eye(n)]
    c=np.r_[0,0,np.full(n,q),np.full(n,1-q)]
    res=linprog(c,A_eq=A,b_eq=y,bounds=[(None,None)]*2+[(0,None)]*(2*n),method='highs')
    return res.x[:2]


def _meshalkin(x,y,b,start):
    w=np.array(start,float)
    X=np.c_[x,np.ones(len(x))]
    for _ in range(50):
        r=X@w-y;weight=np.exp(-r*r/b)
        w_new=np.linalg.lstsq(X*np.sqrt(weight)[:,None],y*np.sqrt(weight),rcond=None)[0]
        if np.allclose(w_new,w,atol=1e-10):break
        w=w_new
    return w


LOSS_NAMES=['Квадратичная (МНК)','Модуль (медиана)','Квантильная C₋, C₊','Мешалкина']


@register('04.09',3,True,out=('Выброс',6,0,12,.5),cplus=('C₊ (за избыток прогноза)',1,.2,5,.1),cminus=('C₋ (за нехватку)',4,.2,5,.1),b=('b Мешалкина',1,.2,5,.1))
def reg_losses(rng,t,e,out,cplus,cminus,b):
    x0=np.linspace(0,5,20)
    y0=1+.6*x0+np.random.default_rng(1).normal(0,.4,len(x0))
    y0[15]+=out
    pts,_,ids=points(rng,e,np.c_[x0,y0,np.zeros(len(x0))])
    x,y=pts[:,0],pts[:,1]
    q=cminus/(cminus+cplus)
    fits=[np.polyfit(x,y,1),_quantile_line(x,y,.5),_quantile_line(x,y,q)]
    fits.append(_meshalkin(x,y,b,fits[1]))
    u=np.linspace(min(0,float(x.min())),max(5,float(x.max())),51)
    lines=[dict(curve(LOSS_NAMES[k],u,fits[k][0]*u+fits[k][1]),color=2+k) for k in range(t+1)]
    z=np.linspace(-3,3,121)
    shapes=[z*z,abs(z),np.where(z>0,cplus*z,-cminus*z),b*(1-np.exp(-z*z/b))]
    idx15=min(15,len(x)-1)
    rows=[(LOSS_NAMES[k],fits[k][0],fits[k][1],fits[k][0]*x[idx15]+fits[k][1]-y[idx15]) for k in range(4)]
    return scene('Четыре потери на одних данных','20 точек на прямой с шумом. Перетаскивайте любую точку на графике (или меняйте выброс № 16), чтобы увидеть чувствительность разных потерь к выбросам.',
        rf'q=\frac{{C_-}}{{C_-+C_+}}={q:.3f}',
        {'Квантиль q':q,'Наклон МНК':fits[0][0],'Наклон медианной':fits[1][0],'Наклон Мешалкина':fits[3][0]},
        ['Потеря','Наклон','Сдвиг','Остаток выброса'],rows,activeRow=t,ids=ids,
        points=np.c_[x,y,np.zeros(len(x))],regression=True,lines=lines,axes=['x','y'],active=idx15,
        comparison=dict(title='Функции потерь ℒ(ε)',axes=['ε','ℒ'],bounds=[-3,3,0,6],lines=[curve(LOSS_NAMES[k],z,shapes[k]) for k in range(4)]),
        caption=['Добавляем потерю',_ru(['МНК: выброс тянет прямую к себе.','Модуль: прямая проходит по медиане, выброс почти не влияет.',f'Квантиль q = {q:.2f}: прямая сдвигается вверх, если нехватка дороже избытка.','Мешалкина: ограниченная потеря, выброс получает почти нулевой вес.'][t])])


@register('04.10',2)
def svm_summary(rng,t,e):
    from sklearn.linear_model import LogisticRegression,Perceptron
    x,y=_demo01()
    makers=[lambda:SVC(kernel='linear',C=1),lambda:LogisticRegression(C=1),lambda:Perceptron(random_state=0)]
    names=['SVM (hinge + L2)','Логистическая (log + L2)','Перцептрон (H)']
    rows=[];lines=[]
    for k,make in enumerate(makers):
        m=make().fit(x,y)
        w,b0=m.coef_[0],m.intercept_[0]
        rows.append((names[k],1-m.score(x,y),_cv_error(make,x,y),len(m.support_) if k==0 else None))
        if k<=t:
            mid=-b0*w/(w@w);d=np.array([-w[1],w[0]])/np.linalg.norm(w)*9
            lines.append(dict(curve(names[k],*np.vstack([mid-d,mid+d]).T),color=2+k))
    return scene('Три линейных классификатора','Данные демо 01. Модель у всех линейная, различаются потеря и регуляризатор.',
        r'Q(w)=\sum_i\mathscr L(M_i)+\tau R(w)',{'Ошибка обучения метода':rows[t][1],'Опорных у SVM':rows[0][3],'Ошибка CV SVM':rows[0][2],'Ошибка CV логистической':rows[1][2]},
        ['Метод','Ошибка обучения','Ошибка CV','Опорных'],rows,activeRow=t,
        **cloud(x,y,list(range(len(y))),lines=lines),
        caption=['Добавляем метод',['SVM опирается только на опорные объекты у полосы.','Логистическая регрессия учитывает все объекты с весом σ(−M).','Перцептрон останавливается на первой разделяющей прямой.'][t]])
