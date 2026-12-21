import numpy as np
from scipy.special import expit, softmax, log_softmax
from scipy.signal import correlate2d
from . import register,scene,curve,field

@register('11.01',3,w1=('Вес x₁',1,-3,3,.1),w2=('Вес x₂',1,-3,3,.1),b=('Сдвиг',-.5,-3,3,.1),cross=('Вес произведения',0,-3,3,.1),goal=('Цель',2,['И','ИЛИ','XOR','НЕ x₁']))
def neuron(rng,t,e,w1,w2,b,cross,goal):
    x=np.array([[0,0],[0,1],[1,0],[1,1]])
    y=np.array([[0,0,0,1],[0,1,1,1],[0,1,1,0],[1,1,0,0]])[goal]
    score=lambda v:np.round(v@[w1,w2]+b+cross*v.prod(1),12)
    pred=lambda v:(score(v)>0).astype(int)
    return scene('Граница логической функции','Нейрон включается при строго положительном входе. Установите вес произведения равным нулю, чтобы проверить возможности линейной модели.',
      rf's={w1}x_1+({w2})x_2+({cross})x_1x_2+({b})',{'Вход':score(x)[t],'Выход':pred(x)[t],'Ошибок':sum(pred(x)!=y)},
      ['x₁','x₂','Цель','s','Выход'],[[*a,j,z,p] for a,j,z,p in zip(x,y,score(x),pred(x))],
      points=np.c_[x,y],active=t,dotParam='__t__',classNames=['Цель 0','Цель 1'],axes=['Вход x₁','Вход x₂'],heat=field(pred,(-.5,1.5,-.5,1.5)))


def backward(w,x,y):
    # 2 inputs, 2 hidden units, 1 output. Biases occupy the last column.
    h=expit(w[:6].reshape(2,3)@x)
    p=expit(w[6:8]@h+w[8])
    delta=(p-y)*p*(1-p)
    dh=delta*w[6:8]*h*(1-h)
    return .5*(p-y)**2,h,p,np.r_[np.outer(dh,x).ravel(),delta*h,delta]


BACKPROP_PRUNE=dict(x1=('x₁',1,0,1,1),x2=('x₂',0,0,1,1),w1=('Ребро x₁ → h₁',.8,-3,3,.1),edge=('Удаляемый параметр',0,['x₁ → h₁','x₂ → h₁','b₁','x₁ → h₂','x₂ → h₂','b₂','h₁ → p','h₂ → p','c выхода']))


