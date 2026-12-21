"""Independent checks for the dev6 learning path and its mathematical examples."""
import math
import numpy as np
import pytest
from mlcourse.courseware import READING, SOURCES, ROUTES, UNITS, lesson, model, code
from mlcourse import problems


def test_reading_order_and_links():
    assert set(READING)==set(UNITS)
    assert sum(u['route']=='core' for u in UNITS.values())==99
    for key,u in UNITS.items():
        page=lesson(key,314)
        r=page['reading']
        assert sum(r['timing'])==u['minutes'] and len(r['timing'])==4
        assert SOURCES['teaching_'+r['ref']]['url'].startswith('https://')
        assert len(page['recap'])==len(u['requires'])
        assert [x['content'] for x in page['blocks'] if x['kind']=='figure']==r.get('figures',[])
        assert page['blocks'][-1]['kind']=='summary' and r['result'] and 'example' not in r
        assert bool(r.get('guide'))==u.get('interactive',True)
        assert any(b['kind']=='model' for b in page['blocks'])==u.get('interactive',True)
        if u['route']=='core':
            assert len(page['tasks'])==3 and page['example']['code']
            assert r['practice'] and r['practice']!=u['title']
        if u['route']!='lab':
            assert '### ' in page['body'] and page['details']
            assert r['answer'].strip() and r['answer']!=page['predict']
    for route in ROUTES.values():
        seen=set()
        for k in route.split():
            page=lesson(k,42)
            assert all(d in seen or any(p['id']==d and p['body'] for p in page['recap']) for d in page['requires'])
            seen.add(k)


@pytest.mark.parametrize('k',[k for k,u in UNITS.items() if u['route']!='lab'])
def test_reader_code(k,monkeypatch,tmp_path,capsys):
    monkeypatch.chdir(tmp_path)
    source=code(k,77)
    assert 'mlcourse.experiments' not in source
    if k in problems.CODE:
        source=lesson(k,77)['example']['code']
    exec(compile(source,k,'exec'),{'__name__':'__main__'})
    assert capsys.readouterr().out.strip(),k


