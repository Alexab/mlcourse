"""Regression examples from the lesson-by-lesson instructional review."""
import re
import numpy as np
import pytest
from mlcourse.courseware import UNITS, LEADS, lesson, model


def test_order_and_openings():
    assert set(LEADS)==set(UNITS)
    assert len(set(LEADS.values()))==len(UNITS)
    for k,u in UNITS.items():
        page=lesson(k,0)
        assert page['lead'] and page['engine']
        text=' '.join(page.get(field) or '' for field in ['lead','body','experiment','predict','pitfall'])
        assert not re.search(r'\bопыт\w*',text,re.I)
        if u['route']=='core':
            assert all(d<k and UNITS[d]['route']=='core' for d in u['requires'])
    text=lesson('01.04',0)['body']
    assert text.index('Средняя абсолютная ошибка')<text.index('MAE')<text.index('Возьмём два объекта')
    assert text.index('Средняя квадратичная ошибка')<text.index('MSE')<text.index('Возьмём два объекта')
    for k in ('04.01','04.02'):
        s=model(k).evaluate({})
        assert 'ККТ' not in s['title'] and 'α' not in s['columns']


@pytest.mark.parametrize('key,parameter,lo,hi',[('01.05','M',0,9),('01.07','p',1.05,0)])
def test_slider_playback_restores_both_directions(key,parameter,lo,hi):
    m=model(key)
    state=m.create()
    assert state['params'][parameter]==lo
    for i in range(m.steps+1):
        assert state['t']==i
        assert state==m.restore({'t':i})
        assert m.snapshot(state)==state
        assert m.evaluate(state)['state']==state
        state=m.step(state)
    assert state['params'][parameter]==hi
    prior=m.restore({'params':{parameter:lo},'t':5})
    assert prior['t']==0


def test_overfitting_visible_in_every_default_variant():
    m=model('01.05')
    for seed in [0,1,2,7,23,8842]:
        end=m.evaluate(dict(t=9,seed=seed))
        curve=end['rows']
        assert np.all(np.diff(np.array(curve)[:,1])<=1e-8)
        assert min(curve,key=lambda r:r[2])[0]==5
        assert curve[-1][1]<1e-15
        assert curve[-1][2]>5*curve[4][2]
        assert end['metrics']['Контроль без шума']=='скрыт'
        assert end['comparison']['cursor']==9
        assert max(abs(y) for x,y in end['lines'][0]['xy'])>3
    assert m.evaluate({'params':{'final':1}})['metrics']['Контроль без шума']>0


def test_cost_matrix_and_cursor_always_agree():
    m=model('01.07')
    totals=[]
    for i in range(22):
        s=m.evaluate({'t':i})
        p,tp,fp,fn,tn,cost=s['rows'][s['active']]
        assert s['matrix']==[[tp,fn],[fp,tn]]
        assert p==s['cursor']==s['state']['params']['p']
        assert s['focus']==[p,fp+8*fn]
        assert s['metrics']['Цена']==cost
        totals.append(tp+fp)
        if p==.5:assert (tp,fp,fn,tn)==(3,1,2,6)
    assert totals[0]==0 and totals[1]==1 and totals[-1]==12
    assert min(np.diff(totals))>=0


def test_trajectory_and_fair_computational_budget():
    r=model('03.03').evaluate(dict(t=8,params=dict(mode=0,eta=.22,noise=.3)))
    pts=np.array(r['surface'])
    assert (pts[1:,1]*pts[:-1,1]<0).all()
    assert min(abs(pts[:7,1]))>.3
    np.testing.assert_allclose(pts[:,2],(pts[:,0]**2+8*pts[:,1]**2)/2,atol=2e-7)
    assert (np.diff(pts[:,2])<0).all()
    for seed in (0,1,2,9):
        r=model('03.03').evaluate(dict(t=8,seed=seed,params=dict(mode=1,eta=.17,batch=4,noise=.3)))
        m=r['metrics']
        assert m['Примеров']==32 and m['Полных шагов']==1
        assert m['Q полного метода']==pytest.approx(3.4514)
        assert m['Q']<m['Q полного метода']
        assert r['comparison']['lines'][1]['xy'][-1]==[32,m['Q полного метода']]
    r=model('03.03').evaluate(dict(t=8,params=dict(mode=1,eta=.17,batch=32,noise=0)))
    assert r['metrics']['Q']==r['metrics']['Q полного метода']
    assert model('03.03').evaluate(dict(t=32,params=dict(mode=0,eta=.5,noise=.3)))['stepLimit']<32


def test_inactive_modes_and_real_termination():
    for key,params in [('07.09',dict(thr=1)),('05.07',{})]:
        s=model(key).evaluate(dict(t=9,params=params))
        assert s['stepLimit']==s['state']['t']==0
    assert model('03.09').steps==0
    for mode in (0,1):
        s=model('03.09').evaluate(dict(t=9,params=dict(mode=mode)))
        assert s['state']['t']==0
    assert model('03.10').steps==10 and not model('03.10').controls
    assert model('03.10').evaluate(dict(t=4))!=model('03.10').evaluate(dict(t=0))
    for key in ['01.08','02.06','03.10','07.02','08.03','08.06','03.14','04.09']:
        m=model(key)
        for seed in (0,3,7):
            last=m.evaluate(dict(t=m.steps,seed=seed))
            end=last['state']['t']
            assert end<=m.steps and end>0
            assert last==m.evaluate(dict(t=end,seed=seed))
            assert last!=m.evaluate(dict(t=end-1,seed=seed))


def test_two_views_and_stochastic_budget():
    from mlcourse.experiments.linear2 import line_data
    x,y=line_data()
    r=model('03.01').evaluate(dict(t=40,params=dict(eta=.06)))
    rows=np.array(r['rows'])
    # Each row is one full gradient step of the mean squared residual.
    w,b=rows[0,1:3]
    res=w*x+b-y
    assert rows[0,3:5]==pytest.approx([2*np.mean(res*x),2*np.mean(res)])
    assert (np.diff(rows[:,5])<0).all()
    assert model('03.01').evaluate(dict(t=40,params=dict(eta=.095)))['metrics']['Q']>rows[0,5]
    s=model('03.02').evaluate(dict(t=24,params=dict(batch=1)))
    m=s['metrics']
    assert m['Обработано объектов']==24 and m['Полных шагов']==2
    # With a batch of all objects every SG step is a full step.
    full=model('03.02').evaluate(dict(t=1,params=dict(batch=12,lam=1)))
    w0=np.array([-.5,4.])
    g=np.array([2*np.mean((w0[0]*x+w0[1]-y)*x),2*np.mean(w0[0]*x+w0[1]-y)])
    assert full['rows'][1][5:7]==pytest.approx(list(w0-.03*g))


def test_logistic_on_plane():
    s=model('03.08').evaluate(dict(t=40))
    assert s['metrics']['Доля ошибок']<=.15
    assert s['metrics']['Q']<model('03.08').evaluate(dict(t=0))['metrics']['Q']
    w=[r[3] for r in s['rows']]
    assert w==sorted(w,reverse=True)
