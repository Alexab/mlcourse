import numpy as np
from scipy.special import expit
from . import register,scene,curve
from ..datasets import xy

@register('00.03',2,axis=('Свернуть ось',0,['0 · строки','1 · столбцы']),last=('Последнее значение',30,20,50,5))
def arrays(rng,t,e,axis,last):
    X=np.array([[1.,10.],[3.,20.],[5.,last]])
    means=X.mean(axis=axis,keepdims=True)
    offsets=np.broadcast_to(means,X.shape)
    shown=[X,offsets,X-offsets][t]
    title=['Исходные измерения','Что вычитаем','Отклонения от средних'][t]
    description=['Каждая строка — объект. Два столбца — два измерения.',
                 'Вычитаемые средние повторяются в каждой '+('строке.' if not axis else 'колонке.'),
                 'Вычтем соответствующее среднее из каждой ячейки. Проверьте сумму по выбранной оси.'][t]
    return scene('Средние и центрирование',description,
                 [r'X\in\mathbb R^{3\times2}',r'\bar x_j=\frac13\sum_i x_{ij}' if not axis else r'\bar x_i=\frac12\sum_j x_{ij}',
                 r'z_{ij}=x_{ij}-\bar x_j' if not axis else r'z_{ij}=x_{ij}-\bar x_i'][t],
                 {'Показано':title,'Число средних':means.size,'Средние':', '.join(f'{v:.4g}' for v in means.ravel())},
                 ['Строка','Столбец','Было','Среднее','Разность'],
                 [[i,j,X[i,j],offsets[i,j],X[i,j]-offsets[i,j]] for i,j in np.ndindex(X.shape)],
                 matrix=shown,caption=[title,description])


@register('00.01',4,value=('Целое значение',12,0,20,1),mul=('Умножить на',3,1,6,1),convert=('Тип',0,['str','int','float']))
def types(rng,t,e,value,mul,convert):
    raw=str(value)
    a=[str,int,float][convert](raw)
    b=a*mul
    rows=[['raw',repr(raw),'str'],['a',repr(a),type(a).__name__],['a * m',repr(b),type(b).__name__],
          ['len(str(a * m))',len(str(b)),'int'],['float(raw) * m',repr(float(raw)*mul),'float']]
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
                 active=t,barSelection=[start,stop],barScale=9,bars=[(str(i)+' · '+k,v) for i,(k,v) in enumerate(rows)])


@register('00.04',2,shift=('Порядок меток',0,['Тот же, что у X','Исходный']),order=('Позиции строк X',0,['2, 0, 1','0, 2, 1','0, 1, 2']))
def table_pairs(rng,t,e,shift,order):
    ids=[30,10,20]
    perm=[[2,0,1],[0,2,1],[0,1,2]][order]
    labels=[0,1,2] if shift else perm
    rows=[[p,ids[i],10*(i+1),2*i+1,ids[j],[1,1,0][j],'да' if i==j else 'нет']
          for p,(i,j) in enumerate(zip(perm,labels))]
    row=rows[t]
    n=sum(int(i!=j) for i,j in zip(perm,labels))
    text=f'Позиция {t}. Признаки объекта {row[1]} получили метку объекта {row[4]}. '+(
        'Идентификаторы совпадают.' if row[1]==row[4] else 'Связь нарушена, даже если числовые метки равны.')
    return scene('Идентификаторы после перестановки','Для каждой позиции сравним идентификаторы признаков и меток.',
                 rf'\mathrm{{id}}_X[{t}]={row[1]},\quad \mathrm{{id}}_y[{t}]={row[4]}',
                 {'Строк':3,'Несовпадений':n,'Позиция':t,'Пара верна':row[-1]},
                 ['Позиция','ID у X','b','a','ID у y','Метка','Пара верна'],rows,
                 active=t,bars=[('ID у X',row[1]),('ID у y',row[4])],barScale=30,
                 caption=['Сверяем идентификаторы',text])


_line=dict(b=('Свободный член',1,-2,3,.01),a=('Наклон',1,-1,3,.01))