@register('11.03',5,x1=('x₁',1,0,1,1),x2=('x₂',0,0,1,1),w1=('Ребро x₁ → h₁',.8,-3,3,.1),eta=('Темп η',.5,.1,2,.1),edge=('Производная',0,['x₁ → h₁','x₂ → h₁','b₁','x₁ → h₂','x₂ → h₂','b₂','h₁ → p','h₂ → p','c выхода']))
def backprop(rng,t,e,x1,x2,w1,edge,eta=None):
    x=np.array([x1,x2,1.]); y=x1^x2
    w=np.array([w1,-.4,.1,-.6,1.,-.2,.7,-.5,.15])
    L,h,p,g=backward(w,x,y)
    eps=1e-5
    num=np.array([(backward(w+d,x,y)[0]-backward(w-d,x,y)[0])/(2*eps) for d in np.eye(9)*eps])
    # Exact same perturbation for both sides of the second central difference.
    delta=np.eye(9)[edge]*1e-3
    curvature=(backward(w+delta,x,y)[0]-2*L+backward(w-delta,x,y)[0])/1e-6
    removed=w.copy()
    removed[edge]=0
    actual=backward(removed,x,y)[0]-L
    pruning=eta is None
    w2=removed if pruning else w-eta*g
    new,h2,p2,_=backward(w2,x,y)
    text=['Сложите взвешенные входы двух скрытых нейронов и прибавьте их смещения.','Для обоих скрытых узлов применена сигмоида. Последний нейрон объединяет их выходы.','Сигнал ошибки выхода равен (p−y)p(1−p).','Каждая скрытая ошибка получает множитель веса выходного ребра и h(1−h).','Градиент веса равен произведению ошибки узла на вход ребра. Сверьте его с центральной разностью.','Все веса обновляем одновременно. При нулевой производной значение сохраняется. Показан повторный прямой проход, таблица сохраняет исходные значения.']
    formula=[r'h=\sigma(Wx+b)',rf'p=\sigma({w[6]}h_1+({w[7]})h_2+{w[8]})={p:.5f}',rf'\delta=({p:.4f}-{y}){p:.4f}(1-{p:.4f})={((p-y)*p*(1-p)):.5f}',r'\delta_j=\delta v_jh_j(1-h_j)',rf'\partial_{{w_{{{edge+1}}}}} L={g[edge]:.7f}',rf'w^\prime_{{{edge+1}}}={w[edge]:.3f}-{eta}\cdot({g[edge]:.6f})']
    if pruning:
        text[4]='Сравните оценку только по кривизне с оценкой по двум членам и с фактическим изменением потери. На следующем шаге обнулим выбранный параметр.'
        text[5]='Обнулили один параметр, остальные сохранены. На схеме новый выход. Положительное ΔL означает ухудшение.'
        formula[4]=rf'H_{{jj}}\approx {curvature:.6f},\quad g_j={g[edge]:.6f}'
        formula[5]=rf'\Delta L={new:.6f}-{L:.6f}\approx {actual:.6f}'
    return scene('Цена удаления параметра' if pruning else 'От входа к градиенту',text[t],formula[t],{'Цель XOR':y,'p':p2 if t==5 else p,'L':new if t==5 else L,**({'Ошибка проверки':abs(num[edge]-g[edge])} if t>=4 else {}),
         **({'½Hⱼⱼwⱼ²':.5*curvature*w[edge]**2,'С линейным членом':.5*curvature*w[edge]**2-g[edge]*w[edge],'ΔL при удалении':actual} if t==4 or (pruning and t==5) else {})},
      ['Параметр','Исходный','∂L/∂w','Разность','Новый'],[[f"{i+1} · {('x₁→h₁','x₂→h₁','b₁','x₁→h₂','x₂→h₂','b₂','h₁→p','h₂→p','c')[i]}",v,a if t>=3 else None,b if t>=4 else None,c if t>=5 else None] for i,(v,a,b,c) in enumerate(zip(w,g,num,w2))],active=edge,
      network={'phase':t,'removed':pruning,'layers':[[x1,x2],h if t<5 else h2,[p if t<5 else p2]],'weights':w if t<5 else w2,'edge':edge,'reverse':2<=t<5})


def _deep_core(rng,t,e,scale,kind,slope,drop,train,bn,title='Распространение сигнала по слоям',cap=None):
    x=rng.normal(size=(48,24))
    rows=[]
    tape=[]
    for i in range(11):
        rows.append([i,x.mean(),x.std(),np.mean(x==0)])
        if i==10:break
        w=rng.normal(0,scale/np.sqrt(24),(24,24))
        z=x@w
        std=np.sqrt(z.var(0)+1e-5)
        if bn:z=(z-z.mean(0))/std
        x=expit(z) if kind==0 else np.maximum(z,0)+np.minimum(z,0)*[0,0,.01,slope][kind]
        mask=rng.random(x.shape)>=drop
        mult=[1,mask/(1-drop),mask,1-drop][train]
        der=x*(1-x) if kind==0 else np.where(z>0,1,[0,0,.01,slope][kind])
        tape.append((w,z,std,der*mult))
        x=x*mult
    # Backpropagate the same random linear probe at the output of layer 10.
    g=rng.normal(size=x.shape)
    rows[10].append(g.std())
    for i in reversed(range(10)):
        w,z,std,der=tape[i]
        g=g*der
        if bn:g=(g-g.mean(0)-z*(g*z).mean(0))/std
        g=g@w.T
        rows[i].append(g.std())
    kw=dict(caption=cap) if cap else {}
    return scene(title,'В каждом слое 24 признака. По горизонтали идёт номер слоя. '+('При обучении PReLU наклон отрицательной ветви изменяется градиентом, здесь задаётся вручную. ' if kind==3 else '')+'Назад распространяем градиент одной и той же случайной линейной функции выходов. '+('Включена нормализация по пакету.' if bn else 'Нормализация отключена.'),
        r'\hat z=(z-\mu_B)/\sqrt{v_B+10^{-5}}' if bn else [rf'\sigma_W={scale:g}/\sqrt{{24}}\approx {scale/np.sqrt(24):.4f}',r'\tilde h=m\odot h/(1-p)',r'\tilde h=m\odot h',r'\tilde h=(1-p)h'][train],
        {'Слой':t,'Разброс':rows[t][2],'Доля нулей':rows[t][3],'σ градиента':rows[t][4]},
        ['Слой','Среднее','σ','Нули','σ градиента'],rows,active=t,cursor=t,cursorParam='__t__',focus=[t,rows[t][2]],focusParam='__t__',
        lines=[curve('σ активаций',range(11),np.array(rows)[:,2]),curve('σ градиента',range(11),np.array(rows)[:,4])],**kw)


