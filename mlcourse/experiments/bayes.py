import numpy as np
from scipy.integrate import trapezoid
from scipy.special import expit
from scipy.stats import norm,beta
from . import register,scene,curve,field,points,cloud,require_binary
from .neighbors import kernel,KERNELS

def decimal(x):
    mantissa,_,power=f'{x:.5g}'.partition('e')
    return mantissa+(rf'\cdot10^{{{int(power)}}}' if power else '')


@register('06.01 06.02 X.11',16,prior=('Доля B',.25,.01,.99,.01),cost=('Цена пропуска B',1,1,20,1),sigma=('Стандартное отклонение B',1,.3,2,.1))
def bayes(rng,t,e,prior,cost,sigma):
    q=-4+t/2
    x=np.linspace(-5,5,151)
    a=lambda z:(1-prior)*norm.pdf(z,-1)
    b=lambda z:prior*norm.pdf(z,1,sigma)
    p=b(q)/(a(q)+b(q))
    return scene('Один датчик, два решения','Графики — плотности с учётом долей классов. Ошибка при выборе B стоит 1. При равных ценах сравните оба решения. Затем увеличьте цену пропуска B и найдите участок, на котором ответы разошлись.',
        rf'P(B\mid x)\approx\frac{{{decimal(b(q))}}}{{{decimal(a(q))}+{decimal(b(q))}}}',
        {'x':q,'P(B|x)':p,'MAP':'B' if p>.5 else 'A','Минимум риска':'B' if cost*p>1-p else 'A','Порог':1/(cost+1)},
        ['Класс','Априорная','Плотность','Совместная','Риск выбора'],[['A',1-prior,norm.pdf(q,-1),a(q),cost*p],['B',prior,norm.pdf(q,1,sigma),b(q),1-p]],
        lines=[curve('πA · p(x|A)',x,a(x)),curve('πB · p(x|B)',x,b(x)),curve('Запрос',[q,q],[0,max(a(x).max(),b(x).max())])],
        cursor=q,cursorParam={'param':'__t__','values':[-4+i/2 for i in range(17)]},
        markers=[[q,a(q)],[q,b(q)]],barScale=cost,bars=[('Риск A',cost*p),('Риск B',1-p)])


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
    return scene('Накопление свидетельств в пользу класса','По 10 объектов на класс. Первый признак равен 1 у 3 объектов A и 8 объектов B. Второй встречается у 0 и 6. Равные априорные доли. Копии зависимы, модель считает их независимыми. Логарифм нуля здесь равен −∞.',
        rf'\hat p(1)=(m+{alpha})/(10+2\cdot {alpha})',
        {'P(B) после шага':rows[j][-1],'Итог P(B)':rows[-1][-1]},['Признак','P при A','P при B','log A','log B','P(B|x)'],rows,
        active=j,stepLimit=dup,barScale=1,bars=[(str(i+1)+' · '+row[0],row[-1]) for i,row in enumerate(rows)])


@register('06.04',11,h=('Ширина',.6,.1,2,.05),kind=('Ядро',4,KERNELS),adapt=('Окно',0,['Общее','Адаптивное']))
def density(rng,t,e,h,kind,adapt):
    x=np.r_[rng.normal(-1,.35,7),rng.normal(1.5,.6,5)]
    u=np.linspace(-6,6,481)
    widths=np.maximum(.05,np.sort(abs(x[:,None]-x),1)[:,3]) if adapt else np.full(len(x),h)
    f=kernel((u[None,:]-x[:,None])/widths[:,None],kind)/(len(x)*widths[:,None])
    return scene('Из точек возникает плотность','Кривая вклада одного наблюдения имеет площадь 1/n. В адаптивном режиме у каждого образца своя ширина по третьему другому соседу. Интеграл на конечном интервале приблизителен.',
        r'\hat p(x)=\sum_iK((x-x_i)/h_i)/(nh_i)',
        {'Высота пика':f.sum(0).max(),'Площадь на экране':trapezoid(f.sum(0),u),'Ширина выбранного':widths[t]},['x','h','Вклад при x = 0'],zip(x,widths,f[:,240]),active=t,
        lines=[curve('Оценка',u,f.sum(0)),curve('Вклад',u,f[t]),curve('Эталонная плотность',u,7/12*norm.pdf(u,-1,.35)+5/12*norm.pdf(u,1.5,.6))],points=np.c_[x,np.zeros((len(x),2))],dotParam='__t__')


