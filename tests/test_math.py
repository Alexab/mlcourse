import json
import hashlib
import gzip

import numpy as np
import pytest

from mllab.datasets import DATA, xy
from mllab.experiments import load
from mllab.experiments.neural import backward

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
    stats=run('01.05',source=1)['metrics']
    assert stats['Precision'] is None and stats['Recall']==0
    assert stats['Accuracy']==.9661


def test_neighbors():
    assert run('02.02')['metrics']['Решение']=='B'
    assert run('02.02',mode=1)['metrics']['Решение']=='A'
    assert run('02.02',mode=1,u=1)['metrics']['Перевес A']==1
    assert run('02.04',h=.1,u=3,v=3)['metrics']['Решение']=='пустое окно'
    assert run('02.03',k=1,mode=2)['metrics']['Ошибка']==0


def test_logistic():
    s=run('03.05',1)
    np.testing.assert_allclose(s['rows'][1][1:6],[.35378828,.07310586,-.07310586,-.56136485,1.01271431],atol=1e-7)


def test_svm():
    for c in [.1,1,5]:
        rows=np.array(run('04.03',C=c,outlier=-2)['rows'])
        assert np.all(rows[:,4]>=0) and np.all(rows[:,4]<=c+1e-8)
        assert abs(rows[:,5:]).max()<1e-5
    assert run('04.04')['metrics']['Макс. |K−ΦΦᵀ|']<1e-8


def test_tree():
    rows=run('05.04')['rows']
    assert rows[2][-1]==.3
    assert rows[3][-1]==.125


def test_clusters():
    assert max(np.diff(np.array(run('07.02',12)['rows'])[:,1]))<1e-6
    assert run('07.04',9)['metrics']['Высота']>0
    assert run('07.06',8,thr=1)['metrics']['Меченых']==6
    assert min(np.diff(np.array(run('X.14',10)['rows'])[:,-1]))>=-1e-6


def test_boost():
    assert sum(r[-1] for r in run('08.02',3)['rows'])==pytest.approx(1,abs=1e-6)
    assert run('08.03',4)['metrics']['Потеря']<run('08.03')['metrics']['Потеря']


def test_bp():
    rng=np.random.default_rng(42)
    for _ in range(10):
        w=rng.normal(size=9); x=np.r_[rng.normal(size=2),1]
        grad=backward(w,x,1)[-1]
        eps=1e-5
        num=[(backward(w+h,x,1)[0]-backward(w-h,x,1)[0])/(2*eps) for h in np.eye(9)*eps]
        np.testing.assert_allclose(grad,num,atol=1e-8)
    assert run('11.01',cross=-2)['metrics']['Ошибок']==0
    assert run('11.05',stride=2)['metrics']['Ширина']==3
