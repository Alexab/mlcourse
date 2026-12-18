import numpy as np
from . import register,scene,curve,field,cloud,points
from ..datasets import xy,table

@register('01.01',2, front=('Впереди, м',1.2,0,3,.05),left=('Слева, м',.65,0,2,.05),limit=('Порог правила',1.3,0,3,.05))
def robot(rng,t,e,front,left,limit):
    from sklearn.tree import DecisionTreeClassifier
    x,y=xy('robot2')
    codes,names=y.factorize(sort=True)
    X=x.to_numpy()
    depth=t+1
    model=DecisionTreeClassifier(max_depth=depth,random_state=3).fit(X[:3500],codes[:3500])
    pred=model.predict([[front,left]])[0]
    rule='Sharp-Right-Turn' if front<=limit else 'Move-Forward'
    actions={'Move-Forward':'Вперёд','Sharp-Right-Turn':'Резко вправо','Slight-Right-Turn':'Чуть вправо','Slight-Left-Turn':'Чуть влево'}
    select=np.flatnonzero((X[:,0]<3)&(X[:,1]<2))
    i=rng.choice(select,90,replace=False)
    splits=[]
    tree=model.tree_
    stack=[(0,0,3,0,2,1)]
    while stack:
        node,x0,x1,y0,y1,level=stack.pop()
        if tree.children_left[node]<0 or x1<=x0 or y1<=y0:continue
        h=tree.threshold[node]
        if tree.feature[node]==0:
            if x0<h<x1:splits.append([level,h,y0,h,y1])
            parts=[(x0,min(x1,h),y0,y1),(max(x0,h),x1,y0,y1)]
        else:
            if y0<h<y1:splits.append([level,x0,h,x1,h])
            parts=[(x0,x1,y0,min(y1,h)),(x0,x1,max(y0,h),y1)]
        for child,bounds in zip((tree.children_left[node],tree.children_right[node]),parts):
            stack.append((child,*bounds,level+1))
    return scene('Развилка у стены','Крест — текущий запрос. Фон показывает решение дерева. Синий пунктир отмечает новые вопросы дерева. Вдоль горизонтали отложено расстояние впереди, вдоль вертикали — слева. Контроль составляют последние 1 956 наблюдений.',
            r'f(x)=\operatorname{tree}(x_1,x_2)',{'Глубина':model.get_depth(),'Ваше правило':actions[rule],'Дерево':actions[names[pred]],'Правило на контроле':np.mean(y.iloc[3500:].to_numpy()==np.where(X[3500:,0]<=limit,'Sharp-Right-Turn','Move-Forward')),'Дерево на контроле':model.score(X[3500:],codes[3500:])},
            ['Метка','Решение','Объектов'],[(j,actions[n],sum(codes==j)) for j,n in enumerate(names)],
            splits=splits,depth=depth,classNames=[actions[n] for n in names],points=np.c_[X[i],codes[i]],focus=[front,left],heat=field(model.predict,(0,3,0,2)),lines=[dict(curve('Порог правила',[limit,limit],[0,2]),color=4)])


@register('01.02',4, data=('Задача',0,['Отказ станка','Состояние прибора','Мощность','Направление движения']), features=('Число признаков',2,1,6,1))
def features(rng,t,e,data,features):
    name=['ai4i','meter','power','robot4'][data]
    x,y=xy(name)
    view=x.iloc[t*8:t*8+8,:features]
    a=view.to_numpy().tolist()
    # Keep the factor order in the dataset. Show the selected eight rows in the chart as well.
    return scene('Что знал датчик до решения?', ['Type — категория изделия, Air temperature — температура воздуха в кельвинах. Machine failure равен 1 при отказе и 0 в остальных случаях. Коды причин отказа известны только после события.','Класс обозначен цифрой, но усреднять такие метки бессмысленно.','Мощность измеряется числом. Ошибка на 2 МВт отличается от ошибки на 20 МВт.','Четыре действия образуют множество классов.'][data],
                 rf'n={len(x)},\quad d={view.shape[1]},\quad n\cdot d={len(x)*view.shape[1]}',{'Объектов':len(x),'Выбрано признаков':view.shape[1],'Задача':'регрессия' if data==2 else 'классификация'},
                 [*view.columns,y.name],[row+[target] for row,target in zip(a,y.iloc[view.index])],
                 activeRow=0, preview=dict(first=t*8+1),
                 bars=[('Используемые',view.shape[1]),('Доступные',x.shape[1])])


@register('01.03',5, slope=('Наклон',.8,-1,2.5,.05),b=('Сдвиг',.2,-2,3,.1),noise=('Выброс',0,-4,4,.2))
def errors(rng,t,e,slope,b,noise):
    x=np.arange(6)
    y=x*.75+.5+rng.normal(0,.27,6)
    y[4]+=noise
    fit=x*slope+b
    r=y-fit
    return scene('Цена отклонения','Кольцо отмечает выбранное измерение. Ползунок «Выброс» сдвигает только пятую точку. Удвоение остатка увеличивает его квадрат в четыре раза.',
        rf'r_{{{t+1}}}\approx {y[t]:.4f}-({fit[t]:.2f})\approx {r[t]:.4f}',
        {'MAE':np.mean(abs(r)),'MSE':np.mean(r**2),'Остаток':r[t],'Доля суммы квадратов':r[t]**2/(r@r) if r@r else None},
        ['x','y','Прогноз','|r|','r²'],zip(x,y,fit,abs(r),r*r),
        points=np.c_[x,y,np.zeros(6)],links=[[[j,y[j]],[j,fit[j]]] for j in x],lines=[curve('Модель',x,fit),curve('Остаток',[t,t],[y[t],fit[t]])],active=t)