@register('X.25',7,**_line,sigma=('σ шума',.5,.1,2,.1))
def least(rng,t,e,a,b,sigma=None):
    x=np.linspace(-2,2,8)
    X=np.c_[x,np.ones(8)]
    y=1.2*x+.4+rng.normal(0,.35,8)
    w=np.linalg.lstsq(X,y,rcond=None)[0]
    z=a*x+b
    r=y-X@w
    sse=(z-y)@(z-y)
    links=[((x[t],y[t]),(x[t],z[t]))]
    if sigma is not None:
        normalizer=len(x)*np.log(np.sqrt(2*np.pi)*sigma)
        terms=(y-z)**2/(2*sigma**2)
        return scene('Правдоподобие заданной прямой','Пунктир ведёт от наблюдения к вашему прогнозу. При смене σ координаты фиксированы, меняются нормировка и цена каждого отклонения.',
            r'-\ln L=n\ln(\sigma\sqrt{2\pi})+\frac{\mathrm{RSS}}{2\sigma^2}',
            {'RSS':sse,'Нормировка':normalizer,'Штраф за остатки':terms.sum(),'−log L':normalizer+terms.sum()},
            ['x','y','Ваш ответ','МНК','Остаток r','r²','r²/(2σ²)'],zip(x,y,z,X@w,y-z,(y-z)**2,terms),
            active=t,points=np.c_[x,y,np.zeros(8)],links=links,lines=[curve('Ваша прямая',x,z),curve('МНК',x,X@w)])
    return scene('Ортогональный остаток','В оптимуме остаток перпендикулярен каждому столбцу X. Пунктир показывает вертикальное отклонение от вашей прямой. Для решения МНК обе суммы равны нулю с точностью вычислений.',
       r'X^\top(y-Xw)=0',{'RSS':sse,'xᵀr вашей прямой':x@(y-z),'Σr вашей прямой':sum(y-z),'xᵀr МНК':x@r,'Σr МНК':sum(r)},
       ['x','y','Ваш ответ','МНК','Остаток МНК'],zip(x,y,z,X@w,r),links=links,active=t,points=np.c_[x,y,np.zeros(8)],lines=[curve('Ваша прямая',x,z),curve('МНК',x,X@w)])


_rho=('Сходство',.97,0,1,.01)
_rank=('Число компонент',1,1,3,1)
_lam=('Штраф λ',.1,0,1,.01)

