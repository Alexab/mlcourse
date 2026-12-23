import numpy as np
from scipy.special import expit, softmax
from . import register,scene,curve,field,cloud,points,require_binary

def _optimize_core(rng,t,e,eta,mode,shape,noise,batch,u,v,schedule=0,title='Спуск по поверхности потерь',cap=None):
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
    stochastic=mode in (1,2,3)
    # The 32 terms are eight copies of each sign combination. Their mean is Q.
    # Drawing with replacement keeps E(g)=grad Q and Var(g_j)=noise²/B.
    for i in range(t+1):
        g=grad(w)
        avg=.8*avg+.2*loss(w)
        sample=grad(w-eta*.8*speed if mode==3 else w)
        if stochastic:
            sample+=noise*rng.choice([-1.,1.],(32,2))[:batch].mean(0)
        history.append([i,*w,*g,loss(w),avg,*sample])
        diverged=np.linalg.norm(w)>10
        done=diverged or (not (stochastic and noise) and np.linalg.norm(g)<1e-6 and
                          (mode not in (2,3) or np.linalg.norm(speed)<1e-6))
        if i==t or done:break
        speed=(.8*speed if mode in [2,3] else 0)+sample
        if mode==4:speed/=np.array([max(.5,3*w[0]**2-2) if shape==2 else 1,a])+.5
        w=w-(eta*10/(10+i) if schedule else eta)*speed
        path.append(w.copy())
    metrics={'Итерация':i,'Q':loss(w),'Норма градиента':np.linalg.norm(g)}
    compare=None
    summary='Высота и цвет задают Q. На виде сверху крест отмечает параметры, стрелка — направление минус точного градиента, нажатие на карту задаёт старт. Оранжевый путь соединяет реальные шаги.'
    if stochastic:
        # Staircase for the completed full updates at exactly the same example budget.
        # Q itself is diagnostic and does not enter the stochastic updates.
        full=path[0].copy()
        budget=i*batch
        spent=[0];exact=[loss(full)]
        for j in range(1,budget//32+1):
            spent.extend([32*j]*2)
            full=full-eta*grad(full)
            exact.extend([exact[-1],loss(full)])
            if np.linalg.norm(full)>10:break
        finished=(len(spent)-1)//2
        if spent[-1]<budget and np.linalg.norm(full)<=10:
            spent.append(budget);exact.append(exact[-1])
        metrics.update({'Примеров':budget,'Полных шагов':finished,'Q полного метода':exact[-1],'EMA':avg})
        compare=dict(title='Потеря Q в зависимости от числа обработанных примеров',
                     axes=['Обработано примеров','Потеря Q'],bounds=[0,max(32,budget),0,max(.1,max(exact),max(row[5] for row in history))*1.06],
                     focus=[budget,loss(w)],markers=[[spent[-1],exact[-1]]],
                     lines=[curve(['','SGD','Инерция','Нестеров'][mode],np.repeat(np.arange(i+1)*batch,2)[1:],np.repeat(np.array(history)[:,5],2)[:-1]),
                            curve('Полный градиент',spent,exact)])
        summary+=' Пакет выбирается с возвращением. Для полного шага нужны 32 примера. На нижнем графике сравнивайте высоты при одном бюджете. Время реализации и вычисление Q для показа в бюджет не входят.'
        if np.linalg.norm(full)>10:summary+=' Полный метод вышел за радиус 10, его линия оборвана.'
    if mode in [2,3]:
        summary+=' Память β = 0,8. '+('Градиент пакета вычислен в точке упреждения.' if mode==3 else 'Градиент пакета вычислен при текущих весах.')
    if mode==4:
        summary+=' Диагональное демпфирование делит шаг по каждой оси на кривизну оврага.'
    if schedule:
        summary+=' Шаг убывает как η·10/(10+t).'
    if done:summary+=' Расчёт остановлен. '+('Точка вышла за радиус 10.' if diverged else 'Норма градиента меньше 10⁻⁶.')
    span=max(3.2,np.max(np.abs(path))*1.12)
    bounds=(-span,span,-span,span)
    trace=None
    if stochastic:
        # Distinguish the sampled direction from the accumulated velocity.
        old=.8*speed if mode in (2,3) else np.zeros(2)
        trace=dict(memory=old, gradient=sample, total=old+sample, eta=eta)
    kw=dict(caption=cap) if cap else {}
    return scene(title,summary,
        r'Q=\tfrac14(x^2-2)^2+4y^2' if shape==2 else rf'Q=(x^2+{a}y^2)/2',
        metrics,
        ['Шаг','x','y','∂x','∂y','Q','EMA','g₁ шага','g₂ шага'],history,active=i,focus=w,markers=[[u,v]],clickStart=['u','v'],heat=field(loss,bounds,n=49),continuous=True,
        stepLimit=i if done else 32,surface=np.array(history)[:,[1,2,5]],comparison=compare,vectorStep=trace,
        lines=[curve('Путь',*np.array(path).T)],links=[[w,w-g/max(1,np.linalg.norm(g))]],**kw)


@register('03.03',32,mode=('Метод',2,['Полный градиент','SGD · случайный пакет','Инерция (Momentum)','Нестеров']),eta=('Шаг η',.12,.01,.5,.01),noise=('Разброс градиента',0,0,1,.05),shape=('Поверхность',1,['Чаша','Овраг','Две впадины']),batch=('Мини-пакет B',1,1,32,1),u=('Начало x',-2,-3,3,.1),v=('Начало y',2,-3,3,.1))
def optimize(rng,t,e,mode,eta,noise,shape,batch,u,v):
    return _optimize_core(rng,t,e,eta,mode,shape,noise,batch,u,v,schedule=0,title='Спуск по поверхности потерь')


@register('03.04',32,mode=('Метод',4,['Полный градиент','SGD · случайный пакет','Инерция (Momentum)','Нестеров','Диагональное демпфирование']),eta=('Шаг η',.3,.01,.5,.01),schedule=('Расписание шага',0,['Постоянный η','Убывающий η·10/(10+t)']),shape=('Поверхность',1,['Чаша','Овраг','Две впадины']),noise=('Разброс градиента',.3,0,1,.05),batch=('Мини-пакет B',1,1,32,1),u=('Начало x',-2,-3,3,.1),v=('Начало y',2,-3,3,.1))
def lr_schedule(rng,t,e,mode,eta,schedule,shape,noise,batch,u,v):
    s=_optimize_core(rng,t,e,eta,mode,shape,noise,batch,u,v,schedule=schedule,title='Темп обучения и диагональное демпфирование')
    s['axes']=('Параметр x','Параметр y')
    q=s['metrics']['Q']
    s['caption']=['Обновляем параметры',f'Итерация {s["metrics"]["Итерация"]}: Q = {q:.4g}. ' + ('Убывающий шаг гасит шум у минимума.' if schedule else 'Диагональное демпфирование выравнивает шаги по осям.' if mode==4 else 'Сравните траекторию с демпфированием и расписанием.')]
    return s


@register('03.05 X.03',11,True,a=('Вес x₁',1,-3,3,.1),b=('Вес x₂',.7,-3,3,.1),c=('Сдвиг',0,-3,3,.1))
def boundary(rng,t,e,a,b,c):
    x,y,ids=points(rng,e,n=6)
    w=np.array([a,b])
    norm=np.linalg.norm(w)
    def score(u):
        z=u@w+c
        # A grid point exactly on the plane should stay a tie after rescaling.
        rounding=4*np.finfo(float).eps*(np.abs(u)@np.abs(w)+abs(c))
        return np.where(np.abs(z)<=rounding,0.,z)
    s=score(x)
    m=(2*y-1)*s
    i=t%len(y)
    d=m/norm if norm else np.full(len(m),np.nan)
    projection=x[i]-s[i]*w/(norm**2) if norm else x[i]
    return scene('Отступ объекта от границы решения','Круг — метка −1, квадрат — +1. Пунктир соединяет объект с его ортогональной проекцией. В последнем столбце дан ненормированный вес для выборки около границы.' if norm else 'Нулевой вектор не определяет нормаль. Расстояние не задано.',
        rf's={a}x_1+({b})x_2+({c})',{'M':m[i],'M / ‖w‖':d[i],'Ошибок и ничьих':np.sum(m<=0)},
        ['№','s','M','M / ‖w‖','exp(−|M|)'],zip(np.array(ids)+1,s,m,d,np.exp(-abs(m))),
        **cloud(x,y,ids,stepLimit=len(x)-1,active=i,dotParam='__t__',links=[[x[i],projection]],heat=field(lambda u:(score(u)>=0).astype(int))))


@register('03.07',25,True,mode=('Правило',0,['Перцептрон','Pocket','ADALINE']),xor=('Данные',1,['ИЛИ','XOR']),eta=('Шаг',.2,.05,1,.05),m=('Проверить отступ',-.5,-2,2,.1))
def perceptron(rng,t,e,mode,xor,eta,m):
    bx=np.array([[-1,-1],[-1,1],[1,-1],[1,1]])
    by=np.array([0,1,1,0 if xor else 1])
    x,y01,ids=points(rng,e,np.c_[bx,by])
    require_binary(y01)
    X=np.c_[x,np.ones(len(x))]
    y=2*y01-1
    w=np.zeros(3)
    best=w.copy()
    error=lambda v:int(sum(y*(X@v)<=0))
    log=[]
    for i in range(t+1):
        j=i%len(x)
        if error(w)<error(best):best=w.copy()
        log.append([i,ids[j]+1,*w,error(w),error(best)])
        if i==t:break
        val=X[j]@w
        if mode==2:w=w+eta*(y[j]-val)*X[j]
        elif y[j]*val<=0:w=w+eta*y[j]*X[j]
    if mode==1:w=best
    grid=np.linspace(-2,2,161)
    span=max(2.,float(np.max(np.abs(x)))+.4)
    return scene('Один объект за шаг','Нулевой отступ считаем нарушением. Pocket хранит лучший встреченный вектор. Перетаскивайте точки или меняйте их классы прямо на графике, чтобы сломать или восстановить линейную разделимость. Показатель «Логистическая» равен ln(1+e⁻ᴹ).',
        rf'L_{{hinge}}({m})={max(0,1-m):.3f}',{'Нарушений':error(w),'Перцептронная':max(0,-m),'Логистическая':np.logaddexp(0,-m),'Экспоненциальная':np.exp(-m),'Квадратичная':(1-m)**2},
        ['Шаг','Объект','w₁','w₂','b','Ошибки','Лучший'],log,activeRow=t,ids=ids,
        comparison=dict(title='Потери при заданном вручную отступе M',axes=['Отступ M','Потеря'],cursor=m,cursorParam='m',focus=[m,max(0,1-m)],lines=[
            curve('Перцептрон',grid,np.maximum(0,-grid)),curve('Hinge',grid,np.maximum(0,1-grid)),
            curve('Логистическая (ln)',grid,np.logaddexp(0,-grid)),curve('Логистическая (log₂)',grid,np.logaddexp(0,-grid)/np.log(2)),
            curve('Экспоненциальная',grid,np.exp(-grid)),curve('Квадратичная',grid,(1-grid)**2),curve('Отступ M',[m,m],[0,9])]),
        points=np.c_[x,y01],classNames=['−1','+1'],focus=x[j],bounds=[-span,span,-span,span],heat=field(lambda a:np.where(a@w[:2]+w[2]==0,-1,(a@w[:2]+w[2]>0).astype(int)),(-span,span,-span,span)))


@register('X.04',12,eta=('Шаг η',.1,.01,1,.01),y=('Класс',0,['−1','+1']),w1=('Начальный w₁',.5,-2,2,.1),w2=('Начальный w₂',0,-2,2,.1))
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
        focus=[m,L],active=t,lines=[curve('L',a,np.logaddexp(0,-a)),curve('σ(M) · вероятность верной метки',a,expit(a)),curve('dL/dM',a,-expit(-a)),curve('Касательная',m+np.array([-1,1]),L-z*np.array([-1,1]))])


