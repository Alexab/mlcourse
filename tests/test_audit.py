"""Independent identities, counterexamples and dataset invariants for the audit."""
import math
import numpy as np
import pytest
from mlcourse.courseware import model, ROUTES, UNITS
from mlcourse.problems import problem


def view(key, t=0, seed=4, edits=None, **kw):
    m=model(key)
    return m.evaluate({**m.create(kw,seed),'t':t,'edits':edits or {}})


def test_routes_and_defaults():
    for path in ROUTES.values():
        ids=path.split()
        assert len(ids)==len(set(ids)) and set(ids)<=set(UNITS)
    assert view('07.08')['state']['params']['labels']>0
    assert view('08.06')['state']['params']['kind']==1
    assert view('03.03')['state']['params']['mode']==2


def test_voting_conventions_and_gaussian_underflow():
    assert view('02.02',edits={'0':[1.2,0,0]},mode=1)['metrics']['Решение']=='ничья'
    tied={'0':[0,0,0],'1':[0,0,1]}
    assert view('02.02',mode=1,edits=tied)['metrics']['Решение']=='ничья'
    assert view('02.02',mode=1,k=1,edits=tied)['metrics']['Решение']=='A'
    far=view('02.04',kind=4,u=3,v=3,h=.1,edits={str(i):[-3,-3+i/100,i%2] for i in range(18)})
    assert far['metrics']['Решение']=='B'
    assert max(r[-1] for r in far['rows'])==1


def test_sgd_replay_and_normalization():
    eta=.13
    m=view('03.03',7,mode=1,shape=0,eta=eta,batch=7,noise=.8)
    rows=np.array(m['rows'])
    np.testing.assert_allclose(rows[:-1,1:3]-eta*rows[:-1,-2:],rows[1:,1:3],atol=2e-8)
    full=np.array(view('03.03',6,mode=0,eta=eta,shape=0)['rows'])
    clean=np.array(view('03.03',6,mode=1,eta=eta,shape=0,batch=32,noise=0)['rows'])
    np.testing.assert_allclose(full,clean)
    np.testing.assert_allclose(full[:,1],-2*(1-eta)**np.arange(7))


def test_logistic_and_perceptron():
    for y in (0,1):
        for w in (-2,.3,2):
            r=view('X.04',y=y,w1=w)['rows'][0]
            loss=lambda a:math.log1p(math.exp(-(2*y-1)*2*a))
            assert r[6]==pytest.approx((loss(w+1e-5)-loss(w-1e-5))/2e-5,abs=1e-7)
    s=view('03.07',m=-.1)
    assert s['metrics']['Логистическая']<1<s['metrics']['Логистическая']/math.log(2)
    assert s['comparison']['focus']==[-.1,1.1]


@pytest.mark.parametrize('kind',[0,1,2,3])
def test_svm_kernel_reconstruction(kind):
    s=view('04.04',4,kind=kind)
    X=np.array(s['points'])[:,:2]
    dot=X@X.T
    gram=[dot,dot**2,np.exp(-.5*((X[:,None]-X)**2).sum(2)),(.5*dot+1)**3][kind]
    np.testing.assert_allclose(gram,s['matrix'],atol=1e-8)
    assert np.dot(gram[4],np.array(s['rows'])[:,4])+s['metrics']['b']==pytest.approx(s['metrics']['f'],abs=2e-6)


def test_tree_and_validation():
    r=view('X.10',kind=1)['rows'][2]
    entropy=-.2*math.log2(.2)-.8*math.log2(.8)
    assert r[-1]==pytest.approx(1-5/8*entropy)
    assert view('05.08')['metrics']['Тест леса']=='скрыт'
    assert 0<=view('05.08',final=1)['metrics']['Тест леса']<=1


@pytest.mark.parametrize('mode',[0,1,2])
def test_lda_qda_manual_inversion(mode):
    s=view('06.09',29,mode=mode,lam=.05,out=6)
    points=np.array(s['points'])
    expected=[]
    for j in (0,1):
        data=points[points[:,2]==j,:2]
        mu=data.mean(0)
        expected.append((data-mu).T@(data-mu)/len(data))
    if mode==0:expected=[sum(expected)/2]*2
    if mode==2:expected=[c*np.eye(2) for c in expected]
    scores=[]
    for j,c in enumerate(expected):
        c=c+.05*np.eye(2)
        a,b,d=c[0,0],c[0,1],c[1,1]
        x,y=(points[:,:2]-points[points[:,2]==j,:2].mean(0)).T
        det=a*d-b*b
        scores.append(-math.log(det)-(d*x*x-2*b*x*y+a*y*y)/det)
    np.testing.assert_allclose(s['matrix'],expected[1]+.05*np.eye(2),atol=1e-7)
    assert s['metrics']['Обучение']==pytest.approx((np.argmax(scores,axis=0)==points[:,2]).mean())
    assert 0<=s['metrics']['Валидация']<=1
    assert max(abs(points).flat)<=s['heat']['bounds'][1]