@pytest.mark.parametrize('i,n',list(enumerate([2,3,4,6,12])))
def test_folds(i,n):
    x=np.linspace(-1,1,12)
    y=x**2+.12*np.random.default_rng(6).standard_normal(12)
    residuals=[]
    m=model('01.06')
    for t in range(n):
        result=m.evaluate({'t':t,'params':{'blocks':i}})
        test=np.arange(12)//(12//n)==t
        assert [s=='Проверка' for s in result['ribbon']]==test.tolist()
        assert result['state']['params']['degree']==3
        assert result['ribbonSteps']==(np.arange(12)//(12//n)).tolist()
        assert len(result['links'])==sum(test)
        assert len(result['lines'])==t+1 and all(line['faint'] for line in result['lines'][:-1])
        mat=np.vander(x,4)
        w=np.linalg.lstsq(mat[~test],y[~test],rcond=None)[0]
        residuals.extend((mat[test]@w-y[test])**2)
        assert result['metrics']['Средняя MSE']==pytest.approx(np.mean(residuals),abs=5e-9)  # API rounds to 8 decimals
    assert len(residuals)==12


def test_prior_entropy_covariance():
    for kind in (0,1):
        for obs in (-2.5,0,.25,2):
            for scale in (.2,1,3):
                w=np.linspace(-4,4,80001)
                loss=(w-obs)**2/2+(np.abs(w)/scale if kind else w**2/(2*scale**2))
                m=model('03.12').evaluate({'params':dict(obs=obs,scale=scale,kind=kind)})
                assert m['metrics']['Минимум по w']==pytest.approx(w[np.argmin(loss)],abs=.00006)
    for count in range(5):
        a=model('05.03').evaluate({'t':count})
        p=count/4
        gain=sum(x*math.log2(x/.5) for x in (p,1-p) if x)
        assert a['metrics']['Выигрыш']==pytest.approx(gain)
        assert a['ribbon'][:4].count('B')==count
    for rho in (-1,0,.75,1):
        for t in (0,5,19):
            a=model('06.06').evaluate({'t':t,'params':dict(rho=rho)})
            cov=np.cov(np.asarray(a['points'])[:,:2].T,bias=True)
            np.testing.assert_allclose(a['matrix'],cov,atol=1e-8)


def test_sampling_and_empty_file():
    for n in (1,3,8):
        a=model('11.11').evaluate({'t':1,'params':dict(part=1,neg=n)})
        np.testing.assert_allclose(a['rows'][1][1:3],[.15,-.15])
        assert a['metrics']['Потеря']==pytest.approx((1+n)*math.log1p(math.exp(-.15)))
    assert model('P.01').evaluate({'t':3})['metrics']['Строк']==8
    assert model('P.01').evaluate({'t':3,'params':{'kind':2}})['metrics']['Минимум']=='—'


def test_forward_before_gradients():
    for x1 in range(2):
        for x2 in range(2):
            state={'t':1,'params':dict(x1=x1,x2=x2)}
            z1=.8*x1-.4*x2+.1
            z2=-.6*x1+x2-.2
            s=.7/(1+math.exp(-z1))-.5/(1+math.exp(-z2))+.15
            a=model('11.03').evaluate(state)
            assert a['metrics']['p']==pytest.approx(1/(1+math.exp(-s)))


def test_width_and_depth():
    run=lambda **p:model('11.02').evaluate({'t':6,'params':p})['metrics']
    assert run(kind=0,width=2,depth=1)['Параметров']==9
    assert run(kind=0,width=8,depth=2)['Параметров']==105
    # Two hidden units cannot enclose the inner ring, three can (slide 6).
    assert run(kind=0,width=2,depth=1)['Ошибка на обучении']>.1
    assert run(kind=0,width=3,depth=1)['Ошибка на обучении']<.05
    assert run(kind=2,width=8,depth=2)['Ошибка на контроле']<run(kind=2,width=8,depth=1)['Ошибка на контроле']


def test_dropout_curve_cache_is_current():
    from mlcourse.experiments import neural2
    saved=np.array(neural2._dropout_curve())
    np.testing.assert_allclose(saved,neural2.compute_dropout_curve(),atol=1e-6)
    assert saved[:,0][-1]>saved[:,0][0]


def test_intro_boundaries_and_errors():
    from mlcourse.datasets import cardio

    data=cardio()
    m=model('01.01')
    # Recompute using Python integers, including points exactly on the line.
    def count(dataset,predict):
        X,y=dataset
        return sum(bool(predict(int(x),int(z)))!=(int(label)==1) for (x,z),label in zip(X,y))
    def angle(p,h):return lambda x,z:x>p and z<h
    def line(k,c):return lambda x,z:5*(z-c)<k*(x-80)/2

    assert min((count(data[0],angle(p,h)),p,h)
               for p in range(60,121) for h in range(100,171))==(12,82,149)
    assert min((count(data[0],line(k,c)),k,c)
               for k in range(1,21) for c in range(100,171))==(8,12,129)
    for t,predict in enumerate([angle(95,120),angle(82,149),line(12,129)]):
        for sample,(X,y) in enumerate(data):
            frame=m.evaluate({'t':t,'params':{'sample':sample}})
            assert frame['activeRow']==t and len(frame['rows'])==t+1
            assert len(frame['points'])==len(X)
            assert frame['rows'][t][2+2*sample]==pytest.approx(count(data[sample],predict)/len(X))
            left,right,low,high=frame['bounds']
            assert all(left<x<right and low<z<high for x,z in X)
            if t==2:
                for x,z in frame['lines'][0]['xy']:
                    assert z==pytest.approx(129+1.2*(x-80))
            else:
                assert len({l['color'] for l in frame['lines']})==2
        assert count(data[1],predict)==[154,67,42][t]
    alt=m.evaluate({'t':2,'params':{'a':120,'b':100}})
    assert alt['rows'][0]!=frame['rows'][0] and alt['rows'][1:]==frame['rows'][1:]