@register('03.09',0,mode=('Преобразование',0,['Softmax','Независимые сигмоиды']),a=('Оценка A',.4,-3,3,.1),b=('Оценка B',1,-3,3,.1),c=('Оценка C',-.5,-3,3,.1))
def softmax_ovr(rng,t,e,mode,a,b,c):
    s=np.array([a,b,c])
    p=softmax(s) if mode==0 else expit(s)
    return scene('Три оценки',
        'Softmax нормирует выходы в распределение вероятностей с суммой 1. Независимые сигмоиды оценивают каждый класс отдельно, поэтому сумма может отличаться от 1.',
        r'p_j=e^{s_j}/\sum_k e^{s_k}' if mode==0 else r'p_j=\sigma(s_j)',
        {'Сумма':p.sum(),'Первый максимум':'ABC'[p.argmax()]},
        ['Класс','s','exp(s)','Оценка'],zip('ABC',s,np.exp(s),p),
        barScale=1,bars=list(zip('ABC',p)),
        caption=['Сравниваем оценки',f'Сумма выходов {p.sum():.3f}, максимум — класс {"ABC"[p.argmax()]}.'])


@register('03.10',10)
def roc_auc(rng,t,e):
    from sklearn.metrics import roc_curve,roc_auc_score
    y=np.array([0,1,0,1,0,0,1,1,1,0])
    scores=np.array([.02,.16,.29,.43,.48,.53,.62,.78,.85,.67])
    order=np.argsort(-scores)
    cursor_vals=[.92]+[float(scores[order[k]]) for k in range(len(scores))]
    threshold=cursor_vals[t]
    a=scores>=threshold
    fpr,tpr,_=roc_curve(y,scores)
    fp=int(sum(a&(y==0)));tp=int(sum(a&(y==1)))
    y_vis=y+.07*np.array([-1,1,0,-1,1,-1,0,1,-1,1])
    return scene('Порог, распределение баллов и ROC',
        'Сверху показана ROC-кривая, снизу — баллы объектов обоих классов. Двигайте вертикальный порог на нижнем графике, чтобы увидеть связь с точкой (FPR, TPR) и матрицей решений.',
        rf's\ge {threshold:.2f}',
        {'Порог s':cursor_vals[t],'TPR':tp/5,'FPR':fp/5,'AUC':roc_auc_score(y,scores)},
        ['Балл','Факт','Прогноз'],zip(scores,y,a.astype(int)),
        activeRow=int(order[t-1]) if t else None,
        axes=['Ложные тревоги, FPR','Полнота, TPR'],bounds=[-.04,1.04,-.04,1.04],
        lines=[curve('ROC',fpr,tpr),curve('Случайная',[0,1],[0,1])],focus=[fp/5,tp/5],
        observations=list(zip(scores,y,a.astype(int))),
        comparison=dict(title='Распределение баллов по классам (перетащите порог)',
                        axes=['Балл s(x)','Класс'],bounds=[0,1,-.3,1.3],
                        classNames=['Норма (0)','Отказ (1)'],
                        points=np.c_[scores,y_vis,y],
                        active=int(order[t-1]) if t else None,
                        cursor=cursor_vals[t],
                        cursorParam={'param':'__t__','values':cursor_vals},
                        lines=[]),
        caption=['Меняем порог',f'Порог {cursor_vals[t]:.2f}: FPR = {fp/5:.1f}, TPR = {tp/5:.1f}. Каждая ступень сдвигает лишь одну ось ROC.'])