def _lda_core(rng,t,e,mode,rho,lam,out,trim,with_tau=True,title='Две модели рассеяния'):
    # The paired LDA/QDA lessons must show exactly the same observations.
    rng=np.random.default_rng(42)
    sets=[]
    for j in [0,1]:
        a,b=rng.normal(size=(2,22))
        sets.append(np.c_[a+2*j-1,rho*(1-2*j)*a+np.sqrt(max(0,1-rho*rho))*b+.5*j])
    sets[0][0]+=out
    removed=np.zeros((2,22),bool)
    if trim:
        for i,v in enumerate(sets):
            center=v.mean(0)
            preliminary=np.cov(v.T,bias=True)+max(lam,1e-8)*np.eye(2)
            dist=np.sum(((v-center)@np.linalg.inv(preliminary))*(v-center),axis=1)
            removed[i,np.argsort(-dist,kind='stable')[:trim]]=True
    kept=[v[~mask] for mask,v in zip(removed,sets)]
    mu=np.array([v.mean(0) for v in kept])
    cov=np.array([np.cov(v.T,bias=True) for v in kept])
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
    # Independent clean validation, with the same population covariance.
    check=[]
    for j in (0,1):
        a,b=rng.normal(size=(2,200))
        check.append(np.c_[a+2*j-1,rho*(1-2*j)*a+np.sqrt(max(0,1-rho*rho))*b+.5*j])
    def accuracy(samples):
        if bad:return None
        return np.mean(score(np.vstack(samples)).argmax(0)==np.repeat([0,1],len(samples[0])))
    span=max(4.,float(np.max(np.abs(x)))+.3)
    selected=t//22
    pair=None if bad else score(x[t:t+1])[:,0]+np.log(.5)
    if mode==0 and not bad:
        w=np.linalg.solve(cov[0],mu[1]-mu[0])
        v=np.array([-w[1],w[0]])/np.linalg.norm(w)
        center=mu.mean(0)
        edge=lambda u:min((np.sign(d)*span-c)/d for d,c in zip(u,center) if abs(d)>1e-12)
        lines.append(curve('Граница LDA',*np.vstack([center-edge(-v)*v,center+edge(v)*v]).T))
        lines.append(curve('Единичная нормаль',*np.vstack([center,center+w/np.linalg.norm(w)]).T))
    summary=(('Кольца отмечают исключённые при второй оценке точки. ' if trim else '')+
             ('Матрица вырождена. Увеличьте добавку τ или ослабьте корреляцию.' if bad else
              'Нажмите на любую точку на графике для просмотра её оценок и матрицы класса. Эллипсы соответствуют единичному расстоянию Махаланобиса. На валидации 200 новых точек каждого класса.'))
    return scene(title,summary,
        r'g_c=\ln\pi_c-\tfrac12\ln|\Sigma_c|-\tfrac12D_c^2',
        {'g(A)':None if bad else pair[0],'g(B)':None if bad else pair[1],'Прогноз':None if bad else 'AB'[pair.argmax()],'Минимальное λᵢ':vals.min(),'κ(A)':np.linalg.cond(cov[0]) if not bad else None,'κ(B)':np.linalg.cond(cov[1]) if not bad else None,
         'Обучение':accuracy(sets),'Валидация':accuracy(check),'Класс точки':'AB'[selected],'Исключено':int(removed.sum())},
        ['Класс','μ₁','μ₂','Σ₁₁','Σ₁₂','Σ₂₂'],[['AB'[i],*m,s[0,0],s[0,1],s[1,1]] for i,(m,s) in enumerate(zip(mu,cov))],
        points=np.c_[x,np.repeat([0,1],22)],lines=lines,centers=mu,heat=None if bad else field(lambda z:score(z).argmax(0),(-span,span,-span,span)),
        matrix=cov[selected],emphasis=removed.ravel().astype(int),activeRow=selected,active=t,dotParam='__t__',
        comparison=_tau_curve(kept,sets,check,mode,lam) if with_tau else None)


