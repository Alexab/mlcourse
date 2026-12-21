import numpy as np
from scipy.stats import hypergeom
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from . import register,scene,curve,field,points,cloud,require_binary
from ..datasets import xy

@register('05.01 X.07',27,True,u=('Порог x₁',0,-3,3,.1),v=('Порог x₂',0,-3,3,.1),kind=('Правило',1,['Первое условие','Оба','Хотя бы одно','Шар радиуса 1']),c=('Цена FP',1,.1,5,.1))
def rule(rng,t,e,u,v,kind,c):
    x,y,ids=points(rng,e,n=14)
    require_binary(y)
    def pred(z,k):
        a,b=z[:,0]>k,z[:,1]>v
        return [a,a&b,a|b,((z-[k,v])**2).sum(1)<=1][kind]
    P=sum(y);N=len(y)-P
    def score(k):
        mask=pred(x,k)
        p=int(sum(y[mask]));n=int(sum(1-y[mask]))
        return [k,p,n,p/(p+n) if p+n else None,p-c*n,p/P-n/N,hypergeom.sf(p-1,len(y),P,p+n),
                hypergeom.pmf(p,len(y),P,p+n),np.sqrt(p)-np.sqrt(n)]
    r=score(u)
    grid=np.unique(np.r_[np.linspace(-3,3,25),u])
    rows=[score(k) for k in grid]
    theta=np.linspace(0,2*np.pi,81)
    rule_lines=[
        [curve(f'x₁ = {u:g}',[u,u],[-4,4])],
        [curve(f'x₁ = {u:g}',[u,u],[-4,4]),curve(f'x₂ = {v:g}',[-4,4],[v,v])],
        [curve(f'x₁ = {u:g}',[u,u],[-4,4]),curve(f'x₂ = {v:g}',[-4,4],[v,v])],
        [curve('Шар r = 1',u+np.cos(theta),v+np.sin(theta))],
    ][kind]
    return scene('Покрытие правила',[f'x₁ > {u:g}. Второй порог пока не используется.',f'x₁ > {u:g} и x₂ > {v:g}.',f'x₁ > {u:g} или x₂ > {v:g}.',f'Расстояние до ({u:g}, {v:g}) не больше единицы. Перетаскивайте крест центра прямо на графике.'][kind]+' Цветные кольца отмечают покрытие. Класс B положительный. Перетаскивайте перекрестие правила прямо на графике.',
        rf'p-Cn={r[1]}-{c}\cdot {r[2]}={r[4]:.3f}',
        {'p':r[1],'n':r[2],'Precision':r[3],'J':r[5],'p-value':r[6]},
        ['Порог','p','n','Точность','p−Cn','J','p-value','Ровно p','√p−√n'],rows,**cloud(x,y,ids,
        heat=field(lambda a:pred(a,u).astype(int)),emphasis=pred(x,u).astype(int),stepLimit=len(y)-1,active=t%len(y),dotParam='__t__',activeRow=int(np.where(grid==u)[0][0]),
        focus=[u,v],focusParam='u' if kind==0 else ['u','v'],lines=rule_lines,
        inset=[(z[2],z[1]) for z in rows],insetFocus=[r[2],r[1]]))


def impurity(y,kind):
    if not len(y):return 0.
    p=np.bincount(y)/len(y)
    # Gini uncertainty in the lecture normalisation: 4q(1−q) for two classes.
    return 2*(1-p@p) if kind==0 else 0.-sum(p[p>0]*np.log2(p[p>0]))