@register('03.11',15,rho=('Сходство',.95,0,1,.01),alpha=('Доля L1',0,0,1,.05))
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
    return scene('Траектории коэффициентов','«Сходство» задаёт корреляцию первых двух признаков в распределении. На оси x показан десятичный логарифм λ. Крест отмечает первый вес. К половине MSE добавляем λR. Для чистого L2 учтена нормировка Ridge по числу объектов.',
      rf'R={alpha}\|w\|_1+{(1-alpha)/2:.3f}\|w\|^2',{'λ':lambdas[t],'Ненулевых':sum(abs(a[t,1:-1])>1e-6),'MSE контроля':a[t,-1]},
      ['λ','w₁','w₂','w₃','w₄','w₅','MSE'],rows,active=t,cursor=np.log10(lambdas[t]),cursorParam={'param':'__t__','values':[float(v) for v in np.log10(lambdas)]},focus=[np.log10(lambdas[t]),a[t,1]],lines=[curve(f'w{j}',np.log10(lambdas),a[:,j]) for j in range(1,6)])


LOSSES=[('Пороговая [M<0]',lambda m:(m<0).astype(float),lambda m:0*m,'—'),
        ('V: (1−M)₊ — SVM',lambda m:np.maximum(0,1-m),lambda m:-(m<1).astype(float),'метод опорных векторов, лекция 04'),
        ('H: (−M)₊ — Хебб',lambda m:np.maximum(0,-m),lambda m:-(m<0).astype(float),'перцептрон, 03.07'),
        ('L: log₂(1+e⁻ᴹ)',lambda m:np.logaddexp(0,-m)/np.log(2),lambda m:-expit(-m)/np.log(2),'логистическая регрессия, 03.08'),
        ('Q: (1−M)² — Фишер',lambda m:(1-m)**2,lambda m:-2*(1-m),'линейный дискриминант Фишера, лекция 06'),
        ('S: 2(1+eᴹ)⁻¹',lambda m:2*expit(-m),lambda m:-2*expit(-m)*expit(m),'нейронные сети, лекция 11'),
        ('E: e⁻ᴹ',lambda m:np.exp(-m),lambda m:-np.exp(-m),'AdaBoost, лекция 08')]