@register('06.08',43,mode=('Ковариации',0,['Общая LDA','Свои QDA','Диагональные']),rho=('Корреляция',.7,-1,1,.05))
def lda_qda(rng,t,e,mode,rho):
    s=_lda_core(rng,t,e,mode,rho,lam=.05,out=0,trim=0,with_tau=False,title='Линейный и квадратичный дискриминанты')
    m=s['metrics']
    s['metrics']={k:m[k] for k in ('g(A)','g(B)','Прогноз','Обучение','Валидация','Класс точки')}
    s['caption']=['Изучаем дискриминант',f'Точка {t+1} (класс {m["Класс точки"]}): прогноз {m["Прогноз"] or "—"}. Обучение {m["Обучение"]:.2f}, валидация {m["Валидация"]:.2f}.' if m['Прогноз'] else 'Вырожденная матрица.']
    return s


@register('06.09',43,lam=('Добавка τ',.05,0,1,.01),rho=('Корреляция',.95,-1,1,.05),mode=('Ковариации',1,['Общая LDA','Свои QDA','Диагональные']),out=('Выброс',0,0,6,.25),trim=('Исключить из каждого класса',0,0,3,1))
def lda(rng,t,e,lam,rho,mode,out,trim):
    return _lda_core(rng,t,e,mode,rho,lam,out,trim,with_tau=True,title='Регуляризация ковариации и выбросы')


TAUS=np.r_[0,10**np.linspace(-3,0,10)]


def _tau_curve(kept,sets,check,mode,lam):
    mu=np.array([v.mean(0) for v in kept])
    base=np.array([np.cov(v.T,bias=True) for v in kept])
    if mode==0:base[:]=base.mean(0)
    if mode==2:base*=np.eye(2)
    def acc(cov,samples):
        if np.linalg.eigvalsh(cov).min()<1e-10:return np.nan
        z=np.vstack(samples)
        g=np.array([-.5*(np.linalg.slogdet(s)[1]+np.sum(((z-m)@np.linalg.inv(s))*(z-m),axis=1)) for m,s in zip(mu,cov)])
        return np.mean(g.argmax(0)==np.repeat([0,1],len(samples[0])))
    tr=[acc(base+tau*np.eye(2),sets) for tau in TAUS];va=[acc(base+tau*np.eye(2),check) for tau in TAUS]
    lg=np.log10(np.maximum(TAUS,1e-4))
    return dict(title='Доля верных ответов от добавки τ (τ = 0 слева)',axes=['lg τ','Доля верных'],cursor=float(np.log10(max(lam,1e-4))),cursorParam={'param':'lam','log10':True},
                lines=[curve('Обучение',lg,np.nan_to_num(tr)),curve('Валидация',lg,np.nan_to_num(va))])


@register('P.06',3,u=('Первый признак',.5,-2,2,.25),v=('Второй признак',.75,-2,2,.25))
def gaussian_lab(rng,t,e,u,v):
    # For A the observed rows are (-2,0), (0,2), for B (0,-2), (2,0).
    # At t=3 deliberately count feature 1 twice, as a counterexample.
    labels=['Только доли','Первый признак','Второй признак','Копия первого']
    score=np.log([.5,.5])
    sd=np.sqrt(1+1e-9)
    rows=[[labels[0],None,None,*score,.5]]
    for j in (1,2,3):
        q,mu=(v,[1,-1]) if j==2 else (u,[-1,1])
        density=norm.pdf(q,mu,sd)
        score+=np.log(density)
        rows.append([labels[j],*density,*score,expit(score[1]-score[0])])
    p=rows[t][-1]
    return scene('Изменение оценки класса B',
        'Сначала учитываем только доли классов. С каждым признаком прибавляем к оценке класса логарифм плотности в точке запроса. В последней строке повторяем первую координату, хотя она не даёт новых сведений.',
        r'g_c=\ln\pi_c+\sum_j \ln p(x_j\mid c),\quad P(B\mid x)=\sigma(g_B-g_A)',
        {'Оценка A':rows[t][3],'Оценка B':rows[t][4],'P(B|x)':p,'Класс':'B' if p>.5 else 'A'},
        ['Шаг','Плотность A','Плотность B','gA','gB','P(B|x)'],rows,active=t,
        bars=[(row[0],row[-1]) for row in rows],barScale=1,activeBar=t,
        caption=[labels[t],f'Вероятность B по модели {p:.4f}. '+[
            'Пока данные запроса не учитывались.', 'Сравните плотности при средних −1 и 1.',
            'Теперь средние 1 и −1. Здесь остановится solve для двух признаков.',
            'Повторное слагаемое может даже изменить выбранный класс.'][t]])