@register('X.10',6,root=('Первый порог',3,1,7,1),left=('Слева порог y',1,0,3,1),right=('Справа порог y',2,0,3,1),kind=('Критерий',0,['Джини','Энтропия']),xor=('Данные',0,['Восемь объектов','XOR']))
def tree(rng,t,e,root,left,right,kind,xor):
    if xor:
        x=np.array([1,1,8,8])
        z=np.array([0,3,0,3])
        y=np.array([0,1,1,0])
    else:
        x=np.arange(1,9)
        z=np.array([0,2,1,3,0,3,1,2])
        y=np.array([0,0,0,1,1,1,1,0])
    n=len(x)
    def split(k):
        a,b=y[x<=k],y[x>k]
        g=impurity(y,kind)-len(a)/n*impurity(a,kind)-len(b)/n*impurity(b,kind)
        return [k, len(a)-sum(a),sum(a),len(b)-sum(b),sum(b),g]
    rows=[split(k) for k in range(1,8)]
    def leaf(u):
        return np.where(u[:,0]<root+.5,(u[:,1]>left+.5).astype(int),2+(u[:,1]>right+.5).astype(int))
    data=np.c_[x,z]
    leaves=leaf(data)
    cls=[int(np.mean(y[leaves==i])>.5) if (leaves==i).any() else -1 for i in range(4)]
    pred=lambda u:np.array(cls)[leaf(u)]
    a,b=y[x<=t+1],y[x>t+1]
    levels=[]
    for threshold in range(4):
        code=(x>root).astype(int)+2*(z>threshold)
        residual=sum(len(y[code==j])*impurity(y[code==j],kind)/n for j in range(4))
        levels.append([threshold,*np.bincount(code,minlength=4),rows[root-1][-1],
                       impurity(y,kind)-residual-rows[root-1][-1],impurity(y,kind)-residual])
    return scene('От порога к четырём листьям','Цвет фона — большинство в листе, серый означает пустой лист. Критерий в таблице измеряет только первое разбиение. Стрелками сравнивайте кандидатов. При равенстве голосов выбирается A.',
        rf'\Delta I_{{k={t+1}}}={impurity(y,kind):.3f}-\frac{{{len(a)}}}{{{n}}}\cdot {impurity(a,kind):.3f}-\frac{{{len(b)}}}{{{n}}}\cdot {impurity(b,kind):.3f}',
        {'Прирост корня':rows[root-1][-1],'Лучший k':'все равны' if xor else max(rows,key=lambda a:a[-1])[0],'Ошибок':sum(pred(data)!=y),'Кандидат k':t+1,'ΔI кандидата':rows[t][-1]},
        ['k','A слева','B слева','A справа','B справа','ΔI'],rows,
        points=np.c_[x,z,y],heat=field(pred,(0,9,-1,4)),activeRow=t,lines=[curve('Корень',[root+.5]*2,[-1,4]),curve('Слева',[0,root+.5],[left+.5]*2),curve('Справа',[root+.5,9],[right+.5]*2)],cursor=t+1.5,activeBar=t,
        historyTable=dict(title='Один порог y на весь второй уровень · варианты для выбранного корня',
                          columns=['Порог y','0 ↙','1 ↘','2 ↖','3 ↗','Δ корня','Δ уровня','Δ всего'],
                          rows=levels,active=left if left==right else -1),
        tree=[f'x < {root+.5:g}',f'y ≤ {left+.5:g}',f'y ≤ {right+.5:g}',*['AB–'[i] for i in cls]],bars=[(str(r[0]),r[-1]) for r in rows])


def _depth_curves(x,y,u,v,alpha):
    ds=np.arange(1,11)
    trees=[DecisionTreeClassifier(max_depth=d,ccp_alpha=alpha,random_state=42).fit(x,y) for d in ds]
    return [curve('Обучение',ds,[t.score(x,y) for t in trees]),curve('Валидация',ds,[t.score(u,v) for t in trees])]


