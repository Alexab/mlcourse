"""Lecture 11 scenes built on a small NumPy perceptron.

The same trainer serves the width/depth playground (11.02), the pruning curve
(11.05), the dropout complexity curve (11.06) and the summary (11.12).
"""
from functools import lru_cache
from pathlib import Path
import json
import numpy as np
from scipy.special import expit
from . import register,scene,curve,field
from .neural import deep,DEEP,backprop,BACKPROP_PRUNE,embedding,EMBEDDING
from .sequence import negative_pairs,NEGATIVE
from .ensemble2 import _ru




def data(kind,n=240,seed=0):
    r=np.random.default_rng(seed)
    y=np.arange(n)%2
    if kind==0:
        a=r.uniform(0,2*np.pi,n)
        rad=np.where(y,1.,2.)+r.normal(0,.22,n)
        x=np.c_[rad*np.cos(a),rad*np.sin(a)]
    elif kind==1:
        x=r.uniform(-2.4,2.4,(n,2))
        y=((x[:,0]>0)^(x[:,1]>0)).astype(int)
        x=x+r.normal(0,.15,x.shape)
    else:
        s=np.sqrt(r.uniform(.03,1,n))*3*np.pi
        x=np.c_[s*np.cos(s+np.pi*y),s*np.sin(s+np.pi*y)]*.8/np.pi+r.normal(0,.1,(n,2))
    return x,y.astype(float)


def init(sizes,seed=0):
    r=np.random.default_rng(seed)
    return [(r.normal(0,1/np.sqrt(a),(a,b)),np.zeros(b)) for a,b in zip(sizes,sizes[1:])]


def predict(P,x):
    h=x
    for W,b in P[:-1]:h=np.tanh(h@W+b)
    return expit(h@P[-1][0]+P[-1][1]).ravel()


def loss(P,x,y):
    p=np.clip(predict(P,x),1e-9,1-1e-9)
    return -np.mean(y*np.log(p)+(1-y)*np.log(1-p))


def train(x,y,sizes,iters,seed=0,drop=0.,lr=.03,snap=()):
    """Full-batch Adam on mean cross-entropy; inverted dropout on hidden layers."""
    P=init(sizes,seed)
    r=np.random.default_rng(seed+1)
    m=[[np.zeros_like(W),np.zeros_like(b)] for W,b in P]
    v=[[np.zeros_like(W),np.zeros_like(b)] for W,b in P]
    shots={}
    for it in range(iters+1):
        if it in snap:shots[it]=[(W.copy(),b.copy()) for W,b in P]
        if it==iters:break
        hs,raw,masks=[x],[],[]
        for W,b in P[:-1]:
            h=np.tanh(hs[-1]@W+b)
            mask=(r.random(h.shape)>=drop)/(1-drop) if drop else 1.
            raw.append(h);masks.append(mask);hs.append(h*mask)
        p=expit(hs[-1]@P[-1][0]+P[-1][1])
        g=(p-y[:,None])/len(y)
        for k in reversed(range(len(P))):
            W,b=P[k]
            grads=(hs[k].T@g,g.sum(0))
            if k:g=(g@W.T)*masks[k-1]*(1-raw[k-1]**2)
            for j in range(2):
                m[k][j]=.9*m[k][j]+.1*grads[j]
                v[k][j]=.999*v[k][j]+.001*grads[j]**2
                step=lr*m[k][j]/(1-.9**(it+1))/(np.sqrt(v[k][j]/(1-.999**(it+1)))+1e-8)
                P[k]=(P[k][0]-step,P[k][1]) if j==0 else (P[k][0],P[k][1]-step)
    return P,shots


def error(P,x,y):
    return float(np.mean((predict(P,x)>.5)!=y))


EPOCHS=[0,10,30,100,300,1000,3000]
NAMES=['Кольца','XOR','Спирали']
BOX=(-3,3,-3,3)


@lru_cache(maxsize=64)
def _play(kind,width,depth):
    x,y=data(kind)
    sizes=[2]+[width]*depth+[1]
    _,shots=train(x[:160],y[:160],sizes,EPOCHS[-1],snap=EPOCHS)
    hist=[(it,error(shots[it],x[:160],y[:160]),error(shots[it],x[160:],y[160:]),loss(shots[it],x[:160],y[:160])) for it in EPOCHS]
    return x,y,sizes,shots,hist


