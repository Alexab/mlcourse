"""Lecture 03 scenes: two views of gradient descent (03.01), stochastic gradient
against the full gradient (03.02) and logistic regression trained on a plane (03.08)."""
import numpy as np
from scipy.special import expit
from . import register,scene,curve,field,points,require_binary
from .ensemble2 import _ru
from .linear import logistic


def line_data():
    """Twelve noisy measurements of y = 0.8x + 1 with x far from zero: Q has an elongated valley."""
    r=np.random.default_rng(3)
    x=np.linspace(1,5,12)
    y=.8*x+1+r.normal(0,.35,12)
    return x,y


def mse(x,y,w,b):
    return np.mean((w*x+b-y)**2)


def mse_grad(x,y,w,b):
    r=w*x+b-y
    return np.array([2*np.mean(r*x),2*np.mean(r)])


BOX=(-1.25,3.25,0.,4.5)


@register('03.01',40,eta=('Шаг η',.06,.005,.1,.005),w0=('Начальный наклон w',-.5,-1,3,.1),b0=('Начальный сдвиг b',4,-3,5,.1))
def two_views(rng,t,e,eta,w0,b0):
    x,y=line_data()
    w=np.array([w0,b0],float)
    path=[w.copy()];rows=[]
    for i in range(t+1):
        g=mse_grad(x,y,*w)
        rows.append([i,w[0],w[1],g[0],g[1],mse(x,y,*w)])
        if i==t or np.abs(w).max()>50:break
        w=w-eta*g
        path.append(w.copy())
    Q=lambda z:np.array([mse(x,y,a,b) for a,b in z])
    best=np.polyfit(x,y,1)
    grid=np.linspace(0,6,2)
    fit=w[0]*x+w[1]
    diverged=np.abs(w).max()>50
    g=mse_grad(x,y,*w)
    note=('Исходные параметры: прямая далека от данных.' if len(rows)==1 else
          'Шаг слишком велик: точка уходит от минимума с растущими перескоками.' if diverged or rows[-1][5]>rows[0][5]*1.5 else
          'Траектория зигзагом пересекает узкую долину: крутая ось ограничивает шаг.' if len(rows)>2 and rows[-1][3]*rows[-2][3]<0 else
          'Точка медленно идёт вдоль дна долины: по пологой оси градиент мал.' if rows[-1][5]>2*mse(x,y,*best) else
          'Точка вблизи минимума.')
    return scene('Две проекции одного спуска',f'Слева — пространство параметров: линии уровня Q(w, b) и путь градиентного спуска. Нижний график — те же параметры на данных: прямая и её остатки. 12 измерений, x от 1 до 5. Минимум МНК: w = {best[0]:.3f}, b = {best[1]:.3f}.',
        r'Q(w,b)=\frac1n\sum_{i=1}^n(wx_i+b-y_i)^2,\qquad (w,b):=(w,b)-\eta\nabla Q',
        {'Итерация':len(rows)-1,'Q':rows[-1][5],'Наклон w':w[0],'Сдвиг b':w[1],'Норма градиента':float(np.linalg.norm(g))},
        ['Шаг','w','b','∂Q/∂w','∂Q/∂b','Q'],rows,active=len(rows)-1,
        axes=['Наклон w','Сдвиг b'],bounds=list(BOX),heat=field(Q,BOX,n=49),continuous=True,focus=list(w),markers=[list(best),[w0,b0]],clickStart=['w0','b0'],
        lines=[curve('Путь',*np.array(path).T)],links=[[w,w-g/max(1,np.linalg.norm(g))]],
        comparison=dict(title='Те же параметры на данных: прямая a(x) = wx + b и остатки',axes=['x','y'],bounds=[0,6,-1,7],
                        points=np.c_[x,y,np.zeros(len(x))],links=[[[a,c],[a,f]] for a,c,f in zip(x,y,fit)],
                        lines=[curve('Текущая прямая',grid,w[0]*grid+w[1]),curve('МНК',grid,best[0]*grid+best[1])]),
        caption=['Делаем шаг',_ru(f'Итерация {len(rows)-1}: w = {w[0]:.3f}, b = {w[1]:.3f}, Q = {rows[-1][5]:.4f}. ')+note])


