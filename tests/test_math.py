import json
import hashlib
import gzip

import numpy as np
import pytest

from mlcourse.datasets import DATA, xy
from mlcourse.experiments import load
from mlcourse.experiments.neural import backward

MODELS=load()


@pytest.mark.parametrize('key',list(MODELS))
def test_experiment(key):
    m=MODELS[key]
    start=m.create()
    initial=m.evaluate(start)
    assert m.evaluate(m.restore(start))==initial
    assert start['t']==0
    for end in (False,True):
        config={k: (len(spec[2])-1 if len(spec)==3 else spec[3]) if end else
                (0 if len(spec)==3 else spec[2]) for k,spec in m.controls.items()}
        state=m.create(config,11)
        state['t']=m.steps
        view=m.evaluate(state)
        assert view['title'] and view['metrics']
        assert all(len(row)==len(view['columns']) for row in view['rows'])
        json.dumps(view,allow_nan=False)


def test_course_data():
    for path,attr in json.loads((DATA/'manifest.json').read_text()).items():
        assert hashlib.sha256(gzip.decompress((DATA/path).read_bytes())).hexdigest()==attr['sha256_csv']
    for name,n,d in [('ai4i',10000,6),('robot2',5456,2),('meter',180,43),('iot',1000,5),('power',9568,4)]:
        assert xy(name)[0].shape==(n,d)
    assert xy('ai4i')[1].sum()==339


def run(key,t=0,**params):
    return MODELS[key].evaluate({'params':params,'t':t})


def test_metrics():
    stats=run('01.07',source=1)['metrics']
    assert stats['Precision'] is None and stats['Recall']==0
    assert stats['Accuracy']==.9661


def test_neighbors():
    assert run('02.02')['metrics']['Решение']=='B'
    assert run('02.02',mode=1)['metrics']['Решение']=='ничья'
    assert run('02.02',mode=2)['metrics']['Решение']=='A'
    assert abs(run('02.02',mode=2)['metrics']['Перевес A']-.04)<1e-12
    assert run('02.04',h=.1,u=3,v=3)['metrics']['Решение']=='пустое окно'
    assert run('02.03',k=1,mode=2)['metrics']['Ошибка']==0


def test_logistic():
    s=run('X.04',1)
    np.testing.assert_allclose(s['rows'][1][1:6],[.35378828,.07310586,-.07310586,-.56136485,1.01271431],atol=1e-7)


def test_svm():
    for c in [.1,1,5]:
        rows=np.array(run('04.03',C=c,outlier=-2)['rows'])
        assert np.all(rows[:,4]>=0) and np.all(rows[:,4]<=c+1e-8)
        assert abs(rows[:,5:7]).max()<1e-5
        assert set(rows[:,7])=={-1,1}
        assert abs(rows[:,4]@rows[:,7])<1e-6
    assert run('04.04')['metrics']['Макс. |K−ΦΦᵀ|']<1e-8


def test_tree():
    rows=run('X.10')['rows']
    assert rows[2][-1]==pytest.approx(.6)
    assert rows[3][-1]==pytest.approx(.25)
    s=run('05.06',12)['metrics']
    assert s['Порог']==s['Лучший порог (энтропия)']==s['Лучший порог (Джини)']==13.5


def test_clusters():
    assert max(np.diff(np.array(run('07.02',12)['rows'])[:,1]))<1e-6
    assert run('X.13',9)['metrics']['Высота']>0
    assert run('07.09',8,thr=1)['metrics']['Меченых']==6
    assert min(np.diff(np.array(run('X.14',10)['rows'])[:,-1]))>=-1e-6


def test_boost():
    assert sum(r[-1] for r in run('08.03',3)['rows'])==pytest.approx(1,abs=1e-6)
    assert run('08.05',4)['metrics']['Потеря']<run('08.05')['metrics']['Потеря']


def test_bp():
    rng=np.random.default_rng(42)
    for _ in range(10):
        w=rng.normal(size=9); x=np.r_[rng.normal(size=2),1]
        grad=backward(w,x,1)[-1]
        eps=1e-5
        num=[(backward(w+h,x,1)[0]-backward(w-h,x,1)[0])/(2*eps) for h in np.eye(9)*eps]
        np.testing.assert_allclose(grad,num,atol=1e-8)
    assert run('11.01',cross=-2)['metrics']['Ошибок']==0
    assert run('11.07',stride=2)['metrics']['Ширина']==3

def test_sign_and_direction():
    for t in range(6):
        result=run('01.04',t)
        x,y,p,_,_=result['rows'][t]
        assert result['metrics']['Остаток']==pytest.approx(y-p,abs=1e-7)
    a,b=run('03.03',1,mode=0,eta=.2)['rows'][:2]
    np.testing.assert_allclose(b[1:3],np.array(a[1:3])-.2*np.array(a[3:5]))
    s=run('X.04',1,w1=0,w2=0,y=1,eta=.2)
    np.testing.assert_allclose(s['rows'][1][1:5],[.2,-.1,.1,.6])


def test_local_regression():
    for kernel in range(5):
        view=run('02.07',4,kind=kernel,h=1.5)
        x,y,w,raw,c=np.asarray(view['rows']).T
        assert np.dot(w,y)/w.sum()==pytest.approx(view['metrics']['Надарая — Ватсон'],abs=1e-6)
        assert c.sum()==pytest.approx(view['metrics']['Надарая — Ватсон'],abs=1e-6)
    assert run('02.06',1)['metrics']['Эталонов']>=2


def test_posterior():
    z=run('06.01',8,prior=.1,cost=9)
    assert z['metrics']['P(B|x)']==pytest.approx(.1,abs=1e-6)
    assert z['metrics']['Порог']==.1
    assert run('06.03',1,obs=1,dup=1,alpha=0)['metrics']['Итог P(B)']==1
    assert run('06.04',kind=4)['metrics']['Площадь на экране']==pytest.approx(1,abs=.01)
    assert run('06.09',rho=1,lam=0)['metrics']['Минимальное λᵢ']<=1e-7
    assert run('06.09',rho=1,lam=.2)['metrics']['Минимальное λᵢ']>=.199


def test_density_and_linkage():
    for eps in [.1,.6,1.3]:
        s=run('07.04',eps=eps,m=5)
        assert s['metrics']['Ядер']==sum(r[1]>=5 for r in s['rows'])
        assert s['metrics']['Шум']==sum(r[-1]==-1 for r in s['rows'])
    z=run('X.13',9,kind=0)
    d=np.array(z['matrix'])
    assert z['rows'][0][3]==pytest.approx(np.min(d[np.triu_indices(10,k=1)]))
    assert np.min(np.diff(np.array(z['rows'])[:,3]))>=0


def test_projection_and_memory():
    assert run('03.13',view=1,rho=1)['rows'][-1][1]<1e-6
    assert run('X.24',rank=3)['metrics']['Ошибка восстановления']<1e-20
    for stride in [1,2]:
        for i in [0,4,8]:
            s=run('11.07',i,stride=stride)
            assert sum(r[0]*r[1] for r in s['rows'])==pytest.approx(s['metrics']['Ответ'])
    for f in [.2,.7,.95]:
        z=run('11.10',7,mode=1,f=f,w=0)['rows']
        assert z[7][2]==pytest.approx(z[0][2]*f**7,abs=1e-7)