@register('05.07',depth=('Глубина',10,1,10,1),alpha=('Усечение α',0,0,.2,.001),final=('Итоговый тест',0,['Скрыт','Открыть после выбора']))
@register('05.08',34,n=('Деревьев',10,1,35,1),depth=('Глубина',5,1,10,1),m=('Признаков на узел',1,1,2,1),boot=('Строки',1,['Все','Бутстрэп']),alpha=('Усечение α',0,0,.2,.005),final=('Итоговый тест',0,['Скрыт','Открыть после выбора']))
def forest(rng,t,e,depth,alpha,final,n=None,m=None,boot=None):
    from sklearn.datasets import make_moons
    from sklearn.model_selection import train_test_split
    x,y=make_moons(220,noise=.31,random_state=8)
    x,u,y,v=train_test_split(x,y,random_state=2,stratify=y)
    u,test_x=u[:30],u[30:]
    v,test_y=v[:30],v[30:]
    if n is None:
        tree=DecisionTreeClassifier(max_depth=depth,ccp_alpha=alpha,random_state=42).fit(x,y)
        d=tree.tree_
        mask=d.children_left<0
        count=tree.get_n_leaves()
        risk=d.impurity[mask]@d.weighted_n_node_samples[mask]/len(x)
        train,val=tree.score(x,y),tree.score(u,v)
        return scene('Размер дерева после усечения','Фон показывает класс в листе. Точки — обучающие объекты. Значение риска R определяется примесью Джини. Полосы показывают долю верных ответов. Откройте тест только после выбора штрафа по 30 строкам валидации.',
            rf'R_\alpha(T)={risk:.5f}+{alpha:g}\cdot {count}={risk+alpha*count:.5f}',
            {'Листьев':count,'R':risk,'Штраф':alpha*count,'Обучение':train,'Валидация':val,'Тест':tree.score(test_x,test_y) if final else 'скрыт'},
            ['Лист','Строк','Джини','Вклад в R'],[[i+1,d.n_node_samples[k],d.impurity[k],d.impurity[k]*d.n_node_samples[k]/len(x)] for i,k in enumerate(np.flatnonzero(mask))],
            points=np.c_[x,y],heat=field(tree.predict,(-2,3,-2,2),n=112),classNames=['A','B'],
            stepLimit=0,barScale=1,bars=[('Обучение',train),('Валидация',val)],
            comparison=dict(title=f'Доля верных ответов по глубине при α = {alpha:g}',axes=['Глубина','Доля верных'],cursor=depth,cursorParam='depth',lines=_depth_curves(x,y,u,v,alpha)))
    model=RandomForestClassifier(n_estimators=n,max_depth=depth,max_features=m,bootstrap=bool(boot),ccp_alpha=alpha,random_state=42).fit(x,y)
    j=t%n
    tree=model.estimators_[j]
    idx=model.estimators_samples_[j]
    return scene('Один голос и весь лес','Фон — решение леса. Кольца показывают объекты, отобранные для текущего дерева. Кратность можно увидеть по размеру. На валидации 30 объектов. Зафиксируйте параметры перед открытием итоговых 25. Подбор по тесту лишает его независимости.',
        rf'p_B(x)=\frac{{1}}{{{n}}}\sum_j p_{{B,j}}(x)',
        {'Дерево':j+1,'Уникальных строк':len(np.unique(idx)),'Валидация дерева':tree.score(u,v),'Валидация леса':model.score(u,v),'Первый вопрос':(f'x{tree.tree_.feature[0]+1} ≤ {tree.tree_.threshold[0]:.3f}' if tree.tree_.feature[0]>=0 else 'нет, один лист'),'Тест леса':model.score(test_x,test_y) if final else 'скрыт','Обучение':model.score(x,y)},
        ['Дерево','Листья','Обучение','Валидация'],[(i+1,a.get_n_leaves(),a.score(x,y),a.score(u,v)) for i,a in enumerate(model.estimators_)],
        points=np.c_[x,y],heat=field(model.predict,(-2,3,-2,2)),activeRow=j,stepLimit=n-1,emphasis=np.bincount(idx,minlength=len(y)),
        barScale=1,bars=[('Обучение',model.score(x,y)),('Валидация',model.score(u,v))])


@register('X.08',23,miss=('Доля пропусков',.25,0,.9,.05),mode=('Маршрутизация',0,['Резерв z > 0','Подобрать порог z','Смешать обе ветви']))
def missing(rng,t,e,miss,mode):
    x=rng.normal(size=24)
    z=x+rng.normal(0,.35,24)
    hide=rng.random(24)<miss
    known=~hide
    target=x>0
    # Hidden x is available only for measuring the discrepancy in this experiment.
    if not known.any():
        return scene('Нет полных строк','Уменьшите долю пропусков. Для подбора порога и долей ветвей нужны известные x.',
                     r'n_{\rm known}=0',{'Пропуски':len(x)},points=np.c_[x,z,hide])
    right=target[known].mean()
    threshold=0.
    reverse=False
    if mode==1:
        values=np.unique(z[known])
        grid=np.r_[np.nextafter(values[0],-np.inf),(values[1:]+values[:-1])/2,values[-1]]
        # Include the two constant predictions as well as both orientations.
        threshold,reverse=min(((a,b) for a in grid for b in (False,True)),
            key=lambda p:np.count_nonzero(((z[known]>p[0])^p[1])!=target[known]))
    alt=(z>threshold)^reverse
    q=np.where(hide,right if mode==2 else alt,target).astype(float)
    # Fixed child probability estimates keep the effect of routing isolated.
    p=(1-q)*.1+q*.8
    decision=p>.5
    info='Ветвь 0 даёт вероятность B 0,1. Ветвь 1 даёт 0,8. Истинный x скрытых строк открыт только для сверки. '
    if mode==2:
        info+='При пропуске смешиваем два прогноза по частотам ветвей среди полных строк.'
        formula=r'P(B)=0{,}1(1-q)+0{,}8q'
    else:
        info+='В отсутствие x применяем резервный вопрос. '+('Порог и ориентация подобраны по известным x.' if mode else 'Порог равен нулю.')
        formula=r'q=[z'+(r'\le ' if reverse else '>')+f'{threshold:.4g}'+r']\quad\text{при пропуске}'
    return scene('Два способа пройти через пропуск',info,formula,
        {'Пропуски':int(hide.sum()),'Доля ветви 1':right,'Расхождения решений':int((decision!=target).sum()),'Согласие на полных':np.mean(alt[known]==target[known]) if mode!=2 else None,'Совпало при пропуске':np.mean(decision[hide]==target[hide]) if hide.any() else None},
        ['x для сверки','z','Пропуск','Вес ветви 1','P(B)','Класс'],
        zip(x,z,hide.astype(int),q,p,np.where(decision,'B','A')),active=t,points=np.c_[x,z,hide],
        classNames=['Известен x','Скрыт x'],barScale=1,emphasis=hide.astype(int),bars=[('Вклад ветви 0',.1*(1-q[t])),('Вклад ветви 1',.8*q[t])])


