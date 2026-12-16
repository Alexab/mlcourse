import numpy as np
from . import register,scene,curve,field,cloud,points
from ..datasets import xy,table

@register('01.01',4, front=('Впереди, м',1.2,0,3,.05),left=('Слева, м',.65,0,2,.05),limit=('Порог правила',1.3,0,3,.05))
def robot(rng,t,e,front,left,limit):
    from sklearn.tree import DecisionTreeClassifier
    x,y=xy('robot2')
    codes,names=y.factorize(sort=True)
    X=x.to_numpy()
    depth=t+1
    model=DecisionTreeClassifier(max_depth=depth,random_state=3).fit(X[:3500],codes[:3500])
    pred=model.predict([[front,left]])[0]
    rule='Sharp-Right-Turn' if front<=limit else 'Move-Forward'
    select=np.flatnonzero((X[:,0]<3)&(X[:,1]<2))
    i=rng.choice(select,90,replace=False)
    return scene('Развилка у стены','Крест — текущий запрос. Фон показывает решение дерева. Контроль составляют последние 1 956 наблюдений.',
            r'f(x)=\operatorname{tree}(x_1,x_2)',{'Глубина':depth,'Ваше правило':rule,'Дерево':names[pred],'Правило на контроле':np.mean(y.iloc[3500:].to_numpy()==np.where(X[3500:,0]<=limit,'Sharp-Right-Turn','Move-Forward')),'Дерево на контроле':model.score(X[3500:],codes[3500:])},
            ['Метка','Решение','Объектов'],[(j,n,sum(codes==j)) for j,n in enumerate(names)],
            classNames=names.tolist(),points=np.c_[X[i],codes[i]],focus=[front,left],heat=field(model.predict,(0,3,0,2)),lines=[curve('Порог',[limit,limit],[0,2])])


@register('01.02',4, data=('Задача',0,['Отказ станка','Состояние прибора','Мощность','Направление движения']), features=('Число столбцов',2,1,6,1))
def features(rng,t,e,data,features):
    name=['ai4i','meter','power','robot4'][data]
    x,y=xy(name)
    view=x.iloc[t*8:t*8+8,:features]
    a=view.to_numpy().tolist()
    return scene('Что знал датчик до решения?', ['Признаки отказа TWF, HDF, PWF, OSF и RNF исключены. Это сведения о событии.','Класс обозначен цифрой, но усреднять такие метки бессмысленно.','Мощность измеряется числом. Ошибка на 2 МВт отличается от ошибки на 20 МВт.','Четыре действия образуют множество классов.'][data],
                 rf'X\in\mathcal{{X}}^{{{len(x)}\times {view.shape[1]}}}',{'Объектов':len(x),'Выбрано признаков':view.shape[1],'Задача':'регрессия' if data==2 else 'классификация'},
                 [*view.columns,y.name],[row+[target] for row,target in zip(a,y.iloc[view.index])],
                 bars=[('Используемые',view.shape[1]),('Доступные',x.shape[1])])


@register('01.03',5, slope=('Наклон',.8,-1,2.5,.05),b=('Сдвиг',.2,-2,3,.1),noise=('Выброс',0,-4,4,.2))
def errors(rng,t,e,slope,b,noise):
    x=np.arange(6)
    y=x*.75+.5+rng.normal(0,.27,6)
    y[4]+=noise
    fit=x*slope+b
    r=y-fit
    return scene('Цена отклонения','Пройдите по точкам стрелками. Удвоение остатка увеличивает его квадрат в четыре раза.',
        rf'r_{{{t+1}}}={y[t]:.2f}-({fit[t]:.2f})={r[t]:.2f}',
        {'MAE':np.mean(abs(r)),'MSE':np.mean(r**2),'Остаток':r[t]},
        ['x','y','Прогноз','|r|','r²'],zip(x,y,fit,abs(r),r*r),
        points=np.c_[x,y,np.zeros(6)],lines=[curve('Модель',x,fit),curve('Остаток',[t,t],[y[t],fit[t]])],active=t)