@register('01.04',11,sweep='d',d=('Степень полинома',1,1,12,1),n=('Число примеров',13,13,100,1),noise=('Шум',.3,0,1,.05),truth=('Чистая зависимость',0,['Скрыта','Показать']),sample=('Выборка',0,['Учебная','Случайная по варианту']),final=('Итоговая проверка',0,['Скрыта','Открыть после выбора']))
def generalize(rng,t,e,d,n,noise,truth,sample,final):
    if not sample:rng=np.random.default_rng(2)
    f=lambda x:np.sin(4*x)
    x=np.linspace(-1,1,n)
    y=f(x)+rng.normal(0,noise,n)
    u=np.linspace(-.995,.995,200)
    val=f(u)+rng.normal(0,noise,len(u))
    fits=[np.polynomial.Polynomial.fit(x,y,k) for k in range(1,13)]
    scores=[[k+1,np.mean((y-m(x))**2),np.mean((val-m(u))**2)] for k,m in enumerate(fits)]
    m=fits[d-1]
    test=np.random.default_rng(81459).uniform(-1,1,200)
    train,valid=np.array(scores).T[1:]
    degrees=np.arange(1,13)
    curve_x=np.linspace(-1,1,401)
    return scene('От прямой к полиному','Шаг увеличивает степень на единицу. Оранжевые квадраты показывают часть проверочных точек. Внизу сравните обе средние квадратичные ошибки (MSE). Рост ошибки валидации при падении ошибки обучения указывает на переобучение.',
        rf'\hat y=\sum_{{j=0}}^{{{d}}}w_jx^j',{'MSE обучения':scores[d-1][1],'MSE валидации':scores[d-1][2],'Контроль без шума':np.mean((m(test)-f(test))**2) if final else 'скрыт'},
        ['Степень','Обучение','Валидация'],scores,activeRow=d-1,classNames=['Обучение','Валидация'],points=np.r_[np.c_[x,y,np.zeros(n)],np.c_[u[::10],val[::10],np.ones(20)]],
        comparison=dict(title='Средняя квадратичная ошибка по степени полинома',lines=[curve('Обучение',degrees,train),curve('Валидация',degrees,valid)],
                        bounds=[1,12,0,max(1e-6,max(train),max(valid))*1.06],axes=['Степень полинома','MSE'],cursor=d,focus=[d,valid[d-1]],markers=[[d,train[d-1]]]),
        lines=[dict(curve('Степень '+str(d),curve_x,m(curve_x)),color=2)]+([dict(curve('Сигнал',curve_x,f(curve_x)),color=3)] if truth else []))


def ratio(a,b):
    return float(a/b) if b else None


@register('01.06',21,sweep='p',descending=True,p=('Порог',1.05,0,1.05,.05),cost=('Цена пропуска',8,1,50,1),source=('Пример',0,['12 наблюдений','AI4I · нулевой балл','AI4I · оценка по моменту']))
def metrics(rng,t,e,p,cost,source):
    if source:
        x,y=xy('ai4i')
        y=y.to_numpy().astype(bool)
        scores=np.zeros(len(y)) if source==1 else np.clip((x.iloc[:,4].to_numpy()-25)/50,0,1)
    else:
        y=np.array([0,0,0,1,0,0,1,0,0,1,1,1],bool)
        scores=np.array([.04,.1,.16,.24,.31,.36,.45,.48,.62,.68,.76,1.00])
    def counts(k):
        a=scores>=k
        return [int(np.sum(mask)) for mask in [y&a,~y&a,y&~a,~y&~a]]
    tp,fp,fn,tn=counts(p)
    recall=ratio(tp,tp+fn)
    prec=ratio(tp,tp+fp)
    grid=np.arange(22)/20
    counts_all=np.array([counts(k) for k in grid])
    # Between two scores no decision changes. At an observed score the
    # observation is still counted as positive, hence the jump to its right.
    values,ids=np.unique(scores,return_inverse=True)
    jumps=np.bincount(ids,weights=np.where(y,cost,-1))
    prices=np.r_[sum(~y),sum(~y)+np.cumsum(jumps)]
    cut=np.r_[0,np.repeat(values,2),1.05]
    explain='По горизонтали — порог, по вертикали — цена. Крест обозначает выбранный порог. В матрице строки задают факт, столбцы — решение.'
    return scene('Чему равна цена тревоги?',explain+' Условие тревоги — оценка не меньше порога. Пока порог остаётся в промежутке между соседними баллами, решения не меняются. В AI4I балл по моменту не калиброван.',
        rf'C={fp}+{cost}\cdot {fn}={fp+cost*fn}',
        {'Accuracy':(tp+tn)/len(y),'Precision':prec,'Recall':recall,'F1':ratio(2*tp,2*tp+fp+fn),'Цена':fp+cost*fn},
        ['Порог','TP','FP','FN','TN','Цена'],[[k,*row,row[1]+cost*row[2]] for k,row in zip(grid,counts_all)],active=round(p*20),
        observations=None if source else list(zip(scores,y,scores>=p)),
        cursor=p,matrix=[[tp,fn],[fp,tn]],matrixLabels=['Отказ','Норма'],matrixNames=[['TP','FN'],['FP','TN']],
        bounds=[0,1.05,0,max(prices)*1.06],lines=[curve('Цена решения',cut,np.repeat(prices,2))],focus=[p,fp+cost*fn])
