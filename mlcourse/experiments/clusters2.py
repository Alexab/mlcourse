"""Scenes of lecture 07 added by the rework: metric scale, EM, Lance-Williams
properties, Kohonen networks, PCA on digits and the summary comparison."""
import re
import numpy as np
from functools import lru_cache
from scipy.spatial.distance import cdist,pdist
from scipy.cluster.hierarchy import linkage,fcluster
from sklearn.cluster import KMeans,DBSCAN
from sklearn.metrics import adjusted_rand_score
from . import register,scene,curve,field


def _ru(text):
    return re.sub(r'(?<=\d)\.(?=\d)',',',text)


def _students():
    r=np.random.default_rng(7)
    # height (cm) and weight (kg): four compact groups, two by sex, two by build
    centers=np.array([[165,55],[167,75],[182,70],[184,92]])
    x=np.vstack([r.normal(c,[3,3.5],(18,2)) for c in centers])
    return x,np.repeat(np.arange(4),18)


@register('07.01',2,scale=('Масштаб оси «вес»',1,.25,2,.05),k=('Число кластеров',2,2,6,1))
def metric_scale(rng,t,e,scale,k):
    x,y=_students()
    z=(x-x.mean(0))/[8,8]
    z[:,1]*=scale
    kk=[2,4,k][min(t,2)] if t<2 else k
    if t==0:kk=2
    if t==1:kk=4
    lab=KMeans(kk,n_init=10,random_state=0).fit_predict(z)
    return scene('Зависимость группировки от масштаба признаков','Рост и вес 72 человек, признаки центрированы. Ползунок сжимает или растягивает ось веса. Первые шаги показывают два и четыре кластера, последний — заданное число.',
        r"\rho(x,x')=\sqrt{(h-h')^2+s^2(m-m')^2}",
        {'Кластеров':kk,'Масштаб веса':scale,'Совпадение с четырьмя группами (ARI)':adjusted_rand_score(y,lab)},
        ['Кластер','Объектов','Средний рост','Средний вес'],[[j+1,int((lab==j).sum()),*x[lab==j].mean(0)] for j in range(kk)],
        points=np.c_[z,lab],bounds=[-3,3,-3.2*max(scale,.6),3.2*max(scale,.6)],axes=['Рост','Вес × масштаб'],clusterMode=True,originalLabels=y//2,
        caption=['Выбираем число кластеров',_ru(f'{kk} кластера при масштабе веса {scale:g}. ' if kk<5 else f'{kk} кластеров при масштабе веса {scale:g}. ')+['Два допустимых ответа: по полу.','Четыре: по полу и телосложению.','Сожмите ось веса — разбиение изменится.'][min(t,2)]])


def _em_data():
    r=np.random.default_rng(11)
    a=r.multivariate_normal([-1.2,0],[[2.2,1.6],[1.6,1.4]],70)
    b=r.multivariate_normal([1.6,-.4],[[.25,0],[0,.9]],50)
    return np.vstack([a,b]),np.repeat([0,1],[70,50])


EM_STEPS=[0,1,2,3,5,8,12,20,30,50]


@lru_cache(None)
def _em_path(diagonal):
    x,_=_em_data()
    w=np.array([.5,.5]);mu=np.array([[-2.,1.],[2.,1.]]);cov=np.array([np.eye(2)]*2)
    path=[]
    for it in range(EM_STEPS[-1]+1):
        dens=np.array([w[j]*np.exp(-.5*np.sum((x-mu[j])@np.linalg.inv(cov[j])*(x-mu[j]),1))/(2*np.pi*np.sqrt(np.linalg.det(cov[j]))) for j in range(2)]).T
        g=dens/dens.sum(1,keepdims=True)
        path.append((w.copy(),mu.copy(),cov.copy(),g,np.log(dens.sum(1)).sum()))
        w=g.mean(0)
        mu=(g.T@x)/g.sum(0)[:,None]
        cov=np.array([((x-mu[j]).T*g[:,j])@(x-mu[j])/g[:,j].sum() for j in range(2)])
        if diagonal:cov*=np.eye(2)
        cov+=1e-6*np.eye(2)
    return path


