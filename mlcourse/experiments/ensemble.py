import numpy as np
from sklearn.tree import DecisionTreeClassifier,DecisionTreeRegressor
from scipy.special import expit
from . import register,scene,curve,field,points,cloud,require_binary

@register('08.01 X.18',17,True,a=('Вес I',1,0,3,.1),b=('Вес II',1,0,3,.1),c=('Вес III',1,0,3,.1),mix=('Смешивание',0,['Постоянные веса','Зависит от x']))
def voting(rng,t,e,a,b,c,mix):
    x,y,ids=points(rng,e)
    def votes(x):
        return np.sign(np.c_[x[:,0],x[:,1],x[:,0]-x[:,1]+.3])
    def weights(x):
        z=np.tile(np.array([a,b,c],dtype=float),(len(x),1))
        if mix:
            z[:,0]*=expit(3*x[:,0]);z[:,1]*=expit(-3*x[:,0])
        return z
    def result(x):
        z=(votes(x)*weights(x)).sum(1)
        return np.where(abs(z)<1e-12,0.,z)
    i=t%len(y)
    local=weights(x)[i]
    return scene('Голоса трёх моделей','Каждый голос равен +1 или −1 вне границы. Знаки берём у x₁, x₂ и x₁ − x₂ + 0,3. В режиме смеси вес I умножаем на σ(3x₁), вес II на σ(−3x₁), вес III оставляем как есть. При нуле композиция воздерживается.',
      rf'F(x_{{{ids[i]+1}}})={result(x)[i]:.3f}',{'Ошибки или отказы':sum(result(x)*(2*y-1)<=0),'Голос':result(x)[i],**({'Вес I здесь':local[0],'Вес II здесь':local[1],'Вес III здесь':local[2],'Средний голос':result(x)[i]/sum(local) if sum(local)>0 else None} if mix else {})},['№','I','II','III','F'],[[j+1,*v,z] for j,v,z in zip(ids,votes(x),result(x))],
      **cloud(x,y,ids,stepLimit=len(y)-1,active=i,heat=field(lambda u:np.where(result(u)==0,-1,result(u)>0))))


@register('08.02 08.05 X.16',14,kind=('Алгоритм',0,['AdaBoost','ComBoost · заданный интервал','ComBoost · перебор интервалов']),noise=('Шумовая метка',0,['Нет','Инвертировать']),lo=('Нижняя граница',-2,-6,0,1),hi=('Верхняя граница',1,0,6,1))
def adaboost(rng,t,e,kind,noise,lo,hi):
    x,y,_=points(rng,{},n=13)
    # Keep examples on both sides of any single axis-aligned cut.
    x[[1,2,14,15]]=[[-1,1],[1,-1],[-1,-1],[1,1]]
    if noise:y[0]=1-y[0]
    target=2*y-1
    w=np.full(len(y),1/len(y));F=np.zeros(len(y))
    models=[]
    rounds=[]
    status='Готов к следующему шагу'
    chosen=None
    def select(margin,step):
        values=np.unique(margin)
        best=None
        for a in range(len(values)):
            for b in range(a,len(values)):
                sel=(margin>=values[a])&(margin<=values[b])
                candidate=DecisionTreeClassifier(max_depth=1,random_state=step).fit(x[sel],target[sel])
                pred=candidate.predict(x)
                # Compare committees on the same full training set. Prefer broader ties.
                key=(np.count_nonzero(margin+target*pred<=0),-int(sel.sum()),a,b)
                if best is None or key<best[0]:
                    best=(key,sel/sel.sum(),candidate,(values[a]-1,values[b]))
        return best[1:]
    for i in range(t):
        M=target*F
        if kind==1 and i:
            sel=(lo<M)&(M<=hi)
            if not sel.any():
                status='В интервале нет объектов';break
            w=sel/sel.sum()
        if kind==2:w,m,chosen=select(M,i)
        else:m=DecisionTreeClassifier(max_depth=1,random_state=i).fit(x,target,sample_weight=w)
        h=m.predict(x)
        err=w@(target!=h)
        if err>=.5-1e-10 and kind!=2:
            status='Нет преимущества над случайным выбором';break
        alpha=1 if kind else .5*np.log((1-err)/max(err,1e-12))
        if err<1e-12 and not kind:
            status='Нулевая ошибка. Для отображения принят предел ε = 10⁻¹²'
        previous=w.copy()
        models.append((alpha,m))
        F+=alpha*h
        z=float(w@np.exp(-alpha*target*h))
        rounds.append([i+1,np.count_nonzero(w),err,alpha,z if not kind else None,
                       np.mean(np.exp(-target*F)),np.mean(target*F<=0)])
        if not kind:
            w*=np.exp(-alpha*target*h);w/=sum(w)
            if err<1e-12:break
    M=target*F
    if kind==2:
        w,_,chosen=select(M,len(models))
        status=f'Следующий интервал ({chosen[0]:g}, {chosen[1]:g}]. Минимум ошибок с ничьими на обучении'
    elif kind:
        w=((lo<M)&(M<=hi)).astype(float) if t else np.ones(len(y))
        w/=max(1,sum(w))
    stop=not kind and bool(rounds) and rounds[-1][2]<1e-12
    if kind!=2 and not stop and len(models)<14:
        if not w.any():
            status='В интервале нет объектов'
            stop=True
        else:
            # Stop on the last meaningful frame, before the next weak learner fails.
            probe=DecisionTreeClassifier(max_depth=1,random_state=len(models)).fit(x,target,sample_weight=w)
            if w@(target!=probe.predict(x))>=.5-1e-10:
                status='Следующий пень не лучше случайного выбора'
                stop=True
    def classify(u):
        z=sum((a*m.predict(u) for a,m in models),start=np.zeros(len(u)))
        return np.where(abs(z)<1e-10,-1,z>0)
    return scene('За кем следит очередной пень?',status+'. Более крупное кольцо означает больший вес. Для AdaBoost среднее exp(−M) равно произведению Z по шагам. Полосы показывают модуль отступа. Оранжевый цвет означает отрицательный отступ.'+(' В комитете голоса равны.' if kind else '')+(' Ползунки задают границы интервала.' if kind==1 else ''),
        rf'F_{{{len(models)}}}(x)=\sum_{{j=1}}^{{{len(models)}}} \alpha_j b_j(x)' if models else 'F_0(x)=0',
        {'Пней':len(models),'Взвешенная ошибка':rounds[-1][2] if rounds else None,'Последний α':models[-1][0] if models else None,'Ошибок и ничьих':sum(M<=0),'Средняя exp(−M)':np.exp(-M).mean(),**({'Масса ошибок пня':sum(w[target!=models[-1][1].predict(x)])} if models and not kind else {})},
        ['№','y','F','M','Пень','Вес до','Вес далее'],zip(np.arange(1,len(x)+1),target,F,M,
            models[-1][1].predict(x) if models else [None]*len(x),previous if models else [None]*len(x),w),
        historyTable=dict(title='Обучение по раундам',columns=['Шаг','В выборке','Ошибка ε','α','Z','Среднее exp(−M)','Доля M ≤ 0'],rows=rounds),
        stepLimit=len(models) if stop else 14,points=np.c_[x,y],emphasis=w*len(w),heat=field(classify),marginBars=True,bars=[(str(j+1),M[j]) for j in np.argsort(M)])