@register('03.02',36,eta=('Шаг h',.03,.005,.1,.005),lam=('Темп забывания λ',.2,.05,1,.05),batch=('Мини-пакет B',1,1,12,1))
def sg_full(rng,t,e,eta,lam,batch):
    x,y=line_data()
    n=len(x)
    # Each epoch visits every object once in random order.
    g=np.random.default_rng(11)
    order=np.concatenate([g.permutation(n) for _ in range(40)])
    w=np.array([-.5,4.]);full=w.copy()
    est=mse(x,y,*w)
    rows=[];sg_curve=[[0,est]];ema=[[0,est]];gd=[[0,mse(x,y,*full)]]
    spent=0;chosen=[]
    for i in range(t+1):
        chosen=order[i*batch:(i+1)*batch]
        losses=(w[0]*x[chosen]+w[1]-y[chosen])**2
        rows.append([i,' '.join(str(j+1) for j in chosen),float(losses.mean()),est,mse(x,y,*w),w[0],w[1]])
        if i==t:break
        r=w[0]*x[chosen]+w[1]-y[chosen]
        w=w-eta*np.array([2*np.mean(r*x[chosen]),2*np.mean(r)])
        est=lam*losses.mean()+(1-lam)*est
        spent+=batch
        while (len(gd))*n<=spent:
            full=full-eta*mse_grad(x,y,*full)
            gd.append([len(gd)*n,mse(x,y,*full)])
        sg_curve.append([spent,mse(x,y,*w)]);ema.append([spent,est])
    stair=[]
    for k,(a,b) in enumerate(gd):
        if k:stair.append([a,gd[k-1][1]])
        stair.append([a,b])
    stair.append([max(spent,1),gd[-1][1]])
    stair=np.array(stair)
    grid=np.linspace(0,6,2)
    labels=np.zeros(n);labels[chosen]=1
    return scene('Стохастический градиент против полного',f'12 измерений, модель a(x) = wx + b, старт w = −0,5, b = 4. Шаг SG использует {batch} '+('объект' if batch==1 else 'объекта' if batch<5 else 'объектов')+'; полный градиент — все 12. На нижнем графике по горизонтали — число обработанных объектов: так сравнивается одинаковая работа.',
        r'w:=w-h\nabla\mathscr L_i(w),\qquad\bar Q:=\lambda\mathscr L_i+(1-\lambda)\bar Q',
        {'Шаг SG':t,'Обработано объектов':spent,'Q':mse(x,y,*w),'Оценка Q̄':est,'Q полного ГД':gd[-1][1],'Полных шагов':len(gd)-1},
        ['Шаг','Объекты','𝓛 пакета','Q̄','Q','w','b'],rows,activeRow=len(rows)-1,
        points=np.c_[x,y,labels],emphasis=list(4*labels),axes=['x','y'],bounds=[0,6,-1,7],classNames=['Объекты выборки','Текущий пакет'],
        lines=[curve('Прямая SG',grid,w[0]*grid+w[1]),curve('Прямая полного ГД',grid,full[0]*grid+full[1])],
        comparison=dict(title='Потеря от числа обработанных объектов',axes=['Обработано объектов','Q'],cursor=spent,
                        lines=[curve('Q для весов SG',*np.array(sg_curve).T),curve('Оценка Q̄ (ЭСС)',*np.array(ema).T),curve('Полный градиент',*stair.T)]),
        caption=['Берём объект',_ru(f'Шаг {t}: объекты {rows[-1][1]}, потеря пакета {rows[-1][2]:.3f}. Q = {mse(x,y,*w):.3f}, оценка Q̄ = {est:.3f}. ')+
                 ('Шаг слишком велик для отдельных объектов: у потери на объекте с x = 5 вторая производная по w равна 50, устойчивость требует h < 0,04.' if mse(x,y,*w)>50 else
                  f'Полный метод за то же число объектов сделал {len(gd)-1} шаг(ов).' if spent else 'Пакет выбран, веса ещё исходные.')])