@register('07.03',9,form=('Ковариации',0,['Полные','Диагональные (слайд 54)']))
def em_steps(rng,t,e,form):
    x,y=_em_data()
    path=_em_path(bool(form))
    it=EM_STEPS[t]
    w,mu,cov,g,ll=path[it]
    theta=np.linspace(0,2*np.pi,90)
    lines=[]
    for j in range(2):
        vals,vec=np.linalg.eigh(cov[j])
        lines.append(dict(curve(f'Компонента {j+1}: уровень 2σ',*(mu[j][:,None]+2*(vec*np.sqrt(vals.clip(0)))@np.array([np.cos(theta),np.sin(theta)]))),color=j))
    km=KMeans(2,n_init=10,random_state=0).fit_predict(x)
    lab=g.argmax(1)
    return scene('EM-алгоритм по шагам','120 объектов из двух нормальных кластеров разной формы. Цвет — кластер с наибольшим g_iy, линии — эллипсы компонент. Шаг — номер итерации.',
        r'g_{iy}=\frac{w_yp_y(x_i)}{\sum_zw_zp_z(x_i)},\quad w_y=\frac1\ell\sum_ig_{iy}',
        {'g₁ первой точки':g[0,0],'Итерация':it,'log L':ll,'w₁':w[0],'ARI EM':adjusted_rand_score(y,lab),'ARI k-средних':adjusted_rand_score(y,km),'Неуверенных (g от 0,2 до 0,8)':int(((g[:,0]>.2)&(g[:,0]<.8)).sum())},
        ['Кластер','w','μ₁','μ₂','σ₁²','σ₁₂','σ₂²'],[[j+1,w[j],*mu[j],cov[j,0,0],cov[j,0,1],cov[j,1,1]] for j in range(2)],
        points=np.c_[x,lab],lines=lines,centers=mu,bounds=[-6,5,-4.5,4],clusterMode=True,originalLabels=y,
        comparison=dict(title='Логарифм правдоподобия по итерациям',axes=['Итерация','log L'],cursor=it,lines=[curve('log L',EM_STEPS,[path[i][4] for i in EM_STEPS])]),
        caption=['Е-шаг и М-шаг',_ru(f'Итерация {it}: log L = {ll:.1f}. ')+('Старт: центры заданы, ковариации единичные.' if it==0 else 'Правдоподобие не убывает.' if it<20 else 'Компоненты приняли форму кластеров.')])


LW_NAMES=['Ближний сосед R^б (single)','Дальний сосед R^д (complete)','Групповое среднее R^г (average)','Между центрами R^ц (centroid)','Уорда R^у (ward)']


def _lw(kind,u,v,s):
    w=u+v
    return [(.5,.5,0,-.5),(.5,.5,0,.5),(u/w,v/w,0,0),(u/w,v/w,-u*v/w**2,0),((s+u)/(s+w),(s+v)/(s+w),-s/(s+w),0)][kind]


def _cluster_data():
    r=np.random.default_rng(5)
    c=np.array([[-2,-1.5],[2,-1.2],[0,2]])
    return np.vstack([r.normal(m,.55,(12,2)) for m in c])


@register('07.06',0,kind=('Расстояние',4,['single','complete','average','centroid','ward']))
def lw_properties(rng,t,e,kind):
    x=_cluster_data()
    method=['single','complete','average','centroid','ward'][kind]
    z=linkage(x,method=method)
    R=z[:,2]
    jumps=np.diff(R)
    t_best=int(np.argmax(jumps))
    k=len(x)-1-t_best
    lab=fcluster(z,k,'maxclust')-1
    a,b,beta,gamma=_lw(kind,1,1,1)
    mono=a>=0 and b>=0 and a+b+beta>=1 and min(a,b)+gamma>=0
    reductive=a+b+min(beta,0)>=1 and mono
    inv=int((jumps<-1e-12).sum())
    rows=[]
    for j in range(5):
        aa,bb,be,ga=_lw(j,1,1,1)
        rows.append([LW_NAMES[j],aa,bb,be,ga,'да' if aa+bb+be>=1 and min(aa,bb)+ga>=0 else 'нет','сжимающее' if j==0 else 'растягивающее' if j in (1,4) else 'сохраняет'])
    n=len(R)
    lines=[curve('R_t',np.arange(2,n+2),R),curve('Наибольший скачок',[t_best+2.5]*2,[0,R.max()])]
    return scene('Свойства расстояний Ланса — Уильямса','36 объектов, три группы. Нижний график — расстояния R_t между сливаемыми кластерами по шагам. Таблица — коэффициенты при |U| = |V| = |S| = 1.',
        r'\alpha_U\ge0,\ \alpha_V\ge0,\ \alpha_U+\alpha_V+\beta\ge1,\ \min(\alpha_U,\alpha_V)+\gamma\ge0',
        {'Расстояние':method,'Монотонно (Миллиган)':'да' if mono else 'нет','Редуктивно (Диде — Моро)':'да' if reductive else 'нет','Инверсий R_t':inv,'Кластеров по скачку':k},
        ['Расстояние','α_U','α_V','β','γ','Монотонно','Метрика'],rows,activeRow=kind,
        points=np.c_[x,lab],clusterMode=True,originalLabels=np.repeat([0,1,2],12),bounds=[-4,4,-4,4],
        comparison=dict(title='Расстояния слияния R_t и наибольший скачок',axes=['Шаг t','R_t'],cursor=t_best+2.5,lines=lines),
        caption=['Проверяем свойства',_ru(f'{method}: ')+('инверсии есть, срез по высоте неоднозначен.' if inv else f'монотонно; наибольший скачок даёт {k} кластера.' if k<5 else f'монотонно; наибольший скачок даёт {k} кластеров.')])


