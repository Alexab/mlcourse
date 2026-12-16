import numpy as np
from scipy.special import expit
from . import register,scene,curve
from ..datasets import xy

@register('00.01 00.02 00.03 00.04',5,n=('Столбцы',3,['1','2','3','4','6','12']),start=('Старт',2,0,9,1),mul=('Умножить на',2,1,6,1))
def arrays(rng,t,e,n,start,mul):
    cols=[1,2,3,4,6,12][n]
    x=np.arange(12)
    z=x.copy()
    z[start:start+t+1]*=mul
    a=z.reshape(-1,cols)
    return scene('Один буфер, разные формы','Срез содержит элементы с начальной позиции до правой границы, не включая её. Шаг расширяет срез. Столбцы сохраняют порядок C.',
       rf'{a.shape[0]}\times{cols}=12',{'Форма':str(a.shape),'Сумма':sum(z),'Среднее':z.mean()},
       ['Индекс','Было','Стало'],zip(range(12),x,z),matrix=a,active=start)


@register('09.01 09.02',7,b=('Свободный член',1,-2,3,.1),a=('Наклон',1,-1,3,.1),sigma=('σ шума',.5,.1,2,.1))
def least(rng,t,e,a,b,sigma):
    x=np.linspace(-2,2,8)
    X=np.c_[x,np.ones(8)]
    y=1.2*x+.4+rng.normal(0,.35,8)
    w=np.linalg.lstsq(X,y,rcond=None)[0]
    z=a*x+b
    r=y-X@w
    sse=(z-y)@(z-y)
    return scene('Ортогональный остаток','В оптимуме остаток перпендикулярен каждому столбцу X. Шум наблюдений здесь фиксирован. Измените предполагаемое σ и сравните отрицательное логарифмическое правдоподобие.',
       r'X^\top(y-Xw)=0',{'RSS':sse,'−log L':len(x)*np.log(np.sqrt(2*np.pi)*sigma)+sse/(2*sigma**2),'xᵀr вашей прямой':x@(y-z),'Σr вашей прямой':sum(y-z),'xᵀr МНК':x@r,'Σr МНК':sum(r)},
       ['x','y','Ваш ответ','МНК','Остаток МНК'],zip(x,y,z,X@w,r),active=t,points=np.c_[x,y,np.zeros(8)],lines=[curve('Ваша прямая',x,z),curve('МНК',x,X@w)])


@register('09.03 09.04 09.05 X.19 X.24',3,rho=('Сходство',.97,0,1,.01),lam=('Штраф',.1,0,1,.01),rank=('Компонент',1,1,3,1))
def svd(rng,t,e,rho,lam,rank):
    from sklearn.linear_model import Lasso
    x=rng.normal(size=(36,3))
    x[:,1]=rho*x[:,0]+np.sqrt(1-rho*rho)*x[:,1]
    x-=x.mean(0)
    y=x[:,0]-x[:,1]+.3*x[:,2]+rng.normal(0,.05,len(x))
    y-=y.mean()
    U,s,V=np.linalg.svd(x,full_matrices=False)
    filt=np.divide(s,s*s+lam,out=np.zeros_like(s),where=s>1e-10)
    ridge=V.T@(filt*(U.T@y))
    full=np.linalg.pinv(x)@y
    lasso=Lasso(alpha=lam/len(x),max_iter=15000).fit(x,y).coef_ if lam else full
    proj=U[:,:rank]@np.diag(s[:rank])@V[:rank]
    return scene('Что осталось после проекции?','Короткие отрезки соединяют объект с восстановлением по первым компонентам. Показаны первые две координаты. Порог псевдообратной матрицы отделяет нулевое направление.',
        rf'X_{{{rank}}}=U_{{{rank}}}D_{{{rank}}}V_{{{rank}}}^\top',
        {'Доля дисперсии':sum(s[:rank]**2)/sum(s*s),'Ошибка восстановления':np.mean((proj-x)**2),'Эффективная размерность':s@filt,'Пример':t+1},
        ['№','σ','Фильтр Ridge','МНК w','Ridge w','LASSO w'],zip(range(1,4),s,filt,full,ridge,lasso),points=np.c_[x[:,:2],np.zeros(len(x))],links=list(zip(x[:,:2],proj[:,:2])),focus=x[t,:2],bars=list(zip(['σ₁','σ₂','σ₃'],s)))