@register('11.02',len(EPOCHS)-1,kind=('Данные',0,NAMES),width=('Нейронов в слое',2,1,12,1),depth=('Скрытых слоёв',1,1,3,1))
def playground(rng,t,e,kind,width,depth):
    x,y,sizes,shots,hist=_play(kind,width,depth)
    it,tr,te,q=hist[t]
    P=shots[it]
    count=sum(a*b+b for a,b in zip(sizes,sizes[1:]))
    rows=[[f'Скрытый {i}' if 0<i<len(sizes)-1 else ['Вход','Выход'][i>0],k,(sizes[i-1]+1)*k if i else 0] for i,k in enumerate(sizes)]
    lx=np.log10(1+np.array(EPOCHS))
    hint=('Один скрытый слой из двух нейронов задаёт пересечение двух полуплоскостей: кольцо так не вырезать.' if kind==0 and depth==1 and width<3 else
          'Три и более нейрона уже дают выпуклый многоугольник вокруг внутреннего кольца.' if kind==0 and depth==1 else
          'Двух нейронов достаточно (XOR — разность ИЛИ и И), но градиент застрял в локальном минимуме — недостаток обратного распространения.' if kind==1 and width>=2 and t==len(EPOCHS)-1 and tr>.1 else
          'Двух нейронов достаточно: XOR — разность ИЛИ и И.' if kind==1 and width>=2 else
          'Спирали требуют многих нейронов или нескольких слоёв.' if kind==2 else 'Сравните с другими настройками.')
    return scene('Ширина и глубина сети',f'{NAMES[kind]}: 160 обучающих точек, 80 контрольных. Скрытые нейроны с th, выход — сигмоида, обучение — полный градиент с адаптивным шагом. Шаг — число итераций.',
        r'a(x)=\sigma\big(w^\top\varphi(W_L\cdots\varphi(W_1x+b_1)\cdots+b_L)+w_0\big)',
        {'Итераций':it,'Параметров':count,'Ошибка на обучении':tr,'Ошибка на контроле':te,'Q':q},
        ['Слой','Нейронов','Параметров'],rows,
        points=np.c_[x[:160],y[:160]],heat=field(lambda z:(predict(P,z)>.5).astype(int),BOX),bounds=list(BOX),classNames=['Класс 0','Класс 1'],
        comparison=dict(title='Доля ошибок от числа итераций',axes=['lg(1 + итераций)','Доля ошибок'],cursor=lx[t],
                        lines=[curve('Обучение',lx,[h[1] for h in hist]),curve('Контроль',lx,[h[2] for h in hist])]),
        caption=['Обучаем сеть',_ru(f'Итераций {it}: ошибка на обучении {tr:.3f}, на контроле {te:.3f}. ')+hint])


@lru_cache(maxsize=1)
def _pruning():
    x,y=data(0,seed=3)
    sizes=[2,8,1]
    P,_=train(x[:160],y[:160],sizes,500)
    flat=[(k,j,i) for k,(W,_) in enumerate(P) for i in range(W.shape[0]) for j in range(W.shape[1])]
    def setw(P,idx,val):
        Q=[(W.copy(),b.copy()) for W,b in P]
        for (k,j,i),u in zip(idx,val):Q[k][0][i,j]=u
        return Q
    w=np.array([P[k][0][i,j] for k,j,i in flat])
    base=loss(P,x[:160],y[:160])
    h=1e-3
    H=np.array([(loss(setw(P,[f],[u+h]),x[:160],y[:160])-2*base+loss(setw(P,[f],[u-h]),x[:160],y[:160]))/h**2 for f,u in zip(flat,w)])
    S=.5*H*w**2
    orders={'По значимости S':np.argsort(S),'По модулю веса':np.argsort(abs(w)),'Случайно':np.random.default_rng(0).permutation(len(w))}
    curves={}
    for name,o in orders.items():
        qs=[loss(setw(P,[flat[i] for i in o[:k]],[0]*k),x[:160],y[:160]) for k in range(17)]
        curves[name]=qs
    return 16,curves


@register('11.05',5,**BACKPROP_PRUNE)
def pruning(rng,t,e,**kw):
    s=backprop(rng,t,e,**kw)
    n,curves=_pruning()
    k=np.arange(n+1)
    s['comparison']=dict(title='Сеть 2–8–1 на кольцах: потеря Q на обучении после удаления k связей без дообучения',axes=['k','Q'],cursor=6,
        lines=[curve(name,k,q) for name,q in curves.items()])
    return s


DROPS=[0,.2,.4,.5,.6,.7]


DROPOUT_SETUP=dict(n=500,seed=5,flip=.15,train=100,sizes=[2,32,32,1],iters=1000,lr=.02,seeds=3)
DROPOUT_FILE=Path(__file__).with_name('dropout_curve.json')