def _ru(text):
    import re
    return re.sub(r'(?<=\d)\.(?=\d)',',',text)


def _parzen_data():
    r=np.random.default_rng(3)
    a=np.r_[r.normal([-1,0],.8,(30,2)),r.normal([1.6,1.8],.45,(12,2))]
    b=r.normal([1.2,-.6],.9,(40,2))
    return np.vstack([a,b]),np.repeat([0,1],[len(a),len(b)])


H_GRID=np.round(10**np.linspace(-1.3,.6,12),3)


def _parzen_gamma(x,y,u,h,kind,k,exclude=False):
    d=np.sqrt(((u[:,None,:]-x[None,:,:])**2).sum(-1))
    if exclude:np.fill_diagonal(d,np.inf)
    if k:
        width=np.sort(d,1)[:,k][:,None]   # h_k(u): distance to the (k+1)-th neighbour over the whole sample
    else:
        width=h
    r=d/np.maximum(width,1e-9)
    if kind==4:
        # A common factor cancels in classification. Keep the nearest vote
        # representable even when every Gaussian density would underflow.
        square=r**2
        w=np.exp(-.5*(square-square.min(axis=1,keepdims=True)))
    else:
        w=kernel(r,kind)
    return np.c_[w[:,y==0].sum(1),w[:,y==1].sum(1)]


@register('06.05',11,kind=('Ядро',4,KERNELS),window=('Окно',0,['Фиксированное h','По соседям h_k(x)']),k=('Соседей k',8,1,40,1))
def parzen_bayes(rng,t,e,kind,window,k):
    x,y=_parzen_data()
    h=H_GRID[t]
    kk=k if window else 0
    loo=[]
    for hh in H_GRID:
        g=_parzen_gamma(x,y,x,hh,kind,0,True)
        loo.append(np.mean(g.argmax(1)!=y))
    g=_parzen_gamma(x,y,x,h,kind,kk,True)
    err=np.mean(g.argmax(1)!=y)
    def vote(z):
        return _parzen_gamma(x,y,z,h,kind,kk).argmax(1)
    best=H_GRID[int(np.argmin(loo))]
    log_h=np.log10(H_GRID)
    lines=[curve('Фиксированное окно',log_h,loo)]
    if window:
        lines.append(curve(f'По соседям, k = {kk}',log_h,np.full_like(log_h,err)))
    note=(f'Фон для k = {kk}, ошибка {err:.3f}. ' if window else '')
    return scene('Парзеновский классификатор',
        '82 объекта двух классов, у класса A два сгущения. Фон показывает класс с большей суммой голосов. При равенстве выбираем A. Шаг перемещает указатель по кривой фиксированного окна.',
        r'a(x)=\arg\max_y\sum_{i:y_i=y}K\Big(\frac{\rho(x,x_i)}{'+(r'h_k(x)' if window else 'h')+r'}\Big)',
        {'h':None if window else h,'k':kk or None,'LOO':err,'Без голосов (LOO)':int((g.sum(1)==0).sum()),
         'Лучшая h по LOO':best},
        ['h','LOO при h'],list(zip(H_GRID,loo)),activeRow=t,
        points=np.c_[x,y],classNames=['A','B'],heat=field(vote,(-4,4,-4,4)),
        comparison=dict(title='Ошибка скользящего контроля LOO(h)',axes=['lg h','LOO'],cursor=float(log_h[t]),
                        cursorParam={'param':'__t__','values':log_h.tolist()},lines=lines),
        caption=['Сравниваем окна',_ru(note+f'При фиксированной ширине h = {h:g} ошибка {loo[t]:.3f}. Минимум на сетке при h = {best:g}.')])