@register('X.24',35,rho=_rho,rank=_rank)
@register('X.19',35,rho=_rho,lam=_lam,rank=_rank)
def svd(rng,t,e,rho,lam=None,rank=None,inverse=False):
    from sklearn.linear_model import Lasso
    x=rng.normal(size=(36,3))
    x[:,1]=rho*x[:,0]+np.sqrt(1-rho*rho)*x[:,1]
    x-=x.mean(0)
    y=x[:,0]-x[:,1]+.3*x[:,2]+rng.normal(0,.05,len(x))
    y-=y.mean()
    U,s,V=np.linalg.svd(x,full_matrices=False)
    inv=np.divide(1.,s,out=np.zeros_like(s),where=s>1e-10)
    if rank is None:
        filt=s/(s*s+lam) if lam else inv
        if lam:
            filt[s<1e-10]=0
        ridge=V.T@(filt*(U.T@y))
        full=np.linalg.pinv(x)@y
        lasso=Lasso(alpha=lam/len(x),max_iter=15000).fit(x,y).coef_ if lam else full
        preds=np.array([x@w for w in (full,ridge,lasso)])
        return scene('Влияние штрафа на прогнозы','На горизонтали номер наблюдения, точки показывают ответы. Линии соединяют прогнозы в порядке строк. Следите за разницей прогнозов и за весами под графиком.',
            r'w_\lambda=V\,\mathrm{diag}\left(\frac{s_j}{s_j^2+\lambda}\right)U^\top y' if lam else r'w_0=X^+y',
            {'Эффективная размерность':s@filt,'Пример':t+1,'МНК':preds[0,t],'Ridge':preds[1,t],'LASSO':preds[2,t]},
            ['№','s','Фильтр Ridge','МНК w','Ridge w','LASSO w'],zip(range(1,4),s,filt,full,ridge,lasso),activeRow=-1,
            historyTable=dict(title='Прогнозы',columns=['№','y','МНК','Ridge','LASSO'],rows=[[j+1,y[j],*preds[:,j]] for j in range(len(x))],active=t),
            points=np.c_[np.arange(1,37),y,np.zeros(len(y))],active=t,
            lines=[curve(name,np.arange(1,37),p) for name,p in zip(('МНК','Ridge','LASSO'),preds)],
            bars=[(f'w{i+1} {key}',v) for i,ww in enumerate(zip(full,ridge,lasso)) for key,v in zip(('МНК','Ridge','LASSO'),ww)])
    spectrum={'№':range(1,4),'s':s,'Доля разброса':s*s/(s@s),'Оставили':np.where(np.arange(3)<rank,'да','нет')}
    if inverse:
        spectrum.update({'Множитель X⁺':inv,'uᵀy':U.T@y,'Вес вдоль v':inv*(U.T@y)})
    if lam is not None:
        filt=np.divide(s,s*s+lam,out=np.zeros_like(s),where=s>1e-10)
        spectrum.update({'Усечение':((np.arange(3)<rank)&(s>1e-10)).astype(int),'Ridge':s*filt})
    proj=U[:,:rank]@np.diag(s[:rank])@V[:rank]
    return scene('Восстановление данных по проекции','Кольцо отмечает исходную точку, крест — восстановление. Видны две координаты из трёх. Ошибка учитывает все три, включая скрытую.',
        rf'X_{{{rank}}}=U_{{{rank}}}\Sigma_{{{rank}}}V_{{{rank}}}^\top',
        {'Доля дисперсии':sum(s[:rank]**2)/sum(s*s),'Ошибка восстановления':np.mean((proj-x)**2),'Пример':t+1,'MSE объекта':np.mean((proj[t]-x[t])**2)},
        list(spectrum),zip(*spectrum.values()),active=t,activeRow=-1,
        historyTable=dict(title='Восстановление по трём исходным осям',columns=['№','x₁','x₂','x₃','x̂₁','x̂₂','x̂₃','MSE'],rows=[[j+1,*a,*b,np.mean((a-b)**2)] for j,(a,b) in enumerate(zip(x,proj))],active=t),
        points=np.c_[x[:,:2],np.zeros(len(x))],links=list(zip(x[:,:2],proj[:,:2])),focus=proj[t,:2],bars=list(zip(['s₁','s₂','s₃'],s)) if lam is None else [(f'{label} {i+1}',v) for i in range(3) for label,v in [('Оставили',int(i<rank and s[i]>1e-10)),('Ridge',s[i]*filt[i])]],barScale=None if lam is None else 1)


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
        r'w^+=w-\frac{J^\top r}{H}',{'w':w,'RSS':r@r,'Q':.5*r@r},['Шаг','w','Q','g','H'],rows,activeRow=i,stepLimit=i if done else 10,points=np.c_[x,y,np.zeros(len(x))],lines=[curve('exp(wx)',x,a)])


@register('02.09',8,mode=('Метод',0,['LOWESS','Backfitting','Квантиль','Медиана','Окно с исключением (LOO)']),h=('Окно',.85,.2,2,.05),q=('Квантиль',.8,.1,.9,.05),out=('Добавить выброс',3,0,6,.1))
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
            if mode:
                vc=v-v.mean()
                beta=vc@(y-a)/(vc@vc)
                b=vc*beta
                a+=y.mean()-a.mean()
            elif i<t:
                d=abs(a-y)
                r=np.maximum(0,1-(d/max(6*np.median(d),1e-8))**2)**2
        else:
            a=np.array([np.quantile(y[abs(x-u)<=h],q if mode==2 else .5,method='inverted_cdf') for u in x])
    j=round(t*(len(x)-1)/8)
    window=dict(active=j,focus=[x[j],a[j]],emphasis=(abs(x-x[j])<=h).astype(int)) if mode>=2 else {}
    if mode>=2:r=(abs(x-x[j])<=h).astype(int)
    metrics={'MAE':np.mean(abs(y-a-b)),'MSE':np.mean((y-a-b)**2)}
    if mode>=2:
        tau=q if mode==2 else .5
        size=int(sum(r))
        order=int(np.ceil(tau*size))
        metrics.update({'В окне':size,'Место по возрастанию':order,'Прогноз':a[j]})
        note='Крест показывает оценку, кольца и единицы в столбце веса отмечают текущее окно. Упорядочьте ответы y внутри него. Место отсчитываем с единицы. MAE и MSE посчитаны для всей кривой.'
    else:
        window=dict(active=24)
        if mode==0:
            metrics['Вес строки 25']=r[24]
            note='LOWESS использует локальную прямую. В таблице показан множитель устойчивости текущего прохода без ядра близости. При пустом окне сохраняется предыдущая оценка.'
        else:
            metrics['β']=beta
            note='Линия показывает f со свободным членом. Для прогноза прибавьте столбец βv. Значения v центрированы. Кольцо отмечает строку 25.'
    return scene('Окно и устойчивость',note,
       [r'\hat y=f(x)',r'\hat y=f(x)+\beta v',rf'\hat y=Q_{{{q}}}(Y\mid |X-x|\le {h})',r'\hat y=Q_{0.5}(Y\mid |X-x|\le h)'][mode],metrics,['x','v','y','f','βv','Вес'],zip(x,v-v.mean() if mode==1 else v,y,a,b,r),**window,points=np.c_[x,y,np.zeros(len(x))],lines=[curve('f',x,a)])