def _ru(text):
    import re
    return re.sub(r'(?<=\d)\.(?=\d)',',',text)


def _h(P,N,p,n):
    """−ln of the hypergeometric probability of the cover (p, n)."""
    from scipy.special import gammaln
    c=lambda a,b:gammaln(a+1)-gammaln(b+1)-gammaln(a-b+1)
    return -(c(P,p)+c(N,n)-c(P+N,p+n))


def _ent(q):
    q=np.clip(q,1e-12,1-1e-12)
    return -q*np.log2(q)-(1-q)*np.log2(1-q)


def _igain(P,N,p,n):
    l=P+N;m=p+n
    left=m/l*_ent(p/m) if m else 0.
    right=(l-m)/l*_ent((P-p)/(l-m)) if l>m else 0.
    return _ent(P/l)-left-right


CRITERIA=['p/(p+n)','p − n','p − 5n','p/P − n/N','p/(n+1)','−ln h','IGain·ℓ','√p − √n']


def _criteria(P,N,p,n):
    return [p/(p+n) if p+n else 0,p-n,p-5*n,p/P-n/N,p/(n+1),_h(P,N,p,n),_igain(P,N,p,n)*(P+N),np.sqrt(p)-np.sqrt(n)]


PAIRS=[((50,0),(100,50)),((50,9),(5,0)),((100,0),(140,20))]


