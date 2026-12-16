import numpy as np
from scipy.stats import hypergeom
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from . import register,scene,curve,field,points,cloud,require_binary
from ..datasets import xy

@register('05.01 05.02 X.07',8,True,u=('Порог x₁',0,-3,3,.1),v=('Порог x₂',0,-3,3,.1),kind=('Правило',1,['Первое условие','Оба','Хотя бы одно','Шар радиуса 1']),c=('Цена FP',1,.1,5,.1))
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
        return [k,p,n,p/(p+n) if p+n else None,p-c*n,p/P-n/N,hypergeom.sf(p-1,len(y),P,p+n)]
    r=score(u)
    grid=np.linspace(-3,3,25)
    rows=[score(k) for k in grid]
    return scene('Покрытие правила','Условия x₁ > порога и x₂ > порога. Кольцо отмечает покрытие. Признак B считаем положительным. Последний столбец — односторонний хвост гипергеометрического распределения при фиксированном размере покрытия.',
        rf'p-Cn={r[1]}-{c}\cdot {r[2]}={r[4]:.3f}',
        {'p':r[1],'n':r[2],'Precision':r[3],'J':r[5],'p-value':r[6]},
        ['Порог','p','n','Точность','p−Cn','J','p-value'],rows,**cloud(x,y,ids,
        heat=field(lambda a:pred(a,u).astype(int)),emphasis=pred(x,u).astype(int),active=t%len(y),
        inset=[(z[2],z[1]) for z in rows],insetFocus=[r[2],r[1]]))


def impurity(y,kind):
    if not len(y):return 0.
    p=np.bincount(y)/len(y)
    return 1-p@p if kind==0 else -sum(p[p>0]*np.log2(p[p>0]))


@register('05.03 05.04 X.10',6,root=('Первый порог',3,1,7,1),left=('Слева порог y',1,0,3,1),right=('Справа порог y',2,0,3,1),kind=('Критерий',0,['Джини','Энтропия']),xor=('Данные',0,['Восемь объектов','XOR']))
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
    a,b=y[x<=root],y[x>root]
    return scene('От порога к четырём листьям','Цвет фона — большинство в листе, серый означает пустой лист. Критерий в таблице измеряет только первое разбиение. Стрелками сравнивайте кандидатов. При равенстве голосов выбирается A.',
        rf'\Delta I={impurity(y,kind):.3f}-\frac{{{len(a)}}}{{{n}}}\cdot {impurity(a,kind):.3f}-\frac{{{len(b)}}}{{{n}}}\cdot {impurity(b,kind):.3f}',
        {'Прирост':rows[root-1][-1],'Лучший порог':'все равны' if xor else max(rows,key=lambda a:a[-1])[0],'Ошибок':sum(pred(data)!=y),'Кандидат':rows[t][-1]},
        ['k','A слева','B слева','A справа','B справа','ΔI'],rows,
        points=np.c_[x,z,y],heat=field(pred,(0,9,-1,4)),activeRow=t,lines=[curve('Корень',[root+.5]*2,[-1,4])],
        tree=[f'x ≤ {root}',f'y ≤ {left}',f'y ≤ {right}',*['AB–'[i] for i in cls]],bars=[(str(r[0]),r[-1]) for r in rows])


@register('05.05 08.05 X.09',9,n=('Деревьев',10,1,35,1),depth=('Глубина',5,1,10,1),m=('Признаков на узел',1,1,2,1),boot=('Строки',1,['Все','Бутстрэп']),alpha=('Усечение α',0,0,.2,.005))
def forest(rng,t,e,n,depth,m,boot,alpha):
    from sklearn.datasets import make_moons
    from sklearn.model_selection import train_test_split
    x,y=make_moons(220,noise=.31,random_state=8)
    x,u,y,v=train_test_split(x,y,random_state=2,stratify=y)
    model=RandomForestClassifier(n_estimators=n,max_depth=depth,max_features=m,bootstrap=bool(boot),ccp_alpha=alpha,random_state=42).fit(x,y)
    j=t%n
    tree=model.estimators_[j]
    idx=model.estimators_samples_[j]
    return scene('Один голос и весь лес','Фон — решение леса. Кольца показывают объекты, отобранные для текущего дерева. Кратность можно увидеть по размеру. Объекты контроля не участвуют в обучении.',
        rf'p_B(x)=\frac{{1}}{{{n}}}\sum_j p_{{B,j}}(x)',
        {'Дерево':j+1,'Уникальных строк':len(np.unique(idx)),'Контроль дерева':tree.score(u,v),'Контроль леса':model.score(u,v),'Обучение':model.score(x,y)},
        ['Дерево','Листья','Обучение','Контроль'],[(i+1,a.get_n_leaves(),a.score(x,y),a.score(u,v)) for i,a in enumerate(model.estimators_)],
        points=np.c_[x,y],heat=field(model.predict,(-2,3,-2,2)),active=j,emphasis=np.bincount(idx,minlength=len(y)),
        bars=[('Обучение',model.score(x,y)),('Контроль',model.score(u,v))])


@register('X.08',5,miss=('Доля пропусков',.25,0,.9,.05))
def missing(rng,t,e,miss):
    x=rng.normal(size=24)
    z=x+rng.normal(0,.35,24)
    hide=rng.random(24)<miss
    v=np.where(hide,z,x)
    return scene('Резервное разбиение','В отсутствие x примените коррелирующий признак z. Проверяем совпадение с исходным разбиением.',
        r'\hat x_i=z_i\text{ при пропуске}',{'Пропуски':sum(hide),'Расхождения':sum((v>0)!=(x>0))},
        ['x','z','Пропуск','Ветвь'],zip(x,z,hide,(v>0).astype(int)),active=t,points=np.c_[x,z,hide],emphasis=hide.astype(int))
