import numpy as np
from scipy.special import expit, softmax
from . import register,scene,curve,field,cloud,points,require_binary

@register('03.01 03.02',32,eta=('Шаг η',.12,.01,.5,.01),mode=('Метод',0,['Градиент','SGD','Momentum','Нестеров','Диагональное демпфирование']),shape=('Поверхность',1,['Чаша','Овраг','Две впадины']),noise=('Шум одного примера',.3,0,1,.05),batch=('Мини-пакет B',1,1,32,1),u=('Начало x',-2,-3,3,.1),v=('Начало y',2,-3,3,.1))
def optimize(rng,t,e,eta,mode,shape,noise,batch,u,v):
    a=1 if shape==0 else 8
    def loss(w):
        x,y=w.T
        return (.25*(x*x-2)**2 if shape==2 else .5*x*x)+.5*a*y*y
    def grad(w):
        x,y=w
        return np.array([x*(x*x-2) if shape==2 else x,a*y])
    w=np.array([u,v],dtype=float)
    speed=np.zeros(2)
    path=[w.copy()]
    history=[]
    avg=loss(w)
    for i in range(t+1):
        g=grad(w)
        avg=.8*avg+.2*loss(w)
        sample=grad(w-eta*.8*speed if mode==3 else w)
        if mode in [1,2,3]:
            # Same 32 independent perturbations for each step at every batch size.
            sample+=rng.normal(0,noise,(32,2))[:batch].mean(0)
        history.append([i,*w,*g,loss(w),avg,*sample])
        if i==t or np.linalg.norm(w)>10:break
        speed=(.8*speed if mode in [2,3] else 0)+sample
        if mode==4:speed/=np.array([max(.5,3*w[0]**2-2) if shape==2 else 1,a])+.5
        w=w-eta*speed
        path.append(w.copy())
    return scene('Траектория параметров',('Стохастический пример добавляет к Q случайную линейную функцию с нулевым средним. Последние столбцы показывают градиент пакета. ' if mode in [1,2,3] else '')+'Крест — текущая точка. Стрелка показывает направление локального спуска. Следите за шагом вдоль крутой оси. При выходе за радиус 10 расчёт останавливается.',
        r'Q=\tfrac14(x^2-2)^2+4y^2' if shape==2 else rf'Q=(x^2+{a}y^2)/2',
        {'Итерация':i,'Q':loss(w),'Норма градиента':np.linalg.norm(g),'EMA':avg},
        ['Шаг','x','y','∂x','∂y','Q','EMA','g₁ шага','g₂ шага'],history,active=i,focus=w,heat=field(loss),continuous=True,
        lines=[curve('Путь',*np.array(path).T)],links=[[w,w-g/max(1,np.linalg.norm(g))]])


@register('03.03 X.03',11,True,a=('Вес x₁',1,-3,3,.1),b=('Вес x₂',.7,-3,3,.1),c=('Сдвиг',0,-3,3,.1))
def boundary(rng,t,e,a,b,c):
    x,y,ids=points(rng,e,n=6)
    w=np.array([a,b])
    norm=np.linalg.norm(w)
    s=x@w+c
    m=(2*y-1)*s
    i=t%len(y)
    d=m/norm if norm else np.full(len(m),np.nan)
    projection=x[i]-s[i]*w/(norm**2) if norm else x[i]
    return scene('Чему равен отступ?','Штрих соединяет объект с его ортогональной проекцией. В последнем столбце дан ненормированный вес для выборки около границы.' if norm else 'Нулевой вектор не определяет нормаль. Расстояние не задано.',
        rf's={a}x_1+({b})x_2+({c})',{'M':m[i],'M / ‖w‖':d[i],'Ошибок и ничьих':np.sum(m<=0)},
        ['№','s','M','M / ‖w‖','exp(−|M|)'],zip(np.array(ids)+1,s,m,d,np.exp(-abs(m))),
        **cloud(x,y,ids,active=i,links=[[x[i],projection]],heat=field(lambda u:(u@w+c>=0).astype(int))))