@register('05.02',2,True,mode=('Пара правил',0,['Пары слайда','Своя пара']),eps=('ε',.1,.01,.5,.01),delta=('δ',.05,.01,.3,.01),I0=('Порог −ln h',10,1,40,1),p1=('p₁',60,0,200,1),n1=('n₁',5,0,100,1),p2=('p₂',120,0,200,1),n2=('n₂',30,0,100,1))
def pn_plane(rng,t,e,mode,p1,n1,p2,n2,eps,delta,I0):
    P,N=200,100
    a,b=PAIRS[t] if not mode else ((int(p1),int(n1)),(int(p2),int(n2)))
    ca,cb=_criteria(P,N,*a),_criteria(P,N,*b)
    rows=[(name,x,y,'равны' if abs(x-y)<1e-9 else ('первое' if x>y else 'второе')) for name,x,y in zip(CRITERIA,ca,cb)]
    ps=np.arange(0,P+1)
    # Boundary of statistical regularities: the largest n with −ln h ≥ I0 for each p.
    stat=[]
    for q in ps:
        good=[m for m in range(0,N+1) if _h(P,N,q,m)>=I0 and q/(q+m if q+m else 1)>P/(P+N)]
        stat.append(max(good) if good else np.nan)
    stat=np.array(stat,float)
    lines=[curve('ε: n = εp/(1−ε)',ps,ps*eps/(1-eps)),curve('δ: p = δℓ',[delta*(P+N)]*2,[0,N]),
           curve(f'−ln h = {I0:g}',ps[~np.isnan(stat)],stat[~np.isnan(stat)]),curve('Пропорция выборки n/p = N/P',ps,ps*N/P)]
    same=[r[0] for r in rows if r[3]=='равны']
    return scene('Плоскость (p, n)','P = 200 своих и N = 100 чужих объектов. Ось p вправо, n вверх: хорошие правила справа внизу. Перетаскивайте две точки правил прямо на плоскости (p, n) и сравнивайте их по восьми критериям.',
        rf'E=\frac{{n}}{{p+n}}\le{eps:g},\quad D=\frac{{p}}{{\ell}}\ge{delta:g}',
        {'Правило 1 (p, n)':f'{a[0]}, {a[1]}','Правило 2 (p, n)':f'{b[0]}, {b[1]}','Информативность 1 (−ln h)':ca[5],'Неразличимы по':', '.join(same) or 'ни одному',
         'Правило 1 — ε,δ-закономерность':'да' if a[1]<=eps*sum(a) and a[0]>=delta*(P+N) else 'нет',
         'Правило 2 — ε,δ-закономерность':'да' if b[1]<=eps*sum(b) and b[0]>=delta*(P+N) else 'нет'},
        ['Критерий','Правило 1','Правило 2','Лучше'],rows,activeRow=0,classNames=['Правило 1','Правило 2'],
        points=np.array([[a[0],a[1],0],[b[0],b[1],1]]),pointDragParams=dict(params=[['p1','n1'],['p2','n2']],activate={'mode':1}),
        lines=lines,axes=['p','n'],bounds=[0,P,0,N],
        caption=['Сравниваем пару',f'Правила ({a[0]}, {a[1]}) и ({b[0]}, {b[1]}) неразличимы по критериям: '+(', '.join(same) or 'ни одному')+'. Для любой простой свёртки можно подобрать такой контрпример.'],stepLimit=0 if mode else 2)


def _search_data():
    r=np.random.default_rng(5)
    x=r.uniform(-3,3,(160,2))
    inside=(x[:,0]>-1)&(x[:,0]<1.8)&(x[:,1]>-.5)
    y=(r.random(160)<np.where(inside,.85,.12)).astype(int)
    return x,y


def _greedy(x,y,steps):
    """Greedy/“gradient” synthesis of an interval conjunction by the statistical criterion."""
    P=int(y.sum());N=len(y)-P
    cuts=[np.r_[-np.inf,np.unique(np.round(x[:,j],1)),np.inf] for j in range(2)]
    box=np.array([[-np.inf,np.inf],[-np.inf,np.inf]])
    def cover(b):return ((x[:,0]>=b[0,0])&(x[:,0]<=b[0,1])&(x[:,1]>=b[1,0])&(x[:,1]<=b[1,1]))
    def score(b):
        m=cover(b);p=int(y[m].sum());n=int(m.sum()-p)
        return (_h(P,N,p,n) if p/(p+n if p+n else 1)>P/len(y) else 0.),p,n
    hist=[(0,'пустая конъюнкция',*score(box)[1:],score(box)[0],'—')]
    for step in range(1,steps+1):
        best=None
        for j in range(2):
            for side in range(2):
                for c in cuts[j]:
                    b=box.copy();b[j,side]=c
                    if b[j,0]>=b[j,1] or np.array_equal(b,box):continue
                    s=score(b)
                    if best is None or s[0]>best[0][0]+1e-12:best=(s,b,j,side,c)
        if best is None or best[0][0]<=hist[-1][4]+1e-9:
            break
        (val,p,n),box,j,side,c=best
        name=f'x{j+1} {"≥" if side==0 else "≤"} {c:g}' if np.isfinite(c) else f'убрать границу x{j+1}'
        hist.append((step,_rule_text(box),p,n,val,name))
    return box,hist,cover(box)


def _rule_text(b):
    parts=[]
    for j in range(2):
        lo,hi=b[j]
        if np.isfinite(lo) and np.isfinite(hi):parts.append(f'{lo:g} ≤ x{j+1} ≤ {hi:g}')
        elif np.isfinite(lo):parts.append(f'x{j+1} ≥ {lo:g}')
        elif np.isfinite(hi):parts.append(f'x{j+1} ≤ {hi:g}')
    return ' ∧ '.join(parts) or 'пустая конъюнкция'


