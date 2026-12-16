import numpy as np
from scipy.special import expit
from . import register,scene,curve
from ..datasets import xy

@register('00.03',5,n=('Столбцы',3,['1','2','3','4','6','12']),start=('Старт',2,0,9,1),mul=('Умножить на',2,1,6,1))
def arrays(rng,t,e,n,start,mul):
    cols=[1,2,3,4,6,12][n]
    x=np.arange(12)
    z=x.copy()
    z[start:start+t+1]*=mul
    a=z.reshape(-1,cols)
    return scene('Один буфер, разные формы','Срез содержит элементы с начальной позиции до правой границы, не включая её. Шаг расширяет срез. Столбцы сохраняют порядок C.',
       rf'{a.shape[0]}\times{cols}=12',{'Форма':str(a.shape),'Сумма':sum(z),'Среднее':z.mean()},
       ['Индекс','Было','Стало'],zip(range(12),x,z),matrix=a,active=start+t,stepLimit=11-start,matrixBox=[(start+t)//cols,(start+t)%cols,1])


@register('00.01',4,value=('Целое значение',12,0,20,1),mul=('Умножить на',3,1,6,1),convert=('Тип',0,['str','int','float']))
def types(rng,t,e,value,mul,convert):
    raw=str(value)
    a=[str,int,float][convert](raw)
    b=a*mul
    rows=[['raw',repr(raw),'str'],['a',repr(a),type(a).__name__],['a * m',repr(b),type(b).__name__],
          ['len(str(a * m))',len(str(b)),'int'],['float(raw) * m',value*mul,'float']]
    return scene('Повтор или умножение','Номер шага выделяет выражение в таблице. Сравните строку, целое и вещественное число при одинаковых исходных символах.',
                 r'm='+str(mul),{'Выражение':rows[t][0],'Значение':rows[t][1],'Тип':rows[t][2]},
                 ['Выражение','Результат','Тип'],rows,active=t,preview=dict(first=1),
                 bars=[('Символов в исходной строке',len(raw)),('Символов в результате',len(str(b)))])


@register('00.02',7,start=('Начало i',2,0,8,1),stop=('Граница j',5,0,8,1),order=('Порядок',0,['Исходный','По величине']))
def records(rng,t,e,start,stop,order):
    rows=list(zip('ABACDEBF',[5,8,3,7,9,1,4,6]))
    if order:rows.sort(key=lambda r:r[1])
    part=rows[start:stop]
    result=dict(part)
    return scene('Из списка в словарь','Шаг выбирает строку. В срезе правая граница исключена. В словаре остаётся последнее значение каждого имени из среза. Для пустого среза словарь пуст.',
                 rf'|a[{start}:{stop}]|=\max(0,{stop}-{start})',
                 {'Длина среза':len(part),'Разных ключей':len(result),'Словарь':repr(result)},
                 ['Индекс','Ключ','Значение','В срезе'],[[i,k,v,'да' if start<=i<stop else 'нет'] for i,(k,v) in enumerate(rows)],
                 active=t,bars=[(str(i)+' · '+k,v if start<=i<stop else 0) for i,(k,v) in enumerate(rows)])


@register('00.04',7,n=('Строк обучения',5,3,7,1),shift=('Связь строк',0,['Совпадают','Сдвинуты ответы обучения']))
def first_fit(rng,t,e,n,shift):
    x=np.arange(8,dtype=float)
    y=2*x+np.array([.5,1.1,.9,.4,1.3,1.,.6,1.2])
    train=np.roll(y[:n],shift)
    a,b=np.linalg.lstsq(np.c_[x[:n],np.ones(n)],train,rcond=None)[0]
    fit=a*x+b
    shown=np.r_[train,y[n:]]
    return scene('Совпадают ли строки?','Круги — переданные в обучение ответы, квадраты — неизменённый контроль. Сдвиг циклически переставляет только метки обучения. Длины таблиц остаются прежними.',
                 rf'\hat y={a:.3f}x+({b:.3f})',
                 {'MSE на контроле':np.mean((fit[n:]-y[n:])**2),'MSE среднего':np.mean((train.mean()-y[n:])**2)},
                 ['x','Исходный y','Переданный y','Прогноз','Часть'],
                 [[i,y[i],shown[i],fit[i],'обучение' if i<n else 'контроль'] for i in range(len(x))],
                 points=np.c_[x,shown,x>=n],active=t,
                 lines=[curve('МНК',x,fit),curve('Среднее',x,np.full(len(x),train.mean()))])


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


@register('09.03 09.04 09.05 X.19 X.24',35,rho=('Сходство',.97,0,1,.01),lam=('Штраф',.1,0,1,.01),rank=('Компонент',1,1,3,1))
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
        {'Доля дисперсии':sum(s[:rank]**2)/sum(s*s),'Ошибка восстановления':np.mean((proj-x)**2),'Эффективная размерность':s@filt,'Пример':t+1,'MSE объекта':np.mean((proj[t]-x[t])**2)},
        ['№','σ','Фильтр Ridge','МНК w','Ridge w','LASSO w'],zip(range(1,4),s,filt,full,ridge,lasso),activeRow=-1,
        historyTable=dict(title='Восстановление по трём исходным осям',columns=['№','x₁','x₂','x₃','x̂₁','x̂₂','x̂₃','MSE'],rows=[[j+1,*a,*b,np.mean((a-b)**2)] for j,(a,b) in enumerate(zip(x,proj))],active=t),
        points=np.c_[x[:,:2],np.zeros(len(x))],links=list(zip(x[:,:2],proj[:,:2])),focus=x[t,:2],bars=list(zip(['σ₁','σ₂','σ₃'],s)))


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
        next_w=float(np.clip(w-g/h,-5,5)) if abs(h)>1e-10 else w
        done=abs(next_w-w)<1e-7
        if done or i==t:break
        w=next_w
    return scene('Аппроксимация экспоненты','У Гаусса — Ньютона отброшено слагаемое кривизны, зависящее от остатка. Вес ограничен интервалом [−5, 5].',
        r'w^+=w-\frac{J^\top r}{H}',{'w':w,'RSS':r@r,'Q':.5*r@r},['Шаг','w','Q','g','H'],rows,activeRow=i,stepLimit=i if done else 10,points=np.c_[x,y,np.zeros(len(x))],lines=[curve('Модель',x,a)])


@register('09.07 09.08',8,mode=('Метод',0,['LOWESS','Backfitting','Квантиль','Медиана','Окно с исключением (LOO)']),h=('Окно',.85,.2,2,.05),q=('Квантиль',.8,.1,.9,.05),out=('Добавить выброс',3,0,6,.1))
def robust(rng,t,e,mode,h,q,out):
    x=np.linspace(-3,3,40)
    v=rng.uniform(-1,1,len(x))
    y=np.sin(x)+.55*v+rng.normal(0,.17,len(x))
    y[24]+=out
    a=np.zeros_like(x);b=a.copy();r=np.ones_like(x)
    distance=np.abs(x[:,None]-x[None,:])/h
    kernel=np.maximum(0,1-distance**3)**3
    lines=[]
    if mode==4:
        # A row's next robustness factor is estimated without its own response.
        # Distinguish this residual from the final fit using all supported rows.
        loo=kernel.copy()
        np.fill_diagonal(loo,0)
        for i in range(t+1):
            weights=loo*r
            den=weights.sum(1)
            valid=den>0
            held=np.divide(weights@y,den,out=np.zeros_like(y),where=valid)
            d=np.abs(held-y)
            scale=max(6*np.median(d[valid]),1e-8) if valid.any() else 1.
            next_r=np.where(valid,np.maximum(0,1-(d/scale)**2)**2,r)
            if i<t:
                r=next_r
        w=kernel*r
        available=w.sum(1)>0
        # Show unsupported windows explicitly. No invented answer or line across a gap.
        a=np.divide(w@y,w.sum(1),out=np.zeros_like(y),where=available)
        for j,part in enumerate(np.split(np.flatnonzero(available),np.where(np.diff(np.flatnonzero(available))>1)[0]+1)):
            if len(part):
                lines.append(curve('Оценка' if not j else 'После разрыва',x[part],a[part]))
        return scene('Устойчивое окно с исключением',
            'На шаге 0 все коэффициенты равны единице. LOO исключает строку только при расчёте её остатка. Вес применяется на следующем шаге. Если соседей нет, коэффициент сохраняется. Кривая использует все строки с положительным весом.',
            r'\hat y_{-i}=\frac{\sum_{j\ne i}K_{ij}\gamma_j y_j}{\sum_{j\ne i}K_{ij}\gamma_j}',
            {'Масштаб':scale,'Без соседей в LOO':int((~valid).sum()),'Нет прогноза':int((~available).sum()),'Вес строки 25':r[24]},
            ['x','y','Прогноз','LOO','|Остаток LOO|','Вес сейчас','Следующий вес'],
            [[x[j],y[j],a[j] if available[j] else None,held[j] if valid[j] else None,
              d[j] if valid[j] else None,r[j],next_r[j]] for j in range(len(x))],
            active=24,points=np.c_[x,y,np.zeros(len(x))],lines=lines)
    for i in range(1 if mode>=2 else t+1):
        if mode<2:
            for j,u in enumerate(x):
                w=kernel[j]*r
                X=np.c_[np.ones(len(x)),x-u]
                if w.sum()>0:
                    a[j]=np.linalg.lstsq(X*np.sqrt(w[:,None]),(y-b)*np.sqrt(w),rcond=None)[0][0]
                # Without local support, retain the previous estimate.
            if mode:b=v*(v@(y-a))/(v@v)
            elif i<t:
                d=abs(a-y)
                r=np.maximum(0,1-(d/max(6*np.median(d),1e-8))**2)**2
        else:
            a=np.array([np.quantile(y[abs(x-u)<=h],q if mode==2 else .5,method='inverted_cdf') for u in x])
    j=round(t*(len(x)-1)/8)
    window=dict(active=j,focus=[x[j],a[j]],emphasis=(abs(x-x[j])<=h).astype(int)) if mode>=2 else {}
    if mode>=2:r=(abs(x-x[j])<=h).astype(int)
    return scene('Окно и устойчивость','LOWESS использует локальную прямую. В таблице показан вес текущего прохода. При пустом окне сохраняется предыдущая оценка. Backfitting уточняет добавку βv. Для квантиля и медианы крест показывает оценку, кольца и столбец веса отмечают текущее окно. График изображает компоненту по x.',
       [r'\hat y=f(x)',r'\hat y=f(x)+\beta v',rf'\hat y=Q_{{{q}}}(Y\mid |X-x|\le {h})',r'\hat y=Q_{0.5}(Y\mid |X-x|\le h)'][mode],{'MAE':np.mean(abs(y-a-b)),'MSE':np.mean((y-a-b)**2)},['x','v','y','f','βv','Вес'],zip(x,v,y,a,b,r),**window,points=np.c_[x,y,np.zeros(len(x))],lines=[curve('f',x,a)])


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
        step=((y-p)@x-ridge*w)/(v@(x*x)+ridge)
        if abs(step)<1e-7 or i==t:break
        w+=step
    return scene('Логит и меняющиеся веса','Логистическая модель без свободного члена. Чем ближе вероятность к 0,5, тем больше локальный вес.',
       r'v_i=p_i(1-p_i)',{'w':w,'Средний вес':v.mean()},['Шаг','w','Вес','Потеря'],rows,activeRow=i,stepLimit=i if abs(step)<1e-7 else 8,points=np.c_[x,y,y],lines=[curve('p',x,p),curve('v',x,v)])


@register('X.23',30,leak=('Сохранение',.85,.1,1,.05),strength=('Импульс',.55,.1,1.5,.05))
def spike(rng,t,e,leak,strength):
    u=0;rows=[]
    for i in range(31):
        a=strength if i%2==0 else 0
        v=leak*u+a
        u=v if v<1 else 0
        rows.append([i,a,v,u,int(v>=1)])
    return scene('Накопление до порога','При достижении единицы нейрон выдаёт импульс и сбрасывает состояние в ноль.',
       r'u_t=\lambda v_{t-1}+I_t,\qquad v_t=(1-s_t)u_t',{'Выход':rows[t][-1],'Состояние':rows[t][3]},['t','Вход','До сброса','После','Выход'],rows,active=t,lines=[curve('Потенциал',range(31),np.array(rows)[:,2]),curve('Порог',[0,30],[1,1])],focus=[t,rows[t][2]])