@register('08.03 08.04',24,eta=('Темп',.3,.05,1,.05),depth=('Глубина',2,1,4,1),frac=('Доля подвыборки',1,.2,1,.1),kind=('Потеря',0,['Квадрат / 2','Логистическая']))
def gradient(rng,t,e,eta,depth,frac,kind):
    x=np.linspace(-3,3,44)
    y=np.sin(1.7*x)+rng.normal(0,.2,len(x))
    if kind:y=(y>0).astype(float)
    f=np.zeros_like(y)
    for i in range(t+1):
        p=expit(f) if kind else f
        r=y-p
        idx=rng.choice(len(x),int(len(x)*frac),replace=False)
        tree=DecisionTreeRegressor(max_depth=depth,random_state=i).fit(x[idx,None],r[idx])
        b=tree.predict(x[:,None])
        if i<t:f+=eta*b
    loss=np.mean(np.logaddexp(0,f)-f*y) if kind else .5*(r@r)/len(x)
    return scene('Поправка к текущей функции','Точки — ответы y. При отборе части данных кольцами показана подвыборка для следующего дерева. MSE приближения — средний квадрат отклонения b от антиградиента по всем точкам. '+('Поправка относится к логиту F. Прогноз показан в шкале вероятности.' if kind else 'Прогноз равен F.'),
        rf'F_{{{t+1}}}=F_{{{t}}}+{eta}\,b_{{{t+1}}}',{'Потеря':loss,'MSE приближения':np.mean((r-b)**2),'В подвыборке':len(idx)},
        ['x','y','F','−g','b','Новый F','Прогноз','После шага'],zip(x,y,f,r,b,f+eta*b,p,expit(f+eta*b) if kind else f+eta*b),points=np.c_[x,y,np.zeros(len(y))],pointRadius=3.2,emphasis=np.isin(np.arange(len(y)),idx).astype(int) if frac<1 else None,
        lines=[curve('Прогноз',x,p),curve('Антиградиент',x,r),curve('Поправка b',x,b),curve('После шага',x,expit(f+eta*b) if kind else f+eta*b)])


@register('X.17',24,d=('Степень модели',5,1,9,1),sigma=('Шум',.3,.05,1,.05))
def bias(rng,t,e,d,sigma):
    x=np.linspace(-1,1,24);u=np.linspace(-1,1,61)
    Y=np.sin(4*u)
    fits=np.array([np.polynomial.Polynomial.fit(x,np.sin(4*x)+rng.normal(0,sigma,len(x)),d)(u) for _ in range(25)])
    a=np.mean((fits.mean(0)-Y)**2);v=fits.var(0).mean()
    return scene('Одно правило на разных выборках','Ожидаемая ошибка квадратичной потери на новой зашумлённой точке раскладывается на три части. Здесь средние оценены по 25 независимым обучениям.',
        r'\mathrm{MSE}=\mathrm{bias}^2+\mathrm{variance}+\sigma^2',
        {'Смещение²':a,'Разброс':v,'Шум²':sigma**2,'Сумма':a+v+sigma**2},
        bounds=[-1.08,1.08,1.1*min(-1.,fits.min()),1.1*max(1.,fits.max())],
        lines=[curve('Истина',u,Y),curve('Средняя',u,fits.mean(0)),curve('Попытка',u,fits[t])])