def compute_dropout_curve():
    """Train the 2–32–32–1 network for every dropout rate (about 6 s)."""
    c=DROPOUT_SETUP
    x,y=data(0,n=c['n'],seed=c['seed'])
    flip=np.random.default_rng(c['seed']).random(len(y))<c['flip']
    yt=np.where(flip,1-y,y)
    k=c['train'];out=[]
    for p in DROPS:
        errs=[]
        for seed in range(c['seeds']):
            P,_=train(x[:k],yt[:k],c['sizes'],c['iters'],seed=seed,drop=p,lr=c['lr'])
            errs.append((error(P,x[:k],yt[:k]),error(P,x[k:],y[k:])))
        out.append(np.mean(errs,0))
    return np.array(out)


@lru_cache(maxsize=1)
def _dropout_curve():
    # The curve is precomputed by `python -m mlcourse.experiments.neural2`; tests check it against a fresh run.
    if DROPOUT_FILE.exists():
        saved=json.loads(DROPOUT_FILE.read_text(encoding='utf8'))
        if saved['setup']==DROPOUT_SETUP and saved['drops']==DROPS:return np.array(saved['errors'])
    return compute_dropout_curve()


@register('11.06',10,**DEEP)
def dropout(rng,t,e,**kw):
    s=deep(rng,t,e,**kw)
    errs=_dropout_curve()
    s['comparison']=dict(title='Сеть 2–32–32–1, 100 точек, 15 % меток инвертированы: доля ошибок от доли отключения p',axes=['p','Доля ошибок'],cursor=kw['drop'],
        lines=[curve('Обучение',DROPS,errs[:,0]),curve('Контроль',DROPS,errs[:,1])])
    return s


@register('11.11',30,part=('Часть',0,['Окно контекста','Отрицательные пары']),**EMBEDDING,**NEGATIVE)
def embeddings(rng,t,e,part,window,target,eta,neg,rate):
    if part:return negative_pairs(rng,t,e,neg,rate)
    return embedding(rng,t,e,window,target,eta)


SUMMARY=['Логистическая регрессия','SVM с гауссовым ядром','Сеть: 1 слой, 4 нейрона','Сеть: 2 слоя по 32 нейрона']


@lru_cache(maxsize=1)
def _summary():
    from sklearn.linear_model import LogisticRegression
    from sklearn.svm import SVC
    from sklearn.neural_network import MLPClassifier
    from sklearn.model_selection import cross_val_score
    import warnings
    x,y=data(2,n=300,seed=7)
    models=[LogisticRegression(),SVC(C=10,gamma=1.),MLPClassifier((4,),activation='tanh',solver='lbfgs',max_iter=2000,random_state=0),
            MLPClassifier((32,32),activation='tanh',solver='lbfgs',max_iter=2000,random_state=0)]
    out=[]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        for name,m in zip(SUMMARY,models):
            acc=cross_val_score(m,x,y,cv=5).mean()
            out.append((name,acc,m.fit(x,y)))
    return x,y,out


@register('11.12',len(SUMMARY)-1)
def network_summary(rng,t,e):
    x,y,out=_summary()
    name,acc,m=out[t]
    params=['3','опорные векторы и C, γ','4·3 + 5 = 17','32·3 + 32·33 + 33 = 1185']
    rows=[[n,p,a] for (n,a,_),p in zip(out,params)]
    return scene('Сеть и SVM на одних данных','300 точек «две спирали». Доля верных ответов — на пятикратном скользящем контроле. Шаг меняет метод.',
        r'a(x)=\sigma\big(w^\top\varphi(Wx+b)+w_0\big)\quad\text{и}\quad a(x)=\mathrm{sign}\Big(\sum_i\lambda_iy_iK(x_i,x)-w_0\Big)',
        {'Метод':name,'Доля верных (CV)':acc},
        ['Метод','Параметры','Доля верных (CV)'],rows,activeRow=t,
        points=np.c_[x,y],heat=field(lambda z:m.predict(z).astype(int),BOX),bounds=list(BOX),classNames=['Класс 0','Класс 1'],
        caption=['Меняем метод',_ru(f'{name}: доля верных {acc:.3f}.')])


# The interface chooses step captions and control visibility by engine name.
pruning.__name__='backprop'
dropout.__name__='deep'
embeddings.__name__='embedding'


if __name__=='__main__':
    DROPOUT_FILE.write_text(json.dumps(dict(setup=DROPOUT_SETUP,drops=DROPS,errors=compute_dropout_curve().round(6).tolist()),indent=1)+'\n',encoding='utf8')
