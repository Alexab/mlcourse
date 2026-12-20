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
from .neural import _deep_core,backprop,BACKPROP_PRUNE,embedding,EMBEDDING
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


def _featurize(x,f_x1sq=0,f_x2sq=0,f_cross=0):
    cols=[x[:,0],x[:,1]]
    if f_x1sq:cols.append(x[:,0]**2)
    if f_x2sq:cols.append(x[:,1]**2)
    if f_cross:cols.append(x[:,0]*x[:,1])
    return np.column_stack(cols)


def _act_fn(z,act):
    if act==1:return np.maximum(0.,z)
    if act==2:return expit(z)
    return np.tanh(z)


def _act_der(a,z,act):
    if act==1:return (z>0).astype(float)
    if act==2:return a*(1-a)
    return 1-a*a


def _predict_act(P,x,act=0,up_to=None):
    h=x
    layers=P[:-1] if up_to is None else P[:up_to]
    for W,b in layers:
        h=_act_fn(h@W+b,act)
    if up_to is not None:return h
    return expit(h@P[-1][0]+P[-1][1]).ravel()


def _train_act(x,y,sizes,iters,act=0,seed=0,lr=.03,snap=()):
    r=np.random.default_rng(seed)
    P=[(r.normal(0,(np.sqrt(2/a) if act==1 else 1/np.sqrt(a)),(a,b)),np.zeros(b)) for a,b in zip(sizes,sizes[1:])]
    m=[[np.zeros_like(W),np.zeros_like(b)] for W,b in P]
    v=[[np.zeros_like(W),np.zeros_like(b)] for W,b in P]
    shots={}
    for it in range(iters+1):
        if it in snap:shots[it]=[(W.copy(),b.copy()) for W,b in P]
        if it==iters:break
        hs,zs,acts=[x],[],[]
        for W,b in P[:-1]:
            z=hs[-1]@W+b;a=_act_fn(z,act)
            zs.append(z);acts.append(a);hs.append(a)
        p=expit(hs[-1]@P[-1][0]+P[-1][1])
        g=(p-y[:,None])/len(y)
        for k in reversed(range(len(P))):
            W,b=P[k]
            grads=(hs[k].T@g,g.sum(0))
            if k:g=(g@W.T)*_act_der(acts[k-1],zs[k-1],act)
            for j in range(2):
                m[k][j]=.9*m[k][j]+.1*grads[j]
                v[k][j]=.999*v[k][j]+.001*grads[j]**2
                step=lr*m[k][j]/(1-.9**(it+1))/(np.sqrt(v[k][j]/(1-.999**(it+1)))+1e-8)
                P[k]=(P[k][0]-step,P[k][1]) if j==0 else (P[k][0],P[k][1]-step)
    return P,shots


EPOCHS=[0,10,30,100,300,1000,3000]
NAMES=['Кольца','XOR','Спирали']
ACTS=['tanh','ReLU','sigmoid']
BOX=(-3,3,-3,3)


@lru_cache(maxsize=64)
def _play(kind,width,depth,act=0,f_x1sq=0,f_x2sq=0,f_cross=0):
    x,y=data(kind)
    xf=_featurize(x,f_x1sq,f_x2sq,f_cross)
    sizes=[xf.shape[1]]+[width]*depth+[1]
    if act==0 and not (f_x1sq or f_x2sq or f_cross):
        _,shots=train(x[:160],y[:160],sizes,EPOCHS[-1],snap=EPOCHS)
        hist=[(it,error(shots[it],x[:160],y[:160]),error(shots[it],x[160:],y[160:]),loss(shots[it],x[:160],y[:160])) for it in EPOCHS]
    else:
        _,shots=_train_act(xf[:160],y[:160],sizes,EPOCHS[-1],act=act,snap=EPOCHS)
        def err(P,a,b):return float(np.mean((_predict_act(P,a,act)>.5)!=b))
        def q(P,a,b):
            p=np.clip(_predict_act(P,a,act),1e-9,1-1e-9)
            return float(-np.mean(b*np.log(p)+(1-b)*np.log(1-p)))
        hist=[(it,err(shots[it],xf[:160],y[:160]),err(shots[it],xf[160:],y[160:]),q(shots[it],xf[:160],y[:160])) for it in EPOCHS]
    return x,y,sizes,shots,hist