QDA_CASES=[
 ('Сферы с равными дисперсиями',[[-1.5,0],[1.5,0]],[np.eye(2),np.eye(2)],[.5,.5]),
 ('Эллипсы одной формы',[[-1.2,-.8],[1.2,.8]],[[[1.5,.9],[.9,1]]]*2,[.5,.5]),
 ('Разные априорные вероятности',[[-1.5,0],[1.5,0]],[np.eye(2),np.eye(2)],[.85,.15]),
 ('Разные ковариации: кривая',[[-1.5,0],[1.5,0]],[np.eye(2)*.5,[[2,0],[0,.6]]],[.5,.5]),
 ('Разные ковариации: гипербола',[[0,-1.2],[0,1.2]],[[[2.5,0],[0,.4]],[[.4,0],[0,2.5]]],[.5,.5]),
 ('Вложенные классы: эллипс',[[0,0],[0,0]],[np.eye(2)*.4,np.eye(2)*3],[.5,.5])]


@register('06.07',5)
def qda_cases(rng,t,e):
    name,mu,cov,prior=QDA_CASES[t]
    mu=np.array(mu,float);cov=np.array(cov,float)
    def g(z):
        return np.array([np.log(prior[i])-.5*np.linalg.slogdet(cov[i])[1]-.5*np.sum(((z-mu[i])@np.linalg.inv(cov[i]))*(z-mu[i]),1) for i in range(2)])
    theta=np.linspace(0,2*np.pi,101)
    lines=[]
    for i in range(2):
        vals,vec=np.linalg.eigh(cov[i])
        for r in (1,2):
            lines.append(dict(curve(f'{"AB"[i]}: уровень {r}σ',*(mu[i][:,None]+r*(vec*np.sqrt(vals))@np.array([np.cos(theta),np.sin(theta)]))),color=2+i))
    A=.5*(np.linalg.inv(cov[1])-np.linalg.inv(cov[0]))
    kind='прямая' if np.allclose(A,0) else ('эллипс' if np.all(np.linalg.eigvalsh(A)>0) or np.all(np.linalg.eigvalsh(A)<0) else 'гипербола или пара прямых' if np.linalg.det(A)<0 else 'парабола')
    rows=[(i+1,c[0],'да' if i==t else '') for i,c in enumerate(QDA_CASES)]
    return scene('Шесть случаев двух нормальных классов','Классы с известными нормальными плотностями. Фон — оптимальное байесовское решение, линии — уровни плотностей в 1σ и 2σ.',
        r'\ln\lambda_AP_A p(x|A)=\ln\lambda_BP_B p(x|B)',
        {'Случай':name,'P(A)':prior[0],'P(B)':prior[1],'Граница':kind},
        ['№','Конфигурация','Сейчас'],rows,activeRow=t,
        points=np.c_[mu,[0,1]],lines=lines,heat=field(lambda z:g(z).argmax(0),(-5,5,-5,5),n=90),bounds=[-5,5,-5,5],
        caption=['Меняем конфигурацию',name+': граница — '+kind+'.'])