@register('09.06',10,method=('Шаг',0,['Гаусс — Ньютон','Ньютон']),initial=('Начало',1,-1,2,.1))
def newton(rng,t,e,method,initial):
    x=np.linspace(0,1,20)
    y=np.exp(.6*x)+rng.normal(0,.05,len(x))
    w=initial;rows=[]
    for i in range(t+1):
        a=np.exp(w*x)
        r=a-y
        j=x*a
        g=r@j
        h=j@j+method*(r@(x*j))
        rows.append([i,w,.5*r@r,g,h])
        if i<t and abs(h)>1e-10:w=float(np.clip(w-g/h,-5,5))
    return scene('Аппроксимация экспоненты','У Гаусса — Ньютона отброшено слагаемое кривизны, зависящее от остатка. Вес ограничен интервалом [−5, 5].',
        r'w^+=w-\frac{J^\top r}{H}',{'w':w,'Ошибка':r@r},['Шаг','w','Q','g','H'],rows,active=t,points=np.c_[x,y,np.zeros(len(x))],lines=[curve('Модель',x,a)])


@register('09.07 09.08',8,mode=('Метод',0,['LOWESS','Backfitting','Квантиль','Медиана']),h=('Окно',.85,.2,2,.05),q=('Квантиль',.8,.1,.9,.05),out=('Добавить выброс',3,0,6,.1))
def robust(rng,t,e,mode,h,q,out):
    x=np.linspace(-3,3,40)
    v=rng.uniform(-1,1,len(x))
    y=np.sin(x)+.55*v+rng.normal(0,.17,len(x))
    y[24]+=out
    a=np.zeros_like(x);b=a.copy();r=np.ones_like(x)
    for i in range(t+1):
        if mode<2:
            for j,u in enumerate(x):
                w=np.maximum(0,1-(abs(x-u)/h)**3)**3*r
                X=np.c_[np.ones(len(x)),x-u]
                a[j]=np.linalg.lstsq(X*np.sqrt(w[:,None]),(y-b)*np.sqrt(w),rcond=None)[0][0]
            if mode:b=v*(v@(y-a))/(v@v)
            else:
                d=abs(a-y)
                r=np.maximum(0,1-(d/max(6*np.median(d),1e-8))**2)**2
        else:
            a=np.array([np.quantile(y[abs(x-u)<=h],q if mode==2 else .5) for u in x])
    return scene('Окно и устойчивость','LOWESS уменьшает вес больших остатков, backfitting уточняет добавку βv. Для квантиля и медианы показана локальная константа. График изображает компоненту по x.',
       r'y=f(x)+\beta v+\varepsilon',{'MAE':np.mean(abs(y-a-b)),'MSE':np.mean((y-a-b)**2)},['x','v','y','f','βv','Вес'],zip(x,v,y,a,b,r),points=np.c_[x,y,np.zeros(len(x))],lines=[curve('f',x,a)])


@register('X.20',8,ridge=('Штраф',.1,.01,2,.01))
def irls(rng,t,e,ridge):
    x=np.linspace(-3,3,32)
    y=(rng.random(len(x))<expit(x)).astype(int)
    w=0
    rows=[]
    for i in range(t+1):
        p=expit(w*x)
        v=p*(1-p)
        rows.append([i,w,v.mean(),sum(np.logaddexp(0,w*x)-w*x*y)])
        if i<t:w+=((y-p)@x-ridge*w)/(v@(x*x)+ridge)
    return scene('Логит и меняющиеся веса','Логистическая модель без свободного члена. Чем ближе вероятность к 0,5, тем больше локальный вес.',
       r'v_i=p_i(1-p_i)',{'w':w,'Средний вес':v.mean()},['Шаг','w','Вес','Потеря'],rows,points=np.c_[x,y,y],lines=[curve('p',x,p),curve('v',x,v)])


@register('X.23',30,leak=('Сохранение',.85,.1,1,.05),strength=('Импульс',.55,.1,1.5,.05))
def spike(rng,t,e,leak,strength):
    u=0;rows=[]
    for i in range(31):
        a=strength if i%2==0 else 0
        v=leak*u+a
        u=v if v<1 else 0
        rows.append([i,a,v,u,int(v>=1)])
    return scene('Накопление до порога','При достижении единицы нейрон выдаёт импульс и сбрасывает состояние в ноль.',
       r'v_t=\lambda u_{t-1}+x_t',{'Выход':rows[t][-1],'Состояние':rows[t][3]},['t','Вход','До сброса','После','Выход'],rows,active=t,lines=[curve('Потенциал',range(31),np.array(rows)[:,2]),curve('Порог',[0,30],[1,1])],focus=[t,rows[t][2]])