def _kohonen_data():
    r=np.random.default_rng(2)
    u=r.uniform(0,1,400)
    return np.c_[u*4-2,1.2*np.sin(1.6*np.pi*u-.8*np.pi)]+r.normal(0,.22,(400,2))


KOH_STEPS=[0,1,2,5,10,20,50,100,200,400,800,1600]


@register('07.07',11,mode=('Правило',2,['WTA','WTM','Карта 5 × 5 (SOM)']),eta=('Темп обучения η',.1,.01,.5,.01))
def kohonen(rng,t,e,mode,eta):
    x=_kohonen_data()
    r=np.random.default_rng(1)
    side=5
    grid=np.array([(i,j) for i in range(side) for j in range(side)],float)
    if mode<2:
        # two of the six start far from the data: under WTA they never win
        w=np.array([[-1.5,0],[-.5,0],[.5,0],[1.5,0],[2.35,-2.15],[-2.35,2.15]])
    else:
        w=r.normal(0,.1,(25,2))
    order=r.integers(0,len(x),KOH_STEPS[-1])
    steps=KOH_STEPS[t]
    wins=np.zeros(len(w),int)
    Q=None
    for s in range(steps):
        xi=x[order[s]]
        d=np.sum((w-xi)**2,1)
        m=d.argmin();wins[m]+=1
        Q=d[m] if Q is None else .99*Q+.01*d[m]
        decay=eta*(1-s/KOH_STEPS[-1])+.01
        width=3*(1-s/KOH_STEPS[-1])+.05
        if mode==0:
            w[m]+=decay*(xi-w[m])
        elif mode==1:
            # soft competition: the kernel decreases with the distance rank (neural gas form)
            K=np.exp(-np.argsort(np.argsort(d))/width)
            w+=decay*K[:,None]*(xi-w)
        else:
            radius=2.5*(1-s/KOH_STEPS[-1])+.4
            K=np.exp(-np.sum((grid-grid[m])**2,1)/(2*radius**2))
            w+=decay*K[:,None]*(xi-w)
    lab=cdist(x,w).argmin(1)
    lines=[]
    if mode==2:
        # one continuous path through every grid edge: rows as a snake, then columns back
        G=w.reshape(side,side,2)
        rows=[G[i] if i%2==0 else G[i][::-1] for i in range(side)]
        cols=[G[::-1,side-1-j] if j%2==0 else G[:,side-1-j] for j in range(side)]
        path=np.vstack(rows+cols)
        lines.append(dict(curve('Соседи по сетке',*path.T),color=2))
    dead=int((wins==0).sum()) if steps else None
    return scene('Сеть и карта Кохонена','400 объектов в изогнутой полосе. Объекты подаются по одному. Кресты — центры w_m. В режиме карты линии соединяют соседей по сетке 5 × 5.',
        [r'w_m:=w_m+\eta(x_i-w_m)[a(x_i)=m]',r'w_m:=w_m+\eta(x_i-w_m)K(\rho(x_i,w_m))',r'w_m:=w_m+\eta(x_i-w_m)K(r(m,a(x_i)))'][mode],
        {'Среднее расстояние до победителя':cdist(x,w).min(axis=1).mean(),'Объектов подано':steps,'Q (сглаженное)':Q,'Ни разу не победили':dead},
        ['Центр','Побед','x','y'],[[j+1,wins[j],*w[j]] for j in range(len(w))],
        points=np.c_[x,lab if mode<2 else np.zeros(len(x),int)],centers=w,lines=lines,bounds=[-2.4,2.4,-2.2,2.2],
        caption=['Подаём объекты',f'Подано {steps}. '+['WTA двигает только победителя: часть центров может так и не победить.','WTM сдвигает все центры с весом ядра от расстояния.','Карта сдвигает соседей победителя по сетке и растягивается по данным.'][mode]])