@register('03.06',6,m=('Отступ M',-.5,-3,3,.05))
def losses(rng,t,e,m):
    """Slide 20: approximations of the threshold loss and the methods they lead to."""
    k=min(t,len(LOSSES)-1)
    grid=np.linspace(-3,3,241)
    name,f,df,method=LOSSES[k]
    def slope(i,derivative):
        if (m==0 and i in (0,2)) or (m==1 and i==1):
            return 'нет'
        return float(derivative(np.array(m))) or 0.
    rows=[(n,float(g(np.array(m))),slope(i,d),me) for i,(n,g,d,me) in enumerate(LOSSES)]
    value=rows[k][2]
    derivative='не существует' if value=='нет' else f'{value:.3f}'
    formula=(r'H(M)=\max(0,-M)' if k==2 else r'\mathscr L(M)\ge[M<0]')
    return scene('Аппроксимации пороговой потери','Все кривые — функции отступа M. Аппроксимации кроме H лежат не ниже пороговой потери, но V и H имеют излом, а квадратичная Q растёт при M > 1. Шаг добавляет следующую аппроксимацию. При изломе или скачке производной нет. На графике верхняя граница равна 6, полное значение видно в таблице. Последний столбец показывает связь с методами курса.',
        formula+rf',\qquad M={m:g}',
        {'Текущая потеря':name,'Значение':rows[k][1],'Производная':rows[k][2],'Метод':method},
        ['Потеря','L(M)','L′(M)','Метод'],rows,activeRow=k,axes=['Отступ M','Потеря'],
        lines=[dict(curve(n,grid,np.minimum(g(grid),6)),color=i) for i,(n,g,d,me) in enumerate(LOSSES[:k+1])]+[curve('Отступ',[m,m],[0,6])],
        focus=[m,min(6,rows[k][1])],focusParam='m',cursor=m,cursorParam='m',
        caption=['Добавляем потерю',f'{name}: L({m:g}) = {rows[k][1]:.3f}. Производная — {derivative}. Метод — {method}.'])