@register('05.04',6)
def conj_search(rng,t,e):
    x,y=_search_data()
    _,full_hist,_=_greedy(x,y,6)
    max_step=len(full_hist)-1
    box,hist,mask=_greedy(x,y,min(t,max_step))
    lines=[]
    lo=[max(v,-3.2) for v in box[:,0]];hi=[min(v,3.2) for v in box[:,1]]
    lines=[curve('Граница правила',[lo[0],hi[0],hi[0],lo[0],lo[0]],[lo[1],lo[1],hi[1],hi[1],lo[1]])]
    last=hist[-1]
    return scene('Жадный синтез конъюнкции','160 объектов, класс B (основной) сосредоточен в прямоугольнике. Каждый шаг выбирает одну модификацию — добавить или сдвинуть границу по одному признаку — с наибольшей информативностью −ln h. Поиск останавливается, когда улучшений нет.',
        r'R(x)=[\text{пустая конъюнкция}]' if last[1]=='пустая конъюнкция' else rf'R(x)=[{last[1]}]',{'Шаг':last[0],'p':last[2],'n':last[3],'−ln h':last[4],'Последняя модификация':last[5]},
        ['Шаг','Правило','p','n','−ln h','Модификация'],hist,activeRow=len(hist)-1,
        **cloud(x,y,list(range(len(y))),emphasis=mask.astype(float),lines=lines),stepLimit=max_step,
        caption=['Модифицируем правило',_ru(f'Шаг {last[0]}: {last[5]}. Правило выделяет p = {last[2]} своих и n = {last[3]} чужих, −ln h = {last[4]:.1f}.')])


def _iris():
    from sklearn.datasets import load_iris
    d=load_iris()
    return d.data[:,2:4],d.target


def _leaf_rules(tree,names):
    t=tree.tree_;out=[]
    def walk(k,conds):
        if t.children_left[k]<0:
            counts=t.value[k][0]*t.n_node_samples[k]/t.value[k][0].sum()
            out.append((' ∧ '.join(conds) or 'всегда',names[int(np.argmax(counts))],int(t.n_node_samples[k]),*[int(round(c)) for c in counts]))
            return
        f=['PL','PW'][t.feature[k]];th=t.threshold[k]
        walk(t.children_left[k],conds+[f'{f} ≤ {th:.2f}'])
        walk(t.children_right[k],conds+[f'{f} > {th:.2f}'])
    walk(0,[])
    return out


IRIS=['setosa','versicolor','virginica']


@register('05.05',2,criterion=('Критерий',0,['Энтропия','Джини']))
def iris_tree(rng,t,e,criterion):
    x,y=_iris()
    tree=DecisionTreeClassifier(max_depth=t+1,criterion=['entropy','gini'][criterion],random_state=0).fit(x,y)
    rules=_leaf_rules(tree,IRIS)
    d=tree.tree_
    lines=[]
    def walk(k,box):
        if d.children_left[k]<0:return
        f,th=d.feature[k],d.threshold[k]
        if f==0:lines.append(curve('Разрез',[th,th],box[2:]))
        else:lines.append(curve('Разрез',box[:2],[th,th]))
        lb=list(box);rb=list(box)
        if f==0:lb[1]=th;rb[0]=th
        else:lb[3]=th;rb[2]=th
        walk(d.children_left[k],lb);walk(d.children_right[k],rb)
    walk(0,[0.5,7.5,-.2,2.8])
    return scene('Дерево, области и правила','Ирисы Фишера: длина PL и ширина PW лепестка, три вида. Каждый лист дерева — область на плоскости и конъюнкция условий на пути к нему.',
        r'a(x)=\sum_{v\in V_{\text{лист}}}y_v\prod_{b\in C_v}b(x)',
        {'Глубина':t+1,'Листьев':tree.get_n_leaves(),'Ошибок на обучении':int((tree.predict(x)!=y).sum())},
        ['Правило (конъюнкция)','Класс','Объектов','setosa','versicolor','virginica'],rules,
        points=np.c_[x,y],heat=field(tree.predict,(0.5,7.5,-.2,2.8),n=90),classNames=IRIS,lines=lines,axes=['PL, см','PW, см'],
        caption=['Растим дерево',f'Глубина {t+1}: листьев {tree.get_n_leaves()}, ошибок на обучении {int((tree.predict(x)!=y).sum())}. Каждой строке таблицы соответствует одна область.'])


SLIDE50=np.array([0,1,1,0,1,0,1,1,0,1,0,1,1, 0,0,0,1,0,0,0])


