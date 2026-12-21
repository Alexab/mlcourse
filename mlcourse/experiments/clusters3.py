"""Lecture 07 scenes on the slide data: nested diagram and dendrogram for six
points (07.05), transductive SVM (07.10) and expectation regularization (07.11)."""
import numpy as np
from scipy.spatial.distance import cdist
from scipy.cluster.hierarchy import linkage,dendrogram
from scipy.special import expit
from . import register,scene,curve
from .ensemble2 import _ru
from .clusters import semi

# Six points of slides 25–28 (lecture 07), read off the figure; distances keep the slide's merge order.
SIX=np.array([[.511,.459],[.327,.308],[.455,.232],[.376,.095],[.194,.338],[.564,.218]])
LINKS=['single','complete','average','centroid','ward']
LINK_RU=['ближнего соседа','дальнего соседа','группового среднего','между центрами','Уорда']


def _ellipse(p,pad):
    """Smallest axis-scaled ellipse along the principal axes that contains every point of p, plus a margin."""
    c=p.mean(0)
    _,_,u=np.linalg.svd(p-c) if len(p)>1 else (None,None,np.eye(2))
    q=(p-c)@u.T
    a=np.abs(q[:,0]).max()+1e-9;b=max(np.abs(q[:,1]).max(),.25*a)+1e-9
    f=np.sqrt(((q[:,0]/a)**2+(q[:,1]/b)**2).max())
    a,b=a*f+pad,b*f+pad
    phi=np.linspace(0,2*np.pi,73)
    return c+np.c_[a*np.cos(phi),b*np.sin(phi)]@u


@register('07.05',5,kind=('Расстояние',0,['Ближний сосед (single)','Дальний сосед (complete)','Групповое среднее (average)','Между центрами (centroid)','Уорд (ward)']))
def nested(rng,t,e,kind):
    x=SIX
    z=linkage(x,method=LINKS[kind])
    d=dendrogram(z,no_plot=True)
    members={i:[i] for i in range(6)}
    rings=[];shape={i:x[[i]] for i in range(6)}
    for j,(a,b,h,_) in enumerate(z[:t]):
        a,b=int(a),int(b)
        ids=members.pop(a)+members.pop(b)
        members[6+j]=ids
        # Each ring encloses the rings of the two merged clusters: a nested diagram.
        ring=_ellipse(np.r_[shape[a],shape[b]],.035)
        shape[6+j]=ring
        rings.append(curve(f'Слияние {j+1}',*ring.T))
    groups=np.zeros(6,int)
    for g,ids in enumerate(members.values()):groups[ids]=g
    low=max(z[:t,2],default=0.)
    high=min(z[t:,2],default=low+.05)
    cut=.5*(low+high) if low<high else None
    name=lambda k:'{'+', '.join(str(i+1) for i in sorted(members.get(k,[])))+'}' if k in members else str(k)
    rows=[]
    seen={i:[i] for i in range(6)}
    for j,(a,b,h,n) in enumerate(z):
        a,b=int(a),int(b)
        rows.append([j+1,'{'+', '.join(str(i+1) for i in sorted(seen[a]))+'}','{'+', '.join(str(i+1) for i in sorted(seen[b]))+'}',h,int(n)])
        seen[6+j]=seen[a]+seen[b]
    last=rows[t-1] if t else None
    return scene('Диаграмма вложения и дендрограмма',f'Шесть точек со слайдов лекции, расстояние {LINK_RU[kind]}. Каждое слияние обводится на плоскости (диаграмма вложения) и рисуется узлом дендрограммы на высоте Rₜ. Номера точек — как на слайдах.',
        r'R(U\cup V,S)=\alpha_UR(U,S)+\alpha_VR(V,S)+\beta R(U,V)+\gamma\lvert R(U,S)-R(V,S)\rvert',
        {'Расстояние':LINKS[kind],'Кластеров':6-t,'Высота Rₜ':last[3] if t else 0,'Срез':cut,'Инверсии':int(sum(np.diff(z[:,2])<0))},
        ['t','U','V','Rₜ','|W|'],rows,activeRow=t-1 if t else None,
        points=np.c_[x,groups],labels=list(range(1,7)),axes=['Признак 1','Признак 2'],bounds=[-.02,.82,-.07,.77],lines=rings,
        dendro={'path':list(zip(d['icoord'],d['dcoord'])),'labels':d['leaves'],'names':[i+1 for i in d['leaves']],'groups':groups,'h':cut},
        caption=['Сливаем кластеры',_ru(f'Шаг {t}: слиты {last[1]} и {last[2]} на высоте {last[3]:.3f}. Кластеров {6-t}.') if t else 'Каждая точка — отдельный кластер.'])


def _tsvm_data():
    r=np.random.default_rng(4)
    a=r.normal([-1.2,.3],[.45,.7],(18,2));b=r.normal([1.2,-.3],[.45,.7],(18,2))
    lab=np.array([[-.4,1.7],[-1.5,-.2],[.4,-1.7],[1.5,.2]]);ly=np.array([-1,-1,1,1.])
    return lab,ly,np.r_[a,b]


