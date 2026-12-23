import numpy as np
from sklearn.tree import DecisionTreeClassifier,DecisionTreeRegressor
from scipy.special import expit
from . import register,scene,curve,field,points,cloud,require_binary


class Stump:
    """Decision stump b(x)=s·sign(x_j−θ) chosen by the minimum weighted error N(b;W) (lecture 08, slide 12)."""
    def fit(self,x,target,sample_weight=None):
        w=np.full(len(target),1/len(target)) if sample_weight is None else np.asarray(sample_weight,float)
        best=None
        for j in range(x.shape[1]):
            v=np.unique(x[:,j])
            cuts=np.r_[v[0]-1,(v[1:]+v[:-1])/2,v[-1]+1]
            for c in cuts:
                h=np.where(x[:,j]>c,1,-1)
                for sign in (1,-1):
                    err=w@(sign*h!=target)
                    key=(round(err,12),j,c,-sign)
                    if best is None or key<best[0]:best=(key,j,c,sign)
        _,self.j,self.c,self.s=best
        return self
    def predict(self,x):
        return self.s*np.where(x[:,self.j]>self.c,1,-1)

@register('08.01',17,True,a=('Вес I',1,0,3,.1),b=('Вес II',1,0,3,.1),c=('Вес III',1,0,3,.1),mix=('Смешивание',0,['Постоянные веса','Зависит от x']))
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
      **cloud(x,y,ids,stepLimit=len(y)-1,active=i,dotParam='__t__',heat=field(lambda u:np.where(result(u)==0,-1,result(u)>0))))


def _boost_core(rng,t,e,kind,noise,lo,hi,allow_edits=False,title='Веса объектов на очередном шаге бустинга'):
    bx,by,_=points(rng,{},n=13)
    # Keep examples on both sides of any single axis-aligned cut.
    bx[[1,2,14,15]]=[[-1,1],[1,-1],[-1,-1],[1,1]]
    clean=by.copy()
    if noise:by[0]=1-by[0]
    if allow_edits:
        x,y,ids=points(rng,e,np.c_[bx,by])
        require_binary(y)
    else:
        x,y,ids=bx,by,list(range(len(by)))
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
                candidate=Stump().fit(x[sel],target[sel])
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
        else:m=Stump().fit(x,target,sample_weight=w)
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
            probe=Stump().fit(x,target,sample_weight=w)
            if w@(target!=probe.predict(x))>=.5-1e-10:
                status='Следующий пень не лучше случайного выбора'
                stop=True
    def classify(u):
        z=sum((a*m.predict(u) for a,m in models),start=np.zeros(len(u)))
        return np.where(abs(z)<1e-10,-1,z>0)
    extra={'ids':ids,'dotAction':'flip'} if allow_edits else {}
    return scene(title,status+'. Более крупное кольцо означает больший вес. '+('Нажмите на любую точку на графике, чтобы инвертировать её метку и проследить реакцию весов AdaBoost. ' if allow_edits else '')+'Для AdaBoost среднее exp(−M) равно произведению Z по шагам. Полосы показывают модуль отступа. Оранжевый цвет означает отрицательный отступ.'+(' В комитете голоса равны.' if kind else '')+(' Ползунки задают границы интервала.' if kind==1 else ''),
        rf'F_{{{len(models)}}}(x)=\sum_{{j=1}}^{{{len(models)}}} \alpha_j b_j(x)' if models else 'F_0(x)=0',
        {**({'Изменена метка':'да' if any(j<len(clean) and clean[j]!=v for j,v in zip(ids,y)) else 'нет'} if allow_edits else {}),
        'Пней':len(models),'Взвешенная ошибка':rounds[-1][2] if rounds else None,'Последний α':models[-1][0] if models else None,'Ошибок и ничьих':sum(M<=0),'Средняя exp(−M)':np.exp(-M).mean(),**({'Масса ошибок пня':sum(w[target!=models[-1][1].predict(x)])} if models and not kind else {})},
        ['№','y','F','M','Пень','Вес до','Вес далее'],zip([j+1 for j in ids],target,F,M,
            models[-1][1].predict(x) if models else [None]*len(x),previous if models else [None]*len(x),w),
        historyTable=dict(title='Обучение по раундам',columns=['Шаг','В выборке','Ошибка ε','α','Z','Среднее exp(−M)','Доля M ≤ 0'],rows=rounds),
        stepLimit=len(models) if stop else 14,points=np.c_[x,y],emphasis=w*len(w),heat=field(classify),marginBars=True,bars=[(str(ids[j]+1),M[j]) for j in np.argsort(M)],**extra)


@register('08.03 X.16',14,True,noise=('Шумовая метка',0,['Нет','Инвертировать']))
def adaboost(rng,t,e,noise):
    return _boost_core(rng,t,e,kind=0,noise=noise,lo=-2,hi=1,allow_edits=True,title='Веса объектов на очередном шаге бустинга')


