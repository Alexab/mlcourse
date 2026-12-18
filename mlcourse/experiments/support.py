import numpy as np
from sklearn.svm import SVC, SVR
from scipy.special import expit
from . import register,scene,curve,field,cloud,points,require_binary

@register('04.01 04.02 04.03 X.05',11,True,C=('Штраф C',1,.05,12,.05),outlier=('Положение выброса',2,-3,3,.1),line=('Прямая',0,['Оптимум','Своя']),angle=('Наклон нормали, °',0,-90,90,1),bias=('Сдвиг',0,-2,2,.1))
def svm(rng,t,e,C,outlier,line,angle,bias):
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
    return scene('Геометрия условий ККТ','Режим «Своя» использует нормаль единичной длины. Коэффициенты α относятся только к оптимуму. Стрелками выбирайте объект. Ненулевые α отмечены кольцами.',
        rf'J=\tfrac12\cdot {norm:.3f}^2+{C}\cdot {slacks.sum():.3f}',
        {'Ширина':2/norm if norm>1e-8 else None,'Функционал':.5*norm**2+C*slacks.sum(),'Опорных':len(m.support_) if not line else None,
         'Σαy':alpha@(2*y-1) if not line else None,'Двойственная цель':alpha.sum()-.5*norm**2 if not line else None,'M':margins[i],'ξ':slacks[i],'α':alpha[i] if not line else None},
        ['№','M','ξ','Cξ','α','α(M−1+ξ)','(C−α)ξ','y'],
        [(j+1,r,z,C*z,None if line else a,None if line else a*(r-1+z),None if line else (C-a)*z,sign) for j,r,z,a,sign in zip(ids,margins,slacks,alpha,2*y-1)],
        **cloud(x,y,ids,stepLimit=len(y)-1,heat=field(lambda u:(u@w+b>=0).astype(int)),active=i,emphasis=alpha if not line else np.zeros(len(x)),lines=lines))


@register('04.04 04.05',7,True,kind=('Ядро',1,['Линейное','Квадратичное','RBF','Полиномиальное']),C=('Штраф C',2,.1,10,.1),gamma=('γ',.5,.1,3,.1),degree=('Степень',3,2,5,1))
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
          **cloud(x,y,ids,stepLimit=len(y)-1,heat=field(m.predict),matrix=g[:12,:12],matrixBox=[i,0,1,12],matrixAxes=[j+1 for j in ids[:12]],matrices=extra,active=i,emphasis=abs(a)))


@register('04.06',8,mu=('Порог склейки μ',1,.1,3,.1))
def allocation(rng,t,e,mu):
    grid=np.linspace(0,2,9)
    w=grid[t]
    smooth=np.linspace(0,2,161)
    z=np.linspace(-3,3,241)
    sfm=np.where(abs(z)<=mu,mu*abs(z),.5*(z*z+mu*mu))
    comparison=dict(title='Штраф за одну координату w',axes=['Вес','Штраф'],cursor=w,lines=[
        curve('L1',z,abs(z)),curve('L2² / 2',z,z*z/2),curve('SFM',z,sfm),
        curve('RFM со сдвигом',z,np.log1p(mu*z*z))])
    return scene('Два одинаковых признака','На верхнем графике суммируем штрафы за два веса. Внизу виден вклад только первого веса. Порог μ меняет только нижние кривые SFM и RFM.',
        rf'w_1={w:g},\quad w_2=2-{w:g}={2-w:g},\quad w_1^2+w_2^2={w*w+(2-w)**2:g}',
        {'Первый вес':w,'Второй вес':2-w,'L1':2,'L2²':w*w+(2-w)**2},
        ['w₁','w₂','L1','L2²'],[(x,2-x,2,x*x+(2-x)**2) for x in grid],
        activeRow=t,cursor=w,axes=['Первый вес','Суммарный штраф'],
        lines=[curve('L1',grid,np.full_like(grid,2)),curve('L2²',smooth,smooth**2+(2-smooth)**2)],
        markers=[[w,2],[w,w*w+(2-w)**2]],comparison=comparison)


@register('04.07',14,True,h=('Окно сравнения',.5,.1,2,.1),epsilon=('Полуширина ε',.25,0,1,.05),C=('Штраф C',2,.1,10,.1),gamma=('γ',.7,.1,3,.1))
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
        ids=ids,stepLimit=len(y)-1,regression=True,points=np.c_[x,y,np.isin(np.arange(len(x)),m.support_)],active=t,
        lines=[curve('SVR',u,z),curve('Надарая — Ватсон',u,nw),curve('+ ε',u,z+epsilon),curve('− ε',u,z-epsilon)])


@register('X.06',10,a=('Наклон',1,.2,4,.1),b=('Сдвиг',0,-3,3,.1))
def platt(rng,t,e,a,b):
    x=np.linspace(-4,4,101)
    p=expit(a*x+b)
    ref=expit(x)
    return scene('Шкала вероятностей','Положительный наклон сохраняет ранжирование. Калибровочные параметры подбирают по отдельным прогнозам.',
                 rf'p=\sigma({a}s+({b}))',{'Порог 0,5':-b/a,'Вероятность':p[10*t]},['Балл','p','σ(s)','|Разница|'],zip(x[::10],p[::10],ref[::10],abs(p-ref)[::10]),active=t,lines=[curve('p',x,p)]+([curve('σ(s)',x,ref)] if a!=1 or b!=0 else []),focus=[x[t*10],p[t*10]])