ANGLES=np.linspace(-90,90,37)


@register('07.10',36,C=('Параметр C',1,.1,10,.1),gamma=('Вес неразмеченных γ',1,0,5,.1))
def tsvm(rng,t,e,C,gamma):
    lab,ly,u=_tsvm_data()
    norms=np.linspace(.3,4,38);shifts=np.linspace(-2,2,81)
    def best(theta):
        d=np.array([np.cos(np.radians(theta)),np.sin(np.radians(theta))])
        pl=lab@d;pu=u@d
        R,B=np.meshgrid(norms,shifts,indexing='ij')
        ml=ly[None,None,:]*(R[...,None]*pl[None,None,:]-B[...,None])
        mu=R[...,None]*pu[None,None,:]-B[...,None]
        labeled=np.maximum(0,1-ml).sum(-1)+R**2/(2*C)
        unl=np.maximum(0,1-np.abs(mu)).sum(-1)
        q=labeled+gamma*unl
        i,j=np.unravel_index(q.argmin(),q.shape)
        return q[i,j],labeled[i,j],unl[i,j],R[i,j],B[i,j],d
    res=[best(a) for a in ANGLES]
    svm=[]
    for a in ANGLES:
        d=np.array([np.cos(np.radians(a)),np.sin(np.radians(a))])
        R,B=np.meshgrid(norms,shifts,indexing='ij')
        ml=ly[None,None,:]*(R[...,None]*(lab@d)[None,None,:]-B[...,None])
        svm.append((np.maximum(0,1-ml).sum(-1)+R**2/(2*C)).min())
    q,lq,uq,r,b,d=res[t]
    w=r*d
    # Boundary w·x = b and the margin lines w·x = b ± 1.
    s=np.linspace(-3,3,2);n=np.array([-d[1],d[0]])
    line=lambda off:((b+off)/r)*d+np.outer(s,n)
    side=(u@w-b>0).astype(int)
    inside=int(np.sum(np.abs(u@w-b)<1))
    k=int(np.argmin([z[0] for z in res]))
    return scene('Трансдуктивный SVM',f'4 размеченных объекта (крупные) и 36 неразмеченных. Шаг поворачивает направление w на 5°; для каждого угла норма w и сдвиг выбраны по сетке так, чтобы критерий был минимален. Нижний график — минимум критерия по углу: у TSVM несколько локальных минимумов.',
        r'\sum_{i\le k}(1-M_i)_++\frac{1}{2C}\|w\|^2+\gamma\sum_{i>k}(1-\lvert M_i\rvert)_+\to\min',
        {'Угол w, °':ANGLES[t],'Критерий':q,'По меткам':lq,'Штраф неразмеченных':uq,'Внутри полосы':inside,'Лучший угол, °':ANGLES[k]},
        ['Угол, °','Критерий TSVM','Только SVM'],[[a,z[0],v] for a,z,v in zip(ANGLES,res,svm)],activeRow=t,
        points=np.r_[np.c_[u,side],np.c_[lab,(ly>0).astype(int)]],emphasis=[0]*len(u)+[6]*4,classNames=['Сторона −1','Сторона +1'],axes=['x₁','x₂'],bounds=[-3,3,-3,3],
        lines=[curve('Граница',*line(0).T),curve('Полоса −1',*line(-1).T),curve('Полоса +1',*line(1).T)],
        comparison=dict(title='Минимум критерия по углу направления w',axes=['Угол, °','Критерий'],cursor=ANGLES[t],
                        lines=[curve('TSVM',ANGLES,[z[0] for z in res]),curve('SVM только по меткам',ANGLES,svm)]),
        caption=['Поворачиваем границу',_ru(f'Угол {ANGLES[t]:.0f}°: критерий {q:.3f}, внутри полосы {inside} неразмеченных. ')+('Это лучший угол на сетке.' if t==k else f'Лучший угол {ANGLES[k]:.0f}°.')])


@register('07.11',20,subgroup=('Группа',0,['Все','Только x ≥ 0','Только x < 0']),strength=('Сила ограничения γ',1,0,5,.1),target=('Ожидаемая доля B',.3,.05,.95,.05))
def xr(rng,t,e,subgroup,strength,target):
    s=semi(rng,t,e,1,strength,target,subgroup)
    rows=np.array(s['rows'],float)
    s['metrics'].update({'Цель':target,'Отклонение от цели':abs(rows[t,4]-target)})
    s['comparison']=dict(title='Две оценки P(B) в группе: по модели и ожидаемая',axes=['Порог b','P(B)'],cursor=rows[t,0],
        lines=[curve('Средняя P(B) по модели',rows[:,0],rows[:,4]),curve('Ожидаемая доля p̂',[rows[0,0],rows[-1,0]],[target,target])])
    s['caption']=['Сдвигаем границу',_ru(f'Порог {rows[t,0]:.1f}: по модели P(B) = {rows[t,4]:.3f}, ожидается {target:.2f}. Критерий {rows[t,3]:.3f}.')]
    return s