@register('03.04',25,mode=('Правило',0,['Перцептрон','Pocket','ADALINE']),xor=('Данные',1,['ИЛИ','XOR']),eta=('Шаг',.2,.05,1,.05),m=('Проверить отступ',-.5,-2,2,.1))
def perceptron(rng,t,e,mode,xor,eta,m):
    x=np.array([[-1,-1],[-1,1],[1,-1],[1,1]])
    X=np.c_[x,np.ones(4)]
    y=np.array([-1,1,1,-1 if xor else 1])
    w=np.zeros(3)
    best=w.copy()
    error=lambda v:int(sum(y*(X@v)<=0))
    log=[]
    for i in range(t+1):
        j=i%4
        if error(w)<error(best):best=w.copy()
        log.append([i,j+1,*w,error(w),error(best)])
        if i==t:break
        val=X[j]@w
        if mode==2:w=w+eta*(y[j]-val)*X[j]
        elif y[j]*val<=0:w=w+eta*y[j]*X[j]
    if mode==1:w=best
    grid=np.linspace(-2,2,161)
    return scene('Один объект за шаг','Нулевой отступ считаем нарушением. Pocket хранит лучший встреченный вектор. На XOR не существует прямой, правильно разделяющей все четыре вершины.',
        rf'L_{{hinge}}({m})={max(0,1-m):.3f}',{'Нарушений':error(w),'Перцептронная':max(0,-m),'Логистическая':np.logaddexp(0,-m),'Экспоненциальная':np.exp(-m),'Квадратичная':(1-m)**2},
        ['Шаг','Объект','w₁','w₂','b','Ошибки','Лучший'],log,activeRow=t,
        comparison=dict(title='Потери при одном отступе M',focus=[m,max(0,1-m)],lines=[
            curve('Перцептрон',grid,np.maximum(0,-grid)),curve('Hinge',grid,np.maximum(0,1-grid)),
            curve('Логистическая',grid,np.logaddexp(0,-grid)),curve('Экспоненциальная',grid,np.exp(-grid)),
            curve('Квадратичная',grid,(1-grid)**2),curve('Отступ M',[m,m],[0,9])]),
        points=np.c_[x,(y+1)//2],focus=x[j],heat=field(lambda a:(a@w[:2]+w[2]>=0).astype(int),(-2,2,-2,2)))


@register('03.05 X.04',12,eta=('Шаг η',.1,.01,1,.01),y=('Класс',0,['−1','+1']),w1=('Начальный w₁',.5,-2,2,.1),w2=('Начальный w₂',0,-2,2,.1))
def logistic(rng,t,e,eta,y,w1,w2):
    y=2*y-1
    x=np.array([2,-1,1.])
    w=np.array([w1,w2,0.])
    rows=[]
    for i in range(t+1):
        m=y*(w@x)
        z=expit(-m)
        g=-y*x*z
        L=np.logaddexp(0,-m)
        rows.append([i,*w,m,L,*g])
        if i<t:w-=eta*g
    a=np.linspace(min(-4,m),max(4,m),141)
    return scene('Потеря меняется раньше ответа','Объект x = (2, −1). Третий параметр — свободный член. Произведение y и s уже учитывает класс. Сравните потерю и знак M после первого шага.',
        rf'M={y}\cdot({w@x:.4f}),\quad L=\ln(1+e^{{{-m:.4f}}})={L:.5f}',
        {'Отступ':m,'Потеря':L,'σ(−M)':z,'Ответ':'граница' if m==0 else 'верно' if m>0 else 'ошибка'},
        ['Шаг','w₁','w₂','b','M','L','∂w₁','∂w₂','∂b'],rows,
        focus=[m,L],active=t,lines=[curve('L',a,np.logaddexp(0,-a)),curve('σ',a,expit(a)),curve('dL/dM',a,-expit(-a)),curve('Касательная',m+np.array([-1,1]),L-z*np.array([-1,1]))])


@register('03.06',10,mode=('Задача',0,['Порог и ROC','Softmax','Независимые сигмоиды']),a=('Оценка A',.4,-3,3,.1),b=('Оценка B',1,-3,3,.1),c=('Оценка C',-.5,-3,3,.1))
def multi(rng,t,e,mode,a,b,c):
    if mode:
        s=np.array([a,b,c])
        p=softmax(s) if mode==1 else expit(s)
        return scene('Три оценки','Независимые бинарные ответы могут пересекаться. Нормировать их простым делением на сумму и применить softmax к исходным оценкам — разные операции.',
                     r'p_j=e^{s_j}/\sum_k e^{s_k}' if mode==1 else r'p_j=\sigma(s_j)',
                     {'Сумма':p.sum(),'Первый максимум':'ABC'[p.argmax()]},['Класс','s','exp(s)','Оценка'],zip('ABC',s,np.exp(s),p),bars=list(zip('ABC',p)))
    from sklearn.metrics import roc_curve,roc_auc_score
    y=np.array([0,1,0,1,0,0,1,1,1,0])
    scores=np.array([.02,.16,.29,.43,.48,.53,.62,.78,.85,.67])
    a=scores>=t/10
    fpr,tpr,_=roc_curve(y,scores)
    fp=sum(a&(y==0));tp=sum(a&(y==1))
    return scene('Движение по ROC','Точка меняется с порогом. Площадь характеризует ранжирование по всем порогам.',
        rf's\ge {t/10:.1f}',{'TPR':tp/5,'FPR':fp/5,'AUC':roc_auc_score(y,scores)},['Балл','Факт','Прогноз'],zip(scores,y,a.astype(int)),
        lines=[curve('ROC',fpr,tpr),curve('Случайная', [0,1],[0,1])],focus=[fp/5,tp/5])


@register('03.07',15,rho=('Сходство',.95,0,1,.01),alpha=('Доля L1',.5,0,1,.05))
def regularize(rng,t,e,rho,alpha):
    from sklearn.linear_model import ElasticNet, Ridge
    x=rng.normal(size=(90,5))
    x[:,1]=rho*x[:,0]+np.sqrt(1-rho**2)*x[:,1]
    y=1.5*x[:,0]+rng.normal(0,.35,90)
    lambdas=np.logspace(-3,.5,16)
    rows=[]
    for l in lambdas:
        m=ElasticNet(alpha=l,l1_ratio=alpha,max_iter=20000) if alpha else Ridge(alpha=60*l)
        m.fit(x[:60],y[:60])
        rows.append([l,*m.coef_,np.mean((m.predict(x[60:])-y[60:])**2)])
    a=np.array(rows)
    return scene('Траектории коэффициентов','Первые два столбца коррелируют. На оси x показан логарифм силы штрафа. Для чистого L2 учтена нормировка Ridge по числу объектов.',
      rf'R={alpha}\|w\|_1+{(1-alpha)/2:.3f}\|w\|^2',{'λ':lambdas[t],'Ненулевых':sum(abs(a[t,1:-1])>1e-6),'MSE контроля':a[t,-1]},
      ['λ','w₁','w₂','w₃','w₄','w₅','MSE'],rows,active=t,focus=[np.log10(lambdas[t]),a[t,1]],lines=[curve(f'w{j}',np.log10(lambdas),a[:,j]) for j in range(1,6)])