@pytest.mark.parametrize('kind',range(5))
def test_dynamic_linkage(kind):
    for t in range(10):
        s=view('X.13',t,kind=kind)
        assert s['labels']==list(range(10))
        matrix=np.array(s['distances']['values'])
        assert matrix.shape==(10-t,10-t)
        np.testing.assert_allclose(matrix,matrix.T)
        if t<9:
            assert matrix[np.triu_indices(10-t,1)].min()==pytest.approx(s['rows'][t][3],abs=2e-7)
        h=s['dendro']['h']
        if h is not None:
            assert [r[3]<h for r in s['rows']]==[i<t for i in range(9)]
        else:
            assert max(r[3] for r in s['rows'][:t])>=min(r[3] for r in s['rows'][t:])


def test_ada_product_and_weights():
    for seed in range(8):
        s=view('08.03',8,seed=seed,noise=1)
        z=1.
        for _,_,error,alpha,normalizer,loss,risk in s['historyTable']['rows']:
            z*=normalizer
            assert z==pytest.approx(loss,abs=1e-7)
            assert risk<=loss+1e-7
            if error>1e-7:
                assert normalizer==pytest.approx(2*math.sqrt(error*(1-error)),abs=2e-6)
        weights=np.exp(-np.array(s['rows'])[:,3])
        np.testing.assert_allclose(weights/weights.sum(),np.array(s['rows'])[:,-1],atol=1e-7)
    for seed in range(120):
        task,answer,*_=problem('08.03',seed,2)
        d=task['variables']['d']
        assert 0<answer/math.sqrt(d)<=1/(1+d)


@pytest.mark.parametrize('p',[.1,.35,.5,.8,.9])
def test_quantile_really_minimizes_pinball(p):
    rows=np.array(view('02.09',mode=2,q=p,h=.85)['rows'])
    for x,_,_,f,*_ in rows:
        local=rows[abs(rows[:,0]-x)<=.85,2]
        loss=lambda v:np.maximum(p*(local-v),(p-1)*(local-v)).sum()
        assert loss(f)==pytest.approx(min(map(loss,local)),abs=2e-7)


def test_pca_and_embedding_objective():
    s=view('X.24',35,rank=1)
    r=np.array(s['historyTable']['rows'])
    np.testing.assert_allclose(((r[:,1:4]-r[:,4:7])**2).mean(1),r[:,7],atol=5e-8)
    assert r[:,7].mean()==pytest.approx(s['metrics']['Ошибка восстановления'])
    for i in (0,4):
        s=view('11.11',i,window=2)
        c=np.array(s['matrix'])
        n=len(c)
        u,v=np.random.default_rng(4).normal(0,.35,(2,n,3))
        freq=c/c.sum(1,keepdims=True)
        for _ in range(i+1):
            a=np.exp(u@v.T)
            est=a/a.sum(1,keepdims=True)
            loss=-(freq*np.log(est)).sum()
            new_u=u+.6*(freq-est)@v
            v=v+.6*(freq-est).T@u
            u=new_u
        assert loss==pytest.approx(s['metrics']['Сумма кросс-энтропий'])
        for j,row in zip(s['rowPoints'],s['rows']):
            assert row[0]==s['labels'][j]


def test_forbidden_merges():
    for t in (0,1,6,12):
        s=view('07.08',t)
        labels=np.array(s['originalLabels'])
        known=np.array(s['emphasis'])>0
        groups=np.array(s['comparison']['assignment'])
        for group in np.unique(groups):
            assert len(set(labels[known&(groups==group)]))<=1
        assert np.array_equal(np.array(s['points'])[known,2],labels[known])
        assert len(set(groups))==(2 if t==12 else 52-4*t)