def irls(rng,t,e,ridge):
    x=np.linspace(-3,3,32)
    y=(rng.random(len(x))<expit(x)).astype(int)
    w=0
    rows=[]
    for i in range(t+1):
        p=expit(w*x)
        v=p*(1-p)
        rows.append([i,w,v.mean(),sum(np.logaddexp(0,w*x)-w*x*y)+ridge*w*w/2])
        step=((y-p)@x-ridge*w)/(v@(x*x)+ridge)
        if abs(step)<1e-7 or i==t:break
        w+=step
    return scene('Логит и меняющиеся веса','Свободный член равен нулю. Точки показывают метки. Ближе к p = 0,5 вес v растёт. В таблице шагов указана сумма потерь со штрафом.',
       r'v_i=p_i(1-p_i)',{'w':w,'Средний вес':v.mean()},['Шаг','w','Средний вес','Цель'],rows,activeRow=i,stepLimit=i if abs(step)<1e-7 else 8,points=np.c_[x,y,y],lines=[curve('Вероятность p',x,p),curve('Вес v',x,v)],
       historyTable=dict(title='Текущее приближение по объектам',columns=['x','y','s','p','Вес v','Рабочий ответ z'],rows=np.c_[x,y,w*x,p,v,w*x+(y-p)/v],active=15))


@register('X.23',30,leak=('Сохранение',.85,.1,1,.05),strength=('Импульс',.55,.1,1.5,.05))
def spike(rng,t,e,leak,strength):
    u=0;rows=[]
    for i in range(31):
        a=strength if i%2==0 else 0
        v=leak*u+a
        u=v if v<1 else 0
        rows.append([i,a,v,u,int(v>=1)])
    return scene('Накопление до порога','Линия соединяет значения до сброса. Пунктир до нуля отмечает сброс после достижения единицы. Вход ненулевой на чётных тактах.',
       r'u_t=\lambda v_{t-1}+I_t,\qquad v_t=(1-s_t)u_t',{'Такт':t,'До сброса':rows[t][2],'Выход':rows[t][-1],'После сброса':rows[t][3],'Срабатываний':sum(r[-1] for r in rows[:t+1])},['t','Вход','До сброса','После','Выход'],rows,active=t,links=[((i,v),(i,0)) for i,_,v,_,hit in rows if hit],lines=[curve('До сброса',range(31),np.array(rows)[:,2]),curve('Порог',[0,30],[1,1])],focus=[t,rows[t][2]])


@register('P.08',8,total=('Коэффициент a в y = ax',2,1,4,1))
def duplicate_columns(rng,t,e,total):
    grid=np.linspace(total/2-2,total/2+2,161)
    norm2=lambda z:z**2+(total-z)**2
    rows=[[u,total-u,u+(total-u),2*total,norm2(u)] for u in grid[::20]]
    u,v,_,_,cost=rows[t]
    return scene('Один прогноз, разные нормы',
        'Каждая строка X равна (x, x). Первая строка содержит две единицы, вторая — две двойки. Крест идёт по решениям с нулевой ошибкой. Высота креста показывает квадрат нормы весов.',
        r'\|w\|^2=w_1^2+(a-w_1)^2=2(w_1-a/2)^2+a^2/2',
        {'w₁':u,'w₂':v,'Квадрат нормы':cost,'RSS':0},
        ['w₁','w₂','Прогноз при x = 1','При x = 2','‖w‖²'],rows,active=t,
        lines=[curve('Квадрат нормы',grid,norm2(grid))],focus=[u,cost],axes=['Коэффициент w₁','Квадрат нормы'],
        caption=['Перераспределяем веса',f'Сумма {u:g} + ({v:g}) = {total}. Квадрат нормы {cost:g}. '+
                 ('Минимум достигается при равных весах.' if t==4 else 'Прогноз совпадает с ответом на обеих строках.')])