@register('08.06',14,kind=('Алгоритм',1,['AdaBoost (для сравнения)','ComBoost · заданный интервал','ComBoost · перебор интервалов']),lo=('Нижняя граница',-2,-6,0,1),hi=('Верхняя граница',1,0,6,1),noise=('Шумовая метка',0,['Нет','Инвертировать']))
def comboost(rng,t,e,kind,lo,hi,noise):
    s=_boost_core(rng,t,e,kind=kind,noise=noise,lo=lo,hi=hi,allow_edits=False,title='Комитетный бустинг (ComBoost)')
    m=s['metrics']
    s['caption']=['Добавляем базовый классификатор',f'Пней {m["Пней"]}, ошибок и ничьих {m["Ошибок и ничьих"]}. '+(s['summary'].split('.')[0]+'.' if s['stepLimit']<14 and s['stepLimit']==t else 'Комитет голосует с равными весами.' if kind else 'Эталон AdaBoost.')]
    return s


@register('08.05',24,eta=('Темп',.3,.05,1,.05),depth=('Глубина',2,1,4,1),frac=('Доля подвыборки',1,.2,1,.1),kind=('Потеря',0,['Квадрат / 2','Логистическая']),search=('Длина шага',0,['α = 1','Поиск α_t']))
def gradient(rng,t,e,eta,depth,frac,kind,search):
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
        alpha=1.
        if search:
            # one-dimensional search of alpha_t on the original loss (slide 21, step 4)
            grid=np.linspace(0,8,321)[1:]
            lossf=(lambda g:np.mean(np.logaddexp(0,g)-g*y)) if kind else (lambda g:.5*np.mean((y-g)**2))
            alpha=grid[np.argmin([lossf(f+a*b) for a in grid])]
        if i<t:f+=eta*alpha*b
    loss=np.mean(np.logaddexp(0,f)-f*y) if kind else .5*(r@r)/len(x)
    return scene('Поправка к текущей функции','Точки — ответы y. При отборе части данных кольцами показана подвыборка для следующего дерева. MSE приближения — средний квадрат отклонения b от антиградиента по всем точкам. '+('Поправка относится к логиту F. Прогноз показан в шкале вероятности.' if kind else 'Прогноз равен F.'),
        rf'F_{{{t+1}}}=F_{{{t}}}+{eta}\cdot{alpha:.3g}\,b_{{{t+1}}}',{'−g при y=1, F=0':1-expit(0) if kind else 1.,'Потеря':loss,'α_t':alpha,'MSE приближения':np.mean((r-b)**2),'В подвыборке':len(idx)},
        ['x','y','F','−g','b','Новый F','Прогноз','После шага'],zip(x,y,f,r,b,f+eta*alpha*b,p,expit(f+eta*alpha*b) if kind else f+eta*alpha*b),points=np.c_[x,y,np.zeros(len(y))],pointRadius=3.2,emphasis=np.isin(np.arange(len(y)),idx).astype(int) if frac<1 else None,
        lines=[curve('Прогноз',x,p),curve('Антиградиент',x,r),curve('Поправка b',x,b),curve('После шага',x,expit(f+eta*alpha*b) if kind else f+eta*alpha*b)])


@register('08.07',24,d=('Степень модели',5,1,9,1),sigma=('Шум',.3,.05,1,.05))
def bias(rng,t,e,d,sigma):
    x=np.linspace(-1,1,24);u=np.linspace(-1,1,61)
    Y=np.sin(4*u)
    samples=[np.sin(4*x)+rng.normal(0,sigma,len(x)) for _ in range(25)]
    degs=np.arange(1,10)
    B,V=[],[]
    for dd in degs:
        F=np.array([np.polynomial.Polynomial.fit(x,yy,dd)(u) for yy in samples])
        if dd==d:fits=F
        B.append(np.mean((F.mean(0)-Y)**2));V.append(F.var(0).mean())
    a,v=B[d-1],V[d-1]
    B,V=np.array(B),np.array(V)
    return scene('Одно правило на разных выборках','Ожидаемая ошибка квадратичной потери на новой зашумлённой точке раскладывается на три части. Здесь средние оценены по 25 независимым обучениям.',
        r'\mathrm{MSE}=\mathrm{bias}^2+\mathrm{variance}+\sigma^2',
        {'Смещение²':a,'Разброс':v,'Шум²':sigma**2,'Сумма':a+v+sigma**2,'Прямой расчёт':np.mean((fits-Y)**2)+sigma**2},
        bounds=[-1.08,1.08,1.1*min(-1.,fits.min()),1.1*max(1.,fits.max())],
        lines=[curve('Истина',u,Y),curve('Средняя',u,fits.mean(0)),curve('Попытка',u,fits[t])],
        comparison=dict(title='Смещение² и разброс от степени модели',axes=['Степень','Ошибка'],cursor=d,
                        lines=[curve('Смещение²',degs,B),curve('Разброс',degs,V),curve('Сумма с шумом',degs,B+V+sigma**2)]))