def test_committee_search():
    for t in (1,2,4,6):
        prev=view('08.06',t-1,kind=2,noise=1)
        s=view('08.06',t,kind=2,noise=1)
        old=np.array(prev['rows'])[:,2]
        new=np.array(s['rows'])[:,2]
        assert set(abs(old-new))=={1}
        assert sum(row[-1] for row in s['rows'])==pytest.approx(1,abs=1e-6)
        assert s['historyTable']['rows'][-1][1]==sum(row[-1]>0 for row in prev['rows'])


def test_xr_and_pruning():
    s=view('07.11',9,subgroup=1)
    x=np.array(s['points'])[:,0]
    p=np.mean(1/(1+np.exp(s['metrics']['Порог']-x[x>=0])))
    assert p==pytest.approx(s['metrics']['Средняя P(B)'])
    for a in (-1.5,.4,2):
        initial=view('11.05',4,w1=a)['metrics']
        removed=view('11.05',4,w1=0)['metrics']
        assert initial['ΔL при удалении']==pytest.approx(removed['L']-initial['L'],abs=2e-8)


def test_python_lessons():
    assert view('00.01',2)['metrics']['Значение']=="'121212'"
    assert view('00.02',start=5,stop=2)['metrics']['Длина среза']==0
    assert view('00.04')['metrics']['Несовпадений']==0
    assert view('00.04',shift=1)['metrics']['Несовпадений']==3
    assert view('00.04',shift=1,order=1)['metrics']['Несовпадений']==2
    assert view('00.03',2)['matrix']==[[-2,-10],[0,0],[2,10]]
    assert view('00.03',axis=1)['metrics']['Число средних']==3



def test_outlier_screen_and_penalties():
    s=view('06.09',out=6,trim=1)
    assert s['metrics']['Исключено']==2 and s['emphasis'][0]==1
    x=np.array(s['points'])[:22,:2]
    np.testing.assert_allclose(s['rows'][0][1:3],x[1:].mean(0),atol=2e-8)
    cmp=view('04.07',mu=1)['comparison']['lines']
    curves=[dict(c['xy']) for c in cmp]
    assert curves[2][1]==2 and curves[2][2]==5
    assert curves[3][2]==pytest.approx(math.log(5))


def test_step_limits():
    for key,kw,n in [('02.02',dict(k=10),3),('05.08',dict(n=1),0),
                      ('11.07',dict(stride=2),8),('06.03',dict(dup=3),3)]:
        s=view(key,100,**kw)
        assert s['state']['t']==s['stepLimit']==n
        assert s==view(key,n,**kw)


@pytest.mark.parametrize('cp,cm',[(1,4),(1,1),(3,1)])
def test_regression_losses_quantile_line(cp,cm):
    s=view('04.09',3,cplus=cp,cminus=cm)
    x,y=np.array(s['points'])[:,:2].T
    slope,shift=s['rows'][2][1:3]
    r=slope*x+shift-y
    q=cm/(cm+cp)
    pin=lambda r:np.where(r>0,cp*r,-cm*r).sum()
    best=pin(r)
    for d in (-.05,.05):
        assert pin(r+d)>=best-1e-9
        assert pin(r+d*x)>=best-1e-9
    assert np.mean(r>-1e-6)>=q-1e-9


def test_six_slide_points_follow_slide_order():
    # Slides 25–27: merge order for single, complete and average linkage.
    expect={0:['{3}{6}','{2}{5}','{3, 6}{2, 5}','{4}{2, 3, 5, 6}','{1}{2, 3, 4, 5, 6}'],
            1:['{3}{6}','{2}{5}','{4}{3, 6}','{1}{2, 5}','{3, 4, 6}{1, 2, 5}'],
            2:['{3}{6}','{2}{5}','{4}{3, 6}','{2, 5}{3, 4, 6}','{1}{2, 3, 4, 5, 6}']}
    for kind,order in expect.items():
        s=view('07.05',5,kind=kind)
        assert [r[1]+r[2] for r in s['rows']]==order
        assert len(s['lines'])==5 and s['metrics']['Кластеров']==1


def test_tsvm_is_not_convex_and_moves_the_boundary():
    s=view('07.10',0,gamma=1)
    q=np.array(s['comparison']['lines'][0]['xy'])[:,1]
    svm=np.array(s['comparison']['lines'][1]['xy'])[:,1]
    local=[i for i in range(1,len(q)-1) if q[i]<q[i-1] and q[i]<q[i+1]]
    assert len(local)>=2
    assert abs(s['metrics']['Лучший угол, °'])<abs(-90+5*int(np.argmin(svm)))
    assert view('07.10',0,gamma=0)['metrics']['Лучший угол, °']==-90+5*int(np.argmin(svm))