@lru_cache(None)
def _digits():
    from ..datasets import xy
    data,target=xy('digits')
    arr=data.to_numpy(dtype=float)
    x=arr-arr.mean(0)
    U,s,V=np.linalg.svd(x,full_matrices=False)
    return x,target.to_numpy(),s**2,U*s,V


PCA_M=[1,2,3,5,8,10,15,20,30,40,64]


@register('07.12',10)
def pca_digits(rng,t,e):
    x,y,lam,G,V=_digits()
    m=PCA_M[t]
    E=1-np.cumsum(lam)/lam.sum()
    rec=G[:,:m]@V[:m]
    err=np.sum((rec-x)**2)
    return scene('Главные компоненты рукописных цифр','1797 изображений 8 × 8, то есть n = 64 признака. Точки — первые две главные компоненты, цвет — цифра. Шаг — число оставленных компонент m.',
        r'E_m=\frac{\lambda_{m+1}+\dots+\lambda_n}{\lambda_1+\dots+\lambda_n},\qquad\|GU^\top-F\|^2=\sum_{j>m}\lambda_j',
        {'m':m,'E_m':E[m-1],'Ошибка восстановления':err,'Σ отброшенных λ':lam[m:].sum()},
        ['j','λ_j','Доля λ_j','E_j'],[[j+1,lam[j],lam[j]/lam.sum(),E[j]] for j in range(12)],activeRow=min(m-1,11),
        points=np.c_[G[::4,:2]/np.sqrt(lam[0]/len(x)),y[::4]],bounds=[-3,3,-3,3],axes=['g₁','g₂'],classNames=[str(i) for i in range(10)],
        comparison=dict(title='Доля необъяснённой дисперсии E_m («крутой склон»)',axes=['m','E_m'],cursor=m,lines=[curve('E_m',np.arange(1,65),E)]),
        caption=['Оставляем m компонент',_ru(f'm = {m}: E_m = {E[m-1]:.3f}. ')+('Склон ещё крутой.' if m<8 else 'Склон стал пологим: дальше компоненты почти ничего не добавляют.')])


def _summary_sets():
    from sklearn.datasets import make_blobs,make_moons,make_circles
    r=np.random.default_rng(0)
    b,yb=make_blobs(150,centers=3,cluster_std=.7,random_state=3)
    a,ya=make_blobs(150,centers=3,cluster_std=.6,random_state=170);a=a@[[.6,-.64],[-.41,.85]]
    m,ym=make_moons(150,noise=.06,random_state=0)
    c,yc=make_circles(150,factor=.45,noise=.05,random_state=0)
    sets=[('Компактные облака',b,yb,3),('Вытянутые облака',a,ya,3),('Луны',m,ym,2),('Кольца',c,yc,2)]
    return [(n,(v-v.mean(0))/v.std(0),yy,k) for n,v,yy,k in sets]


@lru_cache(None)
def _summary_table():
    from sklearn.mixture import GaussianMixture
    out=[]
    for name,x,y,k in _summary_sets():
        res=[KMeans(k,n_init=10,random_state=0).fit_predict(x),GaussianMixture(k,random_state=0,n_init=3).fit(x).predict(x),
             DBSCAN(eps=.3,min_samples=5).fit_predict(x),fcluster(linkage(x,'ward'),k,'maxclust'),fcluster(linkage(x,'single'),k,'maxclust')]
        out.append((name,x,y,res))
    return out


SUMMARY_METHODS=['k-средних','EM (смесь)','DBSCAN','Уорд','Ближний сосед']


@register('07.13',3,method=('Метод',0,SUMMARY_METHODS))
def cluster_summary(rng,t,e,method):
    table=_summary_table()
    name,x,y,res=table[t]
    lab=np.asarray(res[method]);lab=np.where(lab<0,-1,lab)
    rows=[[n,*[adjusted_rand_score(yy,r) for r in rr]] for n,_,yy,rr in table]
    return scene('Сравнение кластеризаций на одинаковых данных','Четыре набора данных, пять методов. Таблица — совпадение с исходными группами (ARI, 1 — полное совпадение). Шаг меняет набор, ползунок — метод.',
        r'\mathrm{ARI}=1\ \text{при полном совпадении разбиений}',
        {'Данные':name,'Метод':SUMMARY_METHODS[method],'ARI':rows[t][1+method]},
        ['Данные',*SUMMARY_METHODS],rows,activeRow=t,
        points=np.c_[x,np.where(lab<0,0,lab)],bounds=[-2.6,2.6,-2.6,2.6],clusterMode=True,originalLabels=y,
        caption=['Меняем данные',_ru(f'{name}, {SUMMARY_METHODS[method]}: ARI = {rows[t][1+method]:.2f}.')])