@register('11.02',len(EPOCHS)-1,kind=('Данные',0,NAMES),width=('Нейронов в слое',2,1,12,1),depth=('Скрытых слоёв',1,1,3,1),act=('Активация',0,ACTS),f_x1sq=('Признак x₁²',0,['Выкл','Вкл']),f_x2sq=('Признак x₂²',0,['Выкл','Вкл']),f_cross=('Признак x₁x₂',0,['Выкл','Вкл']),neuron=('Выбранный нейрон',-1,-1,35,1))
def playground(rng,t,e,kind,width,depth,act=0,f_x1sq=0,f_x2sq=0,f_cross=0,neuron=-1):
    x,y,sizes,shots,hist=_play(kind,width,depth,act,f_x1sq,f_x2sq,f_cross)
    it,tr,te,q=hist[t]
    P=shots[it]
    count=sum(a*b+b for a,b in zip(sizes,sizes[1:]))
    rows=[[f'Скрытый {i}' if 0<i<len(sizes)-1 else ['Вход','Выход'][i>0],k,(sizes[i-1]+1)*k if i else 0] for i,k in enumerate(sizes)]
    lx=np.log10(1+np.array(EPOCHS))
    input_labels=['x₁','x₂']+(['x₁²'] if f_x1sq else [])+(['x₂²'] if f_x2sq else [])+(['x₁x₂'] if f_cross else [])
    net_layers=[{'name':'Вход','nodes':[{'label':lbl,'kind':'in'} for lbl in input_labels]}]
    flat_id=0
    for l_idx,(W,b) in enumerate(P[:-1],start=1):
        nodes=[]
        for j in range(W.shape[1]):
            out_w=float(P[l_idx][0][j,0]) if l_idx==len(P)-1 else float(np.linalg.norm(P[l_idx][0][j]))
            nodes.append({'id':j,'flatId':flat_id,'bias':float(b[j]),'outWeight':out_w})
            flat_id+=1
        net_layers.append({'name':f'Скрытый {l_idx}','nodes':nodes})
    net_layers.append({'name':'Выход','nodes':[{'label':'p','bias':float(P[-1][1][0]),'kind':'out'}]})
    edges=[[l_idx,i_in,l_idx+1,j_out,float(W[i_in,j_out])] for l_idx,(W,_) in enumerate(P) for i_in in range(W.shape[0]) for j_out in range(W.shape[1])]
    total_hidden=width*depth
    sel_ok=0<=neuron<total_hidden
    selected=None
    lines=[]
    extra_metrics={}
    if sel_ok:
        sel_layer=1+neuron//width
        sel_unit=neuron%width
        selected=[sel_layer,sel_unit]
        W_sel,b_sel=P[sel_layer-1]
        out_w=float(P[sel_layer][0][sel_unit,0]) if sel_layer==len(P)-1 else float(np.linalg.norm(P[sel_layer][0][sel_unit]))
        extra_metrics={'Нейрон':f'{sel_layer}.{sel_unit+1}','Смещение b':float(b_sel[sel_unit]),'Вес далее':out_w}
        thresh=.5 if act==2 else 0.
        heat=field(lambda z:(_predict_act(P,_featurize(z,f_x1sq,f_x2sq,f_cross),act,up_to=sel_layer)[:,sel_unit]>thresh).astype(int),BOX)
        if sel_layer==1 and not (f_x1sq or f_x2sq or f_cross):
            w1,w2=W_sel[0,sel_unit],W_sel[1,sel_unit];bb=b_sel[sel_unit]
            if abs(w2)>=abs(w1) and abs(w2)>1e-9:
                u=np.array([-3.,3.]);lines.append(curve(f'Полуплоскость {sel_layer}.{sel_unit+1}',u,-(w1*u+bb)/w2))
            elif abs(w1)>1e-9:
                v=np.array([-3.,3.]);lines.append(curve(f'Полуплоскость {sel_layer}.{sel_unit+1}',-(w2*v+bb)/w1,v))
    else:
        heat=field(lambda z:(_predict_act(P,_featurize(z,f_x1sq,f_x2sq,f_cross),act)>.5).astype(int),BOX)
    net=dict(playground=True,layerSizes=sizes,inputLabels=input_labels,activation=ACTS[act],selected=selected,neuronParam='neuron',
             featureToggles=[{'key':'f_x1sq','label':'x₁²','active':bool(f_x1sq)},{'key':'f_x2sq','label':'x₂²','active':bool(f_x2sq)},{'key':'f_cross','label':'x₁x₂','active':bool(f_cross)}],
             layers=net_layers,edges=edges)
    hint=('Один скрытый слой из двух нейронов задаёт пересечение двух полуплоскостей: кольцо так не вырезать.' if kind==0 and depth==1 and width<3 and not (f_x1sq or f_x2sq or f_cross) else
          'Три и более нейрона уже дают выпуклый многоугольник вокруг внутреннего кольца.' if kind==0 and depth==1 else
          'Двух нейронов достаточно (XOR — разность ИЛИ и И), но градиент застрял в локальном минимуме — недостаток обратного распространения.' if kind==1 and width>=2 and t==len(EPOCHS)-1 and tr>.1 else
          'Двух нейронов достаточно: XOR — разность ИЛИ и И.' if kind==1 and width>=2 else
          'Спирали требуют многих нейронов или нескольких слоёв.' if kind==2 else 'Сравните с другими настройками.')
    return scene('Ширина и глубина сети',f'{NAMES[kind]}: 160 обучающих точек, 80 контрольных. Нажимайте на скрытый нейрон на схеме ниже, чтобы увидеть его полуплоскость, и включайте нелинейные признаки x₁², x₂², x₁x₂.',
        r'a(x)=\sigma\big(w^\top\varphi(W_L\cdots\varphi(W_1x+b_1)\cdots+b_L)+w_0\big)',
        {'Итераций':it,'Параметров':count,'Ошибка на обучении':tr,'Ошибка на контроле':te,'Q':q,**extra_metrics},
        ['Слой','Нейронов','Параметров'],rows,
        points=np.c_[x[:160],y[:160]],heat=heat,lines=lines,bounds=list(BOX),classNames=['Класс 0','Класс 1'],network=net,
        comparison=dict(title='Доля ошибок от числа итераций',axes=['lg(1 + итераций)','Доля ошибок'],cursor=lx[t],cursorParam={'param':'__t__','values':[float(v) for v in lx]},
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


@register('11.06',10,drop=('Доля отключения',.5,0,.9,.05),train=('Режим',1,['Применение','Inverted dropout','Обычный dropout','Применение обычного']),kind=('Активация',1,['Сигмоида','ReLU','Leaky ReLU','PReLU']),scale=('Масштаб весов',1,.1,3,.1),slope=('Наклон PReLU',.2,0,1,.05))
def dropout(rng,t,e,drop,train,kind,scale,slope):
    s=_deep_core(rng,t,e,scale,kind,slope,drop=drop,train=train,bn=0,title='Dropout и распространение сигнала',
                 cap=['Проверяем слой',f'Слой {t}: разброс активаций по слою, доля отключения p = {drop:g}.'])
    errs=_dropout_curve()
    s['comparison']=dict(title='Сеть 2–32–32–1, 100 точек, 15 % меток инвертированы: доля ошибок от доли отключения p',axes=['p','Доля ошибок'],cursor=drop,cursorParam='drop',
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
embeddings.__name__='embedding'


if __name__=='__main__':
    DROPOUT_FILE.write_text(json.dumps(dict(setup=DROPOUT_SETUP,drops=DROPS,errors=compute_dropout_curve().round(6).tolist()),indent=1)+'\n',encoding='utf8')