@register('11.04',10,scale=('Масштаб весов',1,.1,3,.1),kind=('Активация',1,['Сигмоида','ReLU','Leaky ReLU','PReLU']),bn=('Нормализация',0,['Выкл','По пакету']),slope=('Наклон PReLU',.2,0,1,.05))
def deep(rng,t,e,scale,kind,bn,slope):
    return _deep_core(rng,t,e,scale,kind,slope,drop=0,train=0,bn=bn)


@register('11.07',35,True,source=('Изображение',0,['Учебное 7 × 7','Цифра из digits']),digit=('Цифра',3,0,9,1),kind=('Фильтр',0,['Вертикаль','Горизонталь','Среднее','Контраст']),pixel=('Центральный пиксель',1,0,1,.1),stride=('Шаг',1,1,2,1),pool=('Объединение',0,['Максимум','Среднее']))
def conv(rng,t,e,kind,pixel,stride,pool,source=0,digit=3):
    if source:
        from mlcourse.datasets import xy
        x,y=xy('digits')
        img=x.values[list(y.values).index(digit)].reshape(8,8)/16
    else:
        img=np.zeros((7,7));img[1:6,3:6]=1;img[3,3]=pixel
    k=np.array([[[-1,0,1]]*3,[[-1,-1,-1],[0,0,0],[1,1,1]],np.ones((3,3))/9,[[0,-1,0],[-1,5,-1],[0,-1,0]]])[kind]
    k=k.astype(float)
    for index,change in (e.items() if not source else []):
        i=int(index)
        if change is not None and 0<=i<58:
            if i<49:img.flat[i]=np.clip(change[0],0,1)
            else:k.flat[i-49]=np.clip(change[0],-9,9)
    z=correlate2d(img,k,mode='valid')[::stride,::stride]
    r,c=np.unravel_index(t%z.size,z.shape)
    patch=img[r*stride:r*stride+3,c*stride:c*stride+3]
    block=z[:2,:2]
    return scene('Свёрточный слой',('Цифра из набора digits, 8 × 8 пикселей, яркость от 0 до 1. Нажмите на ячейку матрицы «Отклик», чтобы проверить её окно. ' if source else 'Нажимайте или ведите кистью по клеткам 7 × 7, чтобы менять пиксели, нажмите на вес ядра или на ячейку матрицы «Отклик» для проверки окна. ')+'Рамка показывает выбранное окно без дополнения границ. Операция использует прямой порядок весов, как кросс-корреляция. Объединение применяется к левому верхнему блоку 2 × 2.',
        rf'Y_{{{r},{c}}}=\sum_{{u,v}} K_{{uv}} X_{{{r*stride}+u,{c*stride}+v}}\approx {z[r,c]:.4f}',{'Ширина':len(z),'Ответ':z[r,c],'Pooling':block.max() if not pool else block.mean()},
        ['Вход','Вес','Произведение'],zip(patch.ravel(),k.ravel(),(patch*k).ravel()),
        matrixTitle=f'Цифра {digit}' if source else 'Входное изображение',pixelEditor=not source,stepLimit=z.size-1,outputBox=[r,c,1],matrix=img,matrixBox=[r*stride,c*stride,3],matrices=[['Ядро',k],['Отклик',z]])