def _ridge_path(rng,rho):
    x=rng.normal(size=(36,3))
    x[:,1]=rho*x[:,0]+np.sqrt(1-rho*rho)*x[:,1]
    y=x[:,0]-x[:,1]+.3*x[:,2]+rng.normal(0,.5,len(x))
    xv=np.random.default_rng(7).normal(size=(400,3))
    xv[:,1]=rho*xv[:,0]+np.sqrt(1-rho*rho)*xv[:,1]
    yv=xv[:,0]-xv[:,1]+.3*xv[:,2]+np.random.default_rng(8).normal(0,.5,400)
    m,my=x.mean(0),y.mean()
    U,s,V=np.linalg.svd(x-m,full_matrices=False)
    taus=np.r_[0,np.exp(np.linspace(np.log(.01),np.log(1000),60))]
    rows=[]
    for tau in taus:
        w=V.T@((s/(s*s+tau))*(U.T@(y-my)))
        b=my-m@w
        rows.append([tau,np.mean((x@w+b-y)**2),np.mean((xv@w+b-yv)**2),np.linalg.norm(w),s*s@(1/(s*s+tau))])
    return np.array(rows),s


@register('03.13',35,view=('Показать',0,['Проекция и нормальная система','Сингулярное разложение','Ridge и LASSO','Ошибка от τ']),a=_line['a'],b=_line['b'],rho=_rho,rank=_rank,lam=('Штраф λ',.1,0,4,.01))
def linreg(rng,t,e,view,a,b,rho,rank,lam):
    """Lecture 09 slides 9–23 in one lesson: normal equations, SVD, ridge/LASSO, choosing τ."""
    if view==0:
        return dict(least(rng,min(t,7),e,a,b),stepLimit=7)
    if view==1:
        return svd(rng,t,e,rho,rank=rank,inverse=True)
    if view==2:
        return svd(rng,t,e,rho,lam=lam)
    rows,s=_ridge_path(rng,rho)
    k=min(t,len(rows)-1)
    best=int(np.argmin(rows[:,2]))
    lt=np.log10(np.maximum(rows[:,0],.005))
    return scene('Выбор коэффициента регуляризации','36 обучающих объектов и 400 контрольных. По горизонтали — lg τ. Ошибка на обучении растёт с τ, на контроле сначала падает, затем растёт. Эффективная размерность Σλⱼ/(λⱼ+τ) убывает от 3 к 0. Все решения получены из одного сингулярного разложения.',
        r'w_\tau=V\,\mathrm{diag}\!\left(\frac{\sqrt{\lambda_j}}{\lambda_j+\tau}\right)U^\top y,\qquad n_{\rm eff}=\sum_j\frac{\lambda_j}{\lambda_j+\tau}',
        {'τ':rows[k,0],'MSE обучения':rows[k,1],'MSE контроля':rows[k,2],'‖w‖':rows[k,3],'Эффективная размерность':rows[k,4],'Лучшее τ на контроле':rows[best,0]},
        ['τ','Обучение','Контроль','‖w‖','n_eff'],rows[::3],activeRow=k//3,
        comparison=dict(title='Ошибка от коэффициента регуляризации',lines=[curve('Обучение',lt,rows[:,1]),curve('Контроль',lt,rows[:,2])],bounds=[lt.min(),3,0,max(rows[:,2])*1.05],axes=['lg τ','MSE'],cursor=lt[k],focus=[lt[k],rows[k,2]]),
        lines=[curve('n_eff',lt,rows[:,4]),curve('‖w‖',lt,rows[:,3])],axes=['lg τ','Значение'],
        caption=['Увеличиваем τ',f'τ = {rows[k,0]:.3g}. Обучение {rows[k,1]:.3f}, контроль {rows[k,2]:.3f}, эффективная размерность {rows[k,4]:.2f}.'])


@register('03.14',10,view=('Показать',0,['Ньютон и Гаусс — Ньютон','IRLS для логистической регрессии']),method=('Шаг',0,['Гаусс — Ньютон','Ньютон']),initial=('Начало',1,-1,2,.1),ridge=('Штраф',.1,.01,2,.01))
def nonlinear(rng,t,e,view,method,initial,ridge):
    if view:
        return irls(rng,min(t,8),e,ridge)
    return newton(rng,t,e,method,initial)