@register('06.10',2,frac=('Доля загрязнения',.1,0,.4,.02),seed=('Выборка',0,0,9,1))
def contamination(rng,t,e,frac,seed):
    r=np.random.default_rng(int(seed))
    n=50;m=int(round(frac*n))
    x=np.r_[r.normal(0,1,n-m),r.uniform(-20,20,m)]
    mu,sd=x.mean(),x.std()
    med=np.median(x);mad=np.median(abs(x-med))
    pi=norm.pdf(x,mu,sd)
    order=np.argsort(-pi);ps=pi[order]
    jumps=ps[:-1]-ps[1:]
    tail=max(1,n-int(np.argmax(jumps[n//2:])+n//2)-1)   # cut at the largest drop in the lower half
    keep=np.ones(n,bool);keep[order[n-tail:]]=False
    mu2,sd2=x[keep].mean(),x[keep].std()
    u=np.linspace(-20,20,401)
    lines=[curve('Нормальная оценка по всей выборке',u,norm.pdf(u,mu,sd)),curve('Истинная N(0, 1)',u,norm.pdf(u))]
    if t>=2:lines.append(curve('Оценка после отсева',u,norm.pdf(u,mu2,sd2)))
    rows=[('Среднее',mu,mu2),('Стандартное отклонение',sd,sd2),('Медиана',med,np.median(x[keep])),('Медиана абсолютных отклонений',mad,np.median(abs(x[keep]-np.median(x[keep]))))]
    return scene('Выбросы и цензурирование выборки',f'50 значений из N(0, 1), из них {m} заменены равномерными на [−20, 20]. Шаги: оценка по всей выборке, ранжирование правдоподобий, повторная оценка.',
        r'\pi_i=\varphi(x_i;\hat\theta),\quad \pi_{(1)}\ge\pi_{(2)}\ge\dots,\quad t^*=\arg\max_t(\pi_{(t)}-\pi_{(t+1)})',
        {'Загрязнённых':m,'Удалено':int((~keep).sum()) if t else None,'Среднее':mu,'Медиана':med,'Среднее после отсева':mu2 if t>=2 else None},
        ['Оценка','По всей выборке','После отсева'],rows,
        points=np.c_[x,np.zeros(n),(~keep).astype(int) if t else np.zeros(n)],lines=lines,bounds=[-20,20,0,.45],axes=['x','плотность'],
        comparison=dict(title='Правдоподобия по убыванию',axes=['Номер','π'],cursor=n-tail+.5,lines=[curve('π(t)',np.arange(1,n+1),ps)]) if t>=1 else None,
        caption=['Цензурируем выборку',_ru(['Среднее {:.3f} и разброс {:.2f} по всей выборке: выбросы раздувают оценку.'.format(mu,sd),'Отсортировали правдоподобия. Наибольший скачок отделяет {} объектов.'.format(tail),'После отсева среднее {:.3f}, разброс {:.2f} — близко к N(0, 1).'.format(mu2,sd2)][t])])


@register('06.11',3)
def bayes_summary(rng,t,e):
    from sklearn.naive_bayes import GaussianNB
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA,QuadraticDiscriminantAnalysis as QDA
    from sklearn.model_selection import cross_val_score
    x,y=_parzen_data()
    class Parzen:
        def fit(self,a,b):self.a,self.b=a,b;return self
        def predict(self,z):return _parzen_gamma(self.a,self.b,z,.6,4,0).argmax(1)
        def score(self,z,w):return np.mean(self.predict(z)==w)
        def get_params(self,deep=True):return {}
        def set_params(self,**k):return self
    def cv(m):
        from sklearn.model_selection import StratifiedKFold
        return np.mean([m.fit(x[a],y[a]).score(x[b],y[b]) for a,b in StratifiedKFold(5,shuffle=True,random_state=0).split(x,y)])
    models=[('Наивный байесовский (нормальный)',GaussianNB),('Парзеновское окно, h = 0,6',Parzen),('QDA',QDA),('LDA',LDA)]
    rows=[(name,'Произведение одномерных плотностей' if i==0 else 'Непараметрическая' if i==1 else 'Нормальная, свои Σ' if i==2 else 'Нормальная, общая Σ',cv(M())) for i,(name,M) in enumerate(models)]
    m=models[t][1]().fit(x,y)
    return scene('Четыре способа оценить плотность','Те же данные, что в 06.05. Каждый способ оценить p(x|y) даёт свой классификатор. Доля верных ответов — на пятикратном скользящем контроле.',
        r'a(x)=\arg\max_y\lambda_yP(y)\hat p(x\mid y)',{'Метод':rows[t][0],'Доля верных (CV)':rows[t][2]},
        ['Метод','Оценка плотности','Доля верных (CV)'],rows,activeRow=t,
        points=np.c_[x,y],heat=field(m.predict,(-4,4,-4,4)),
        caption=['Меняем оценку плотности',_ru(f'{rows[t][0]}: доля верных {rows[t][2]:.3f}.')])
