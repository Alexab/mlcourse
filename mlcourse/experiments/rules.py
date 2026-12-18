import numpy as np
from scipy.stats import hypergeom
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from . import register,scene,curve,field,points,cloud,require_binary
from ..datasets import xy

@register('05.01 05.02 X.07',27,True,u=('Порог x₁',0,-3,3,.1),v=('Порог x₂',0,-3,3,.1),kind=('Правило',1,['Первое условие','Оба','Хотя бы одно','Шар радиуса 1']),c=('Цена FP',1,.1,5,.1))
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
    return scene('Покрытие правила',[f'x₁ > {u:g}. Второй порог пока не используется.',f'x₁ > {u:g} и x₂ > {v:g}.',f'x₁ > {u:g} или x₂ > {v:g}.',f'Расстояние до ({u:g}, {v:g}) не больше единицы. Ползунки задают центр.'][kind]+' Цветные кольца отмечают покрытие. Класс B положительный. В таблице меняется первая координата порога или центра.',
        rf'p-Cn={r[1]}-{c}\cdot {r[2]}={r[4]:.3f}',
        {'p':r[1],'n':r[2],'Precision':r[3],'J':r[5],'p-value':r[6]},
        ['Порог','p','n','Точность','p−Cn','J','p-value','Ровно p','√p−√n'],rows,**cloud(x,y,ids,
        heat=field(lambda a:pred(a,u).astype(int)),emphasis=pred(x,u).astype(int),stepLimit=len(y)-1,active=t%len(y),activeRow=int(np.where(grid==u)[0][0]),
        inset=[(z[2],z[1]) for z in rows],insetFocus=[r[2],r[1]]))


def impurity(y,kind):
    if not len(y):return 0.
    p=np.bincount(y)/len(y)
    return 1-p@p if kind==0 else 0.-sum(p[p>0]*np.log2(p[p>0]))


@register('05.04 05.05 X.10',6,root=('Первый порог',3,1,7,1),left=('Слева порог y',1,0,3,1),right=('Справа порог y',2,0,3,1),kind=('Критерий',0,['Джини','Энтропия']),xor=('Данные',0,['Восемь объектов','XOR']))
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


@register('X.09',depth=('Глубина',10,1,10,1),alpha=('Усечение α',0,0,.2,.001),final=('Итоговый тест',0,['Скрыт','Открыть после выбора']))
@register('05.06 08.06',34,n=('Деревьев',10,1,35,1),depth=('Глубина',5,1,10,1),m=('Признаков на узел',1,1,2,1),boot=('Строки',1,['Все','Бутстрэп']),alpha=('Усечение α',0,0,.2,.005),final=('Итоговый тест',0,['Скрыт','Открыть после выбора']))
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
        return scene('Сколько листьев оставить?','Фон показывает класс в листе. Точки — обучающие объекты. Значение риска R определяется примесью Джини. Полосы показывают долю верных ответов. Откройте тест только после выбора штрафа по 30 строкам валидации.',
            rf'R_\alpha(T)={risk:.5f}+{alpha:g}\cdot {count}={risk+alpha*count:.5f}',
            {'Листьев':count,'R':risk,'Штраф':alpha*count,'Обучение':train,'Валидация':val,'Тест':tree.score(test_x,test_y) if final else 'скрыт'},
            ['Лист','Строк','Джини','Вклад в R'],[[i+1,d.n_node_samples[k],d.impurity[k],d.impurity[k]*d.n_node_samples[k]/len(x)] for i,k in enumerate(np.flatnonzero(mask))],
            points=np.c_[x,y],heat=field(tree.predict,(-2,3,-2,2),n=112),classNames=['A','B'],
            stepLimit=0,barScale=1,bars=[('Обучение',train),('Валидация',val)])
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