@register('01.04',9,d=('Степень полинома',3,1,12,1),n=('Число примеров',18,14,100,1),noise=('Шум',.3,0,1,.05),truth=('Раскрыть зависимость',0,['Нет','Да']))
def generalize(rng,t,e,d,n,noise,truth):
    f=lambda x:np.sin(4*x)
    x=np.linspace(-1,1,n)
    y=f(x)+rng.normal(0,noise,n)
    u=np.linspace(-.99,.99,101)
    val=f(u)+rng.normal(0,noise,len(u))
    fits=[np.polynomial.Polynomial.fit(x,y,k) for k in range(1,13)]
    scores=[[k+1,np.mean((y-m(x))**2),np.mean((val-m(u))**2)] for k,m in enumerate(fits)]
    m=fits[d-1]
    test=np.random.default_rng(81459).uniform(-1,1,200)
    return scene('Какую кривую выбрать?','Выберите степень по столбцу валидации. Последний шаг открывает ошибку относительно чистой зависимости на новых x. Повторный подбор по ней испортит независимость проверки.',
        rf'\hat y=\sum_{{j=0}}^{{{d}}}w_jx^j',{'MSE обучения':scores[d-1][1],'MSE валидации':scores[d-1][2],'Контроль без шума':np.mean((m(test)-f(test))**2) if t==9 else 'скрыт'},
        ['Степень','Обучение','Валидация'],scores,activeRow=d-1,classNames=['Обучение','Валидация'],points=np.r_[np.c_[x,y,np.zeros(n)],np.c_[u[::5],val[::5],np.ones(21)]],
        lines=[curve('Полином',u,m(u))]+([curve('Сигнал',u,f(u))] if truth else []))


def ratio(a,b):
    return float(a/b) if b else None


@register('01.05',5,p=('Порог',.5,0,1.05,.05),cost=('Цена пропуска',8,1,50,1),source=('Пример',0,['12 наблюдений','AI4I · нулевой балл','AI4I · оценка по моменту']))
def metrics(rng,t,e,p,cost,source):
    if source:
        x,y=xy('ai4i')
        y=y.to_numpy().astype(bool)
        scores=np.zeros(len(y)) if source==1 else np.clip((x.iloc[:,4].to_numpy()-25)/50,0,1)
    else:
        y=np.array([0,0,0,1,0,0,1,0,0,1,1,1],bool)
        scores=np.array([.04,.1,.16,.24,.31,.36,.45,.48,.62,.68,.76,.93])
    def counts(k):
        a=scores>=k
        return [int(np.sum(mask)) for mask in [y&a,~y&a,y&~a,~y&~a]]
    tp,fp,fn,tn=counts(p)
    recall=ratio(tp,tp+fn)
    prec=ratio(tp,tp+fp)
    grid=np.arange(22)/20
    counts_all=np.array([counts(k) for k in grid])
    explain=['Сначала зафиксируйте положительный класс — отказ.','TP — тревога при реальном отказе.','FP — ложная тревога.','FN — пропущенный отказ.','TN — корректное отсутствие тревоги.','Каждый пропуск стоит дороже ложной тревоги в указанное число раз.'][t]
    return scene('Чему равна цена тревоги?',explain+' Условие тревоги — оценка не меньше порога. Балл по моменту служит иллюстрацией, он не калиброван.',
        rf'C={fp}+{cost}\cdot {fn}={fp+cost*fn}',
        {'Accuracy':(tp+tn)/len(y),'Precision':prec,'Recall':recall,'F1':ratio(2*tp,2*tp+fp+fn),'Цена':fp+cost*fn},
        ['Порог','TP','FP','FN','TN','Цена'],[[k,*row,row[1]+cost*row[2]] for k,row in zip(grid,counts_all)],active=round(p*20),
        matrix=[[tp,fn],[fp,tn]],matrixLabels=['Отказ','Норма'],
        lines=[curve('Цена по порогу',grid,counts_all[:,1]+cost*counts_all[:,2])],focus=[p,fp+cost*fn])