@register('11.08',7,mode=('Структура',0,['Сигнал','Кольцо','Решётка 2 × 4','Граф со связями']),hops=('Слоёв',1,1,4,1))
def graph(rng,t,e,mode,hops):
    n=8
    if mode==2:
        # Pixels of a 2 × 4 image: horizontal and vertical neighbours.
        a=np.eye(n)
        for i in range(n):
            for j in range(n):
                r1,c1=divmod(i,4);r2,c2=divmod(j,4)
                if abs(r1-r2)+abs(c1-c2)==1:a[i,j]=1
    else:
        a=np.eye(n)+np.eye(n,k=1)+np.eye(n,k=-1)
        if mode:a[0,-1]=a[-1,0]=1
        if mode==3:a[1,6]=a[6,1]=a[2,5]=a[5,2]=1
    transition=a/a.sum(1,keepdims=True)
    signal=np.eye(n)[t]
    propagation=np.linalg.matrix_power(transition,hops)
    response=propagation@signal
    angle=np.arange(n)*np.pi/4
    x=np.c_[np.arange(n)%4,-(np.arange(n)//4)] if mode==2 else np.c_[np.cos(angle),np.sin(angle)] if mode else np.c_[range(n),np.zeros(n)]
    return scene('Распространение локального сигнала','Импульс в выбранной вершине распространяется через усреднение по соседям с учётом самой вершины. Один слой передаёт информацию через одно ребро.',
        r'h^{(l+1)}=D^{-1}(A+I)h^{(l)}',{'Вершина':t,'Узлов с откликом':sum(response>0)},['Узел','Вход','Выход'],zip(range(n),signal,response),active=t,
        points=np.c_[x,signal],labels=list(range(n)),links=[[x[i],x[j]] for i,j in zip(*np.where(np.triu(a,1)))],emphasis=6*response,diagram=True,matrix=propagation,matrixAxes=list(range(n)),matrixBox=[0,t,n,1],
        dotParam='__t__',matrixTitle=f'После усреднения · слоёв {hops} · источник в столбце {t}')


@register('11.09 11.10',24,mode=('Ячейка',1,['RNN','LSTM','GRU']),w=('Вес рекурсии',.85,-1.5,1.5,.05),f=('Сохранение',.85,.05,1,.05),output=('Вентиль выхода',.8,.1,1,.1),reset=('Сброс r',.5,0,1,.05))
def memory(rng,t,e,mode,w,f,output,reset=.5):
    def simulate(x):
        h=c=0
        values=[]
        for i in range(25):
            u=x if i==0 else 0
            if mode==0:h=np.tanh(u+w*h);c=h
            if mode==1:
                c=f*c+(.9 if i==0 else .1)*np.tanh(u+w*h)
                h=output*np.tanh(c)
            if mode==2:h=f*h+(1-f)*np.tanh(u+reset*w*h);c=h
            values.append([i,u,c,h])
        return np.array(values)
    a=simulate(1)
    g=(simulate(1.00001)[:,3]-simulate(.99999)[:,3])/2e-5
    last_h=a[t-1,3] if t else 0
    last_c=a[t-1,2] if t else 0
    candidate=np.tanh(a[t,1]+w*last_h*(reset if mode==2 else 1))
    write=(.9 if t==0 else .1) if mode==1 else 1-f
    gates=None if not mode else dict(previous=last_c,old=f*last_c,new=write*candidate,candidate=candidate,retain=f,
                                     write=write,output=output if mode==1 else None,value=a[t,2],h=a[t,3])
    description=['Выход и состояние совпадают.','Запись с коэффициентом 0,9 на первом такте и 0,1 далее. При w = 0 после импульса запись исчезает.','Сброс r регулирует участие прошлого в кандидате. Сохранение z задаёт долю прошлого.'][mode]
    return scene('След импульса · '+['RNN','LSTM','GRU'][mode],description+' Чувствительность к первому входу измерена центральной разностью.',
        [r'h_t=\tanh(x_t+wh_{t-1})',r'c_t=fc_{t-1}+i_t\tanh(x_t+wh_{t-1})',r'h_t=zh_{t-1}+(1-z)\tilde h_t'][mode],
        {'Такт':t,'Состояние':a[t,2],'Выход':a[t,3],'∂h/∂x₀':g[t]},['t','Вход','c','h','Производная'],np.c_[a,g],gates=gates,active=t,cursor=t,cursorParam='__t__',focus=[t,a[t,3]],focusParam='__t__',
        lines=[curve('Выход' if mode==1 else 'Выход и состояние',a[:,0],a[:,3]),
               *([curve('Память',a[:,0],a[:,2])] if mode==1 else []),curve('Производная',a[:,0],g)])


EMBEDDING=dict(window=('Радиус контекста',1,1,2,1),target=('Слово',0,['датчик','сенсор','насос','мотор']),eta=('Шаг',.6,.1,2,.1))


def embedding(rng,t,e,window,target,eta):
    corpus=['датчик измеряет ток','сенсор измеряет ток','датчик измеряет расход','сенсор измеряет расход','мотор вращает насос','насос подаёт воду','мотор потребляет ток','насос потребляет ток','сенсор проверяет мотор','датчик проверяет насос']
    words=list(dict.fromkeys(' '.join(corpus).split()))
    n=len(words)
    counts=np.zeros((n,n))
    for line in corpus:
        ids=[words.index(w) for w in line.split()]
        for i,a in enumerate(ids):
            for j,b in enumerate(ids):
                if 0<abs(i-j)<=window:counts[a,b]+=1
    i=words.index(['датчик','сенсор','насос','мотор'][target])
    U,V=rng.normal(0,.35,(2,n,3))
    empirical=counts/counts.sum(1,keepdims=True)
    previous=None
    for step in range(t+1):
        # Align successive projections. SVD may flip axes between adjacent steps.
        centered=U-U.mean(0)
        coords=centered@np.linalg.svd(centered,full_matrices=False)[2][:2].T
        if previous is not None:
            left,_,right=np.linalg.svd(coords.T@previous)
            coords=coords@(left@right)
        previous=coords
        p=softmax(U@V.T,axis=1)
        if step==t:break
        diff=p-empirical
        U,V=U-eta*diff@V,V-eta*diff.T@U
    norm=U/np.maximum(np.linalg.norm(U,axis=1,keepdims=True),1e-9)
    sim=norm@norm[i]
    order=np.argsort(-sim)
    return scene('Соседи по контексту','Полный softmax на учебном корпусе из десяти предложений. В матрице выделена строка выбранного слова. Оси проекции согласованы между шагами, сама проекция может меняться. Близость определяется в трёх координатах до проекции.',
        r'p(j\mid i)=\mathrm{softmax}(UV^\top)_{ij}',{'Слово':words[i],'Ближайшее':words[order[1]],'Сумма кросс-энтропий':-np.sum(empirical*log_softmax(U@V.T,axis=1))},
        ['Слово','Частота','Вероятность','Косинус'],[(words[j],counts[i,j],p[i,j],sim[j]) for j in order],
        matrix=counts,matrixTitle='Число пар · строка задаёт центр, столбец — контекст',matrixBox=[i,0,1,n],matrixAxes=words,rowPoints=order,points=np.c_[coords,np.arange(n)==i],labels=words,corpus=corpus)


@register('P.11',4,x1=('x₁',1,0,1,1),x2=('x₂',1,0,1,1),y=('Ответ y',1,0,1,1),w1=('Вес W₁₁',1,-2,2,.1),edge=('Проверить',0,['W₁₁','W₁₂','W₂₁','W₂₂']))
def hidden_gradient(rng,t,e,x1,x2,y,w1,edge):
    # Reuse the analytic 2-2-1 calculation, leaving the three bias terms fixed at zero.
    x=np.array([x1,x2,1.])
    w=np.array([w1,0.,0.,0.,1.,0.,1.,1.,0.])
    loss,h,p,g=backward(w,x,y)
    ids=[0,1,3,4]
    names=['W₁₁','W₁₂','W₂₁','W₂₂']
    delta=(p-y)*p*(1-p)
    eps=1e-5
    slopes=[(backward(w+d,x,y)[0]-backward(w-d,x,y)[0])/(2*eps) for d in np.eye(9)[ids]*eps]
    title=['Скрытые узлы','Выход','Сигнал ошибки','Скрытый слой','Центральная разность'][t]
    note=['Применяем сигмоиду отдельно к двум компонентам Wx. Смещений нет.',
          'Оба выходных веса равны единице. Сложите h₁ и h₂ и примените сигмоиду.',
          f'При цели {y} получаем сигнал выхода δ = {delta:.6f}.',
          'Умножаем сигнал выхода на вес связи и производную сигмоиды в каждом скрытом узле.',
          f'Выбран вес {names[edge]}. Меняем только его на ±0,00001. Сравните последнюю колонку с аналитической производной.'][t]
    formulas=[r'h=\sigma(Wx)',r'p=\sigma(h_1+h_2)',r'\delta=(p-y)p(1-p)',
              r'\delta_j=\delta v_jh_j(1-h_j)',r'\frac{\partial L}{\partial W_{ji}}=\delta_j x_i']
    return scene('Градиент без смещений',note,formulas[t],
        {'h₁':h[0],'h₂':h[1],**({'p':p,'L':loss} if t else {}),**({'δ':delta} if t>=2 else {})},
        ['Вес','Значение','δⱼ','∂L/∂Wⱼᵢ','Разность'][:2+int(t>=3)+2*int(t>=4)],
        [[names[j],w[k]]+([delta*h[j//2]*(1-h[j//2])] if t>=3 else [])+([g[k],slopes[j]] if t>=4 else []) for j,k in enumerate(ids)],
        active=edge,network=dict(phase=t,layers=[[x1,x2],h,[p if t else None]],weights=w,edge=ids[edge],noBias=True),
        caption=[title,note])


@register('P.12',48,kind=('Фильтр',0,['По горизонтали 2 × 2','По вертикали 2 × 2','По горизонтали 3 × 2']))
def image_lab(rng,t,e,kind):
    from mlcourse.datasets import xy
    img=xy('digits')[0].values[0].reshape(8,8)
    kernel=np.array(([[-1,1]]*2,[[-1,-1],[1,1]],[[-1,1]]*3)[kind])
    h,w=kernel.shape
    z=correlate2d(img,kernel,mode='valid')
    r,c=np.unravel_index(min(t,z.size-1),z.shape)
    patch=img[r:r+h,c:c+w]
    return scene('От пикселей к карте откликов','Верхняя рамка ограничивает окно на изображении, нижняя показывает один результат. Нумерация с нуля, как в NumPy. При смене фильтра сравните размеры карты.',
        rf'Y_{{{r},{c}}}=\sum_{{u,v}}X_{{{r}+u,{c}+v}}K_{{u,v}}={z[r,c]:g}',
        {'Строк':len(z),'Столбцов':z.shape[1],'Отклик':z[r,c]},
        ['Вход','Вес','Произведение'],zip(patch.ravel(),kernel.ravel(),(patch*kernel).ravel()),
        matrixTitle='Первый объект digits',stepLimit=z.size-1,outputBox=[r,c,1],matrix=img,matrixBox=[r,c,h,w],
        matrices=[['Ядро',kernel],['Отклик',z]],
        caption=['Положение окна',f'Ячейка [{r}, {c}]. Сумма произведений в окне {h} × {w} равна {z[r,c]:g}.'])