def logistic_data():
    r=np.random.default_rng(8)
    a=r.normal([-1,-.6],.9,(20,2));b=r.normal([1,.8],.9,(20,2))
    return np.r_[a,b],np.r_[-np.ones(20),np.ones(20)]


@register('03.08',40,True,mode=('Режим',0,['Обучение на выборке','Один шаг для объекта']),eta=('Шаг η',.5,.05,2,.05),y=('Класс',0,['−1','+1']),w1=('Начальный w₁',.5,-2,2,.1),w2=('Начальный w₂',0,-2,2,.1))
def logistic_plane(rng,t,e,mode,eta,y,w1,w2):
    if mode:
        s=logistic(rng,min(t,12),e,eta,y,w1,w2)
        s['editableCount']=0
        s['stepLimit']=12
        s['caption']=['Уточняем веса',_ru(f"Отступ {s['metrics']['Отступ']:.3f}, потеря {s['metrics']['Потеря']:.4f}.")]
        return s
    bx,by=logistic_data()
    x,y01,ids=points(rng,e,np.c_[bx,(by>0).astype(int)])
    require_binary(y01)
    yy=2*y01-1
    X=np.c_[x,np.ones(len(x))]
    w=np.array([w1,w2,0.])
    rows=[];hist=[]
    for i in range(t+1):
        m=yy*(X@w)
        q=float(np.mean(np.logaddexp(0,-m)))
        hist.append([i,q,float(np.mean(m<0))])
        if i==t:break
        w=w+eta*(X*(yy*expit(-m))[:,None]).mean(0)
    m=yy*(X@w);weight=expit(-m)
    order=np.argsort(-weight)[:8]
    rows=[[int(ids[j])+1,int(yy[j]),float(m[j]),float(weight[j])] for j in order]
    h=np.array(hist)
    span=max(4.,float(np.max(np.abs(x)))+.4)
    return scene('Логистическая регрессия на плоскости','Объекты двух классов можно перетаскивать, добавлять или удалять: сделайте выборку линейно разделимой и проследите за ростом весов. Обводка отмечает объекты с весом больше 0,1.',
        r'w:=w+\eta\frac1n\sum_{i=1}^ny_ix_i\,\sigma(-M_i),\qquad M_i=y_i\langle w,x_i\rangle',
        {'Итерация':t,'Q':hist[-1][1],'Доля ошибок':hist[-1][2],'Наибольший вес':float(weight.max()),'‖w‖':float(np.linalg.norm(w[:2]))},
        ['Объект','y','Отступ M','Вес σ(−M)'],rows,activeRow=0,ids=ids,
        points=np.c_[x,y01],emphasis=list(np.round(np.where(weight>.1,16*weight,0),3)),classNames=['y = −1','y = +1'],axes=['x₁','x₂'],bounds=[-span,span,-span,span],
        heat=field(lambda z:(np.c_[z,np.ones(len(z))]@w>0).astype(int),(-span,span,-span,span)),
        comparison=dict(title='Логистическая потеря Q и доля ошибок по итерациям',axes=['Итерация','Значение'],cursor=t,cursorParam='__t__',
                        lines=[curve('Q',h[:,0],h[:,1]),curve('Доля ошибок',h[:,0],h[:,2])]),
        caption=['Обучаем модель',_ru(f'Итерация {t}: Q = {hist[-1][1]:.4f}, ошибок {int(round(hist[-1][2]*len(x)))} из {len(x)}. Самый весомый объект — № {rows[0][0]} с весом {rows[0][3]:.3f}.')])
