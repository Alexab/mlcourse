import numpy as np
from scipy.integrate import trapezoid
from scipy.special import expit
from scipy.stats import norm,beta
from . import register,scene,curve,field,points,cloud,require_binary
from .neighbors import kernel,KERNELS

@register('06.01 06.02 X.11',16,prior=('Доля B',.25,.01,.99,.01),cost=('Цена пропуска B',1,1,20,1),sigma=('Разброс B',1,.3,2,.1))
def bayes(rng,t,e,prior,cost,sigma):
    q=-4+t/2
    x=np.linspace(-5,5,151)
    a=lambda z:(1-prior)*norm.pdf(z,-1)
    b=lambda z:prior*norm.pdf(z,1,sigma)
    p=b(q)/(a(q)+b(q))
    return scene('Один датчик, два решения','Графики — плотности с учётом долей классов. Ошибка при выборе B стоит 1. Выберите шаг, на котором решение по риску уже изменилось, а максимум вероятности ещё нет.',
        rf'P(B\mid x)=\frac{{{b(q):.5f}}}{{{a(q):.5f}+{b(q):.5f}}}',
        {'x':q,'P(B|x)':p,'MAP':'B' if p>.5 else 'A','Минимум риска':'B' if cost*p>1-p else 'A','Порог':1/(cost+1)},
        ['Класс','Априорная','Плотность','Совместная','Риск выбора'],[['A',1-prior,norm.pdf(q,-1),a(q),cost*p],['B',prior,norm.pdf(q,1,sigma),b(q),1-p]],
        lines=[curve('πA · p(x|A)',x,a(x)),curve('πB · p(x|B)',x,b(x)),curve('Запрос',[q,q],[0,max(a(x).max(),b(x).max())])],
        bars=[('Риск A',cost*p),('Риск B',1-p)])


@register('06.03 X.12',5,dup=('Вхождений первого признака',1,1,5,1),alpha=('Сглаживание',1,0,3,.1),obs=('Второй признак',0,['Значение 0','Значение 1']))
def naive(rng,t,e,dup,alpha,obs):
    k=np.array([[3,0],[8,6]])
    p=(k+alpha)/(10+2*alpha)
    rows=[]
    s=np.log([.5,.5])
    for i in range(dup+1):
        a=p[:,0] if i<dup else (p[:,1] if obs else 1-p[:,1])
        with np.errstate(divide='ignore'):
            s=s+np.log(a)
        rows.append(['x₁' if i<dup else 'x₂',*a,*s,expit(s[1]-s[0])])
    j=min(t,len(rows)-1)
    rows=[['−∞' if isinstance(v,float) and np.isneginf(v) else v for v in row] for row in rows]
    return scene('Как накапливаются свидетельства','По 10 объектов на класс. Первый признак равен 1 у 3 объектов A и 8 объектов B. Второй встречается у 0 и 6. Равные априорные доли. Копии зависимы, модель считает их независимыми. Логарифм нуля здесь равен −∞.',
        rf'\hat p=(k+{alpha})/(10+2\cdot {alpha})',
        {'P(B) после шага':rows[j][-1],'Итог P(B)':rows[-1][-1]},['Признак','P при A','P при B','log A','log B','P(B|x)'],rows,
        active=j,bars=[(str(i+1),row[-1]) for i,row in enumerate(rows)])


@register('06.04',11,h=('Ширина',.6,.1,2,.05),kind=('Ядро',4,KERNELS),adapt=('Окно',0,['Общее','Адаптивное']))
def density(rng,t,e,h,kind,adapt):
    x=np.r_[rng.normal(-1,.35,7),rng.normal(1.5,.6,5)]
    u=np.linspace(-6,6,481)
    widths=np.maximum(.05,np.sort(abs(x[:,None]-x),1)[:,3]) if adapt else np.full(len(x),h)
    f=kernel((u[None,:]-x[:,None])/widths[:,None],kind)/(len(x)*widths[:,None])
    return scene('Из точек возникает плотность','Кривая вклада одного наблюдения имеет площадь 1/n. В адаптивном режиме у каждого образца своя ширина по третьему другому соседу. Интеграл на конечном интервале приблизителен.',
        r'\hat p(x)=\sum_iK((x-x_i)/h_i)/(nh_i)',
        {'Площадь на экране':trapezoid(f.sum(0),u),'Ширина выбранного':widths[t]},['x','h','Вклад при x = 0'],zip(x,widths,f[:,240]),active=t,
        lines=[curve('Плотность',u,f.sum(0)),curve('Вклад',u,f[t])],points=np.c_[x,np.zeros((len(x),2))])


@register('06.05 06.06',7,mode=('Ковариации',1,['Общая LDA','Свои QDA','Диагональные']),rho=('Корреляция',.7,-1,1,.05),lam=('Добавка λ',.05,0,1,.01),out=('Выброс',0,0,6,.25))
def lda(rng,t,e,mode,rho,lam,out):
    sets=[]
    for j in [0,1]:
        a,b=rng.normal(size=(2,22))
        sets.append(np.c_[a+2*j-1,rho*(1-2*j)*a+np.sqrt(max(0,1-rho*rho))*b+.5*j])
    sets[0][0]+=out
    mu=np.array([v.mean(0) for v in sets])
    cov=np.array([np.cov(v.T,bias=True) for v in sets])
    if mode==0:cov[:]=cov.mean(0)
    if mode==2:cov*=np.eye(2)
    cov+=lam*np.eye(2)
    vals,vec=np.linalg.eigh(cov)
    bad=vals.min()<1e-10
    def score(x):
        return np.array([-.5*(np.linalg.slogdet(s)[1]+np.sum(((x-m)@np.linalg.inv(s))*(x-m),axis=1)) for m,s in zip(mu,cov)])
    theta=np.linspace(0,2*np.pi,101)
    lines=[curve('AB'[i],*(mu[i,:,None]+(vec[i]*np.sqrt(vals[i].clip(0)))@np.array([np.cos(theta),np.sin(theta)]))) for i in [0,1]]
    x=np.vstack(sets)
    return scene('Две модели рассеяния','Матрица вырождена. Увеличьте добавку λ или ослабьте корреляцию.' if bad else 'Эллипсы соответствуют единичному расстоянию Махаланобиса. Классам приписаны равные априорные вероятности. Измените наклон эллипсов и сравните границы.',
        r'g_j=-\tfrac12\ln|\Sigma_j|-\tfrac12d_j^2+\ln\pi_j',
        {'Минимальное λᵢ':vals.min(),'κ(A)':np.linalg.cond(cov[0]) if not bad else None,'κ(B)':np.linalg.cond(cov[1]) if not bad else None},
        ['Класс','μ₁','μ₂','Σ₁₁','Σ₁₂','Σ₂₂'],[['AB'[i],*m,s[0,0],s[0,1],s[1,1]] for i,(m,s) in enumerate(zip(mu,cov))],
        points=np.c_[x,np.repeat([0,1],22)],lines=lines,focus=x[t],heat=None if bad else field(lambda z:score(z).argmax(0)),matrix=cov[t%2])