@register('05.06',18)
def split_1d(rng,t,e):
    y=SLIDE50;x=np.arange(1,21);Q=len(y)
    def gain(k,kind):
        a,b=y[:k],y[k:]
        f=(lambda q:_ent(q)) if kind else (lambda q:4*q*(1-q))
        return f(y.mean())-len(a)/Q*f(a.mean())-len(b)/Q*f(b.mean())
    ks=np.arange(1,20)
    rows=[(k+.5,int(y[:k].sum()),k,int(y[k:].sum()),Q-k,gain(k,1),gain(k,0)) for k in ks]
    k=ks[t]
    return scene('Одномерное ветвление','На оси 20 объектов. Круги обозначают класс A, квадраты — класс B. Всего 9 квадратов. Каждый шаг сдвигает порог вправо. Нижний график — выигрыш для энтропии и неопределённости Джини 4q(1 − q).',
        rf'\mathrm{{Gain}}=\Phi(U)-\tfrac{{{k}}}{{20}}\Phi(U_L)-\tfrac{{{Q-k}}}{{20}}\Phi(U_R)',
        {'Порог':k+.5,'B слева / всего слева':f'{int(y[:k].sum())} / {k}','B справа / всего справа':f'{int(y[k:].sum())} / {Q-k}',
         'Gain (энтропия)':gain(k,1),'Gain (Джини)':gain(k,0),'Лучший порог (энтропия)':ks[np.argmax([gain(j,1) for j in ks])]+.5,'Лучший порог (Джини)':ks[np.argmax([gain(j,0) for j in ks])]+.5},
        ['Порог','B слева','Слева','B справа','Справа','Gain энтропии','Gain Джини'],rows,activeRow=t,
        points=np.c_[x,np.zeros(Q),y],classNames=['A','B'],lines=[curve('Порог',[k+.5]*2,[-1,1])],cursor=k+.5,cursorParam={'param':'__t__','values':[float(v) for v in ks+.5]},bounds=[0,21,-1,1],axes=['x',''],
        comparison=dict(title='Выигрыш от порога',axes=['Порог','Выигрыш'],cursor=k+.5,cursorParam={'param':'__t__','values':[float(v) for v in ks+.5]},lines=[curve('Энтропия',ks+.5,[gain(j,1) for j in ks]),curve('Джини 4q(1−q)',ks+.5,[gain(j,0) for j in ks])]),
        caption=['Сдвигаем порог',_ru(f'Порог {k+.5}: слева {int(y[:k].sum())} из {k} класса B, справа {int(y[k:].sum())} из {Q-k}. Выигрыш энтропии {gain(k,1):.3f}, Джини {gain(k,0):.3f}.')])


@register('05.09',2)
def logic_summary(rng,t,e):
    from sklearn.datasets import make_moons
    from sklearn.model_selection import train_test_split
    x,y=make_moons(220,noise=.32,random_state=3)
    a,b,ya,yb=train_test_split(x,y,test_size=.35,random_state=0,stratify=y)
    models=[('Решающий пень',DecisionTreeClassifier(max_depth=1,random_state=0)),
            ('Дерево без ограничений',DecisionTreeClassifier(random_state=0)),
            ('Случайный лес, 50 деревьев',RandomForestClassifier(50,random_state=0))]
    rows=[];fits=[]
    for name,m in models:
        m.fit(a,ya);fits.append(m)
        rows.append((name,m.score(a,ya),m.score(b,yb)))
    m=fits[t]
    return scene('Пень, дерево и лес','make_moons(220, noise 0,32) из демо лекции; 35 % объектов — контроль. Шаг меняет метод.',
        r'a(x)=\operatorname{sign}\frac1T\sum_{t=1}^Tb_t(x)' if t==2 else r'a(x)=y_v,\ v-\text{лист}',
        {'Метод':rows[t][0],'Доля верных на обучении':rows[t][1],'Доля верных на контроле':rows[t][2]},
        ['Метод','Обучение','Контроль'],rows,activeRow=t,
        points=np.c_[a,ya],heat=field(m.predict,(-2,3,-2,2),n=90),classNames=['A','B'],
        caption=['Меняем метод',_ru(['Один порог: интерпретируем, но слишком прост.','Дерево без ограничений запоминает обучение: на обучении 1.00, на контроле {:.2f}.'.format(rows[1][2]),'Лес голосует 50 деревьев и лучше обобщает: контроль {:.2f}.'.format(rows[2][2])][t])])