@register('03.15',3,tau=('Регуляризация τ',.01,0,1,.01))
def combos(rng,t,e,tau):
    """Slide 48: a method is a set of choices. Four losses on the same data."""
    from sklearn.datasets import make_blobs
    from sklearn.linear_model import SGDClassifier
    import warnings
    X,y=make_blobs(n_samples=80,centers=2,cluster_std=1.2,random_state=0)
    X=(X-X.mean(0))/X.std(0)*1.4
    yy=2*y-1
    names=[('Перцептрон','perceptron'),('SVM (hinge)','hinge'),('Логистическая','log_loss'),('Квадратичная','squared_error')]
    fits=[]
    for title,loss in names:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            m=SGDClassifier(loss=loss,alpha=max(tau,1e-6),penalty='l2',max_iter=2000,tol=None,random_state=0,learning_rate='constant' if loss=='squared_error' else 'optimal',eta0=.01).fit(X,y)
        w,b=m.coef_[0],m.intercept_[0]
        M=yy*(X@w+b)
        fits.append((title,w,b,np.mean(M<=0)))
    k=min(t,3)
    title,w,b,err=fits[k]
    u=np.linspace(-4,4,2)
    lines=[curve(f[0],u,-(f[1][0]*u+f[2])/f[1][1]) for f in fits[:k+1] if abs(f[1][1])>1e-9]
    return scene('Метод = набор выборов','Одни и те же 80 точек, линейная модель и L2-регуляризатор. Меняется только функция потерь отступа. Все методы обучены стохастическим градиентом.',
        r'Q(w)=\frac1n\sum_{i=1}^n\mathscr L(M_i(w))+\tau\|w\|^2\to\min_w',
        {'Метод':title,'Доля ошибок':err,'‖w‖':np.linalg.norm(w)},
        ['Метод','w₁','w₂','b','Ошибки'],[(f[0],*f[1],f[2],f[3]) for f in fits],activeRow=k,
        points=np.c_[X,y],classNames=['−1','+1'],axes=['Признак 1','Признак 2'],lines=lines,
        heat=field(lambda a:(a@w+b>0).astype(int)),
        caption=['Меняем потерю',f'{title}: доля ошибок {err:.3f}.'])
