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
    text=lesson('01.03',0)['body']
    assert text.index('Средняя абсолютная ошибка')<text.index('MAE')<text.index('Возьмём два объекта')
    assert text.index('Средняя квадратичная ошибка')<text.index('MSE')<text.index('Возьмём два объекта')
    for k in ('04.01','04.02'):
        s=model(k).evaluate({})
        assert 'ККТ' not in s['title'] and 'α' not in s['columns']


@pytest.mark.parametrize('key,parameter,lo,hi',[('01.04','d',1,12),('01.06','p',1.05,0)])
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
    m=model('01.04')
    for seed in [0,1,2,7,23,8842]:
        end=m.evaluate(dict(t=11,seed=seed))
        curve=end['rows']
        assert np.all(np.diff(np.array(curve)[:,1])<=1e-8)
        assert min(curve,key=lambda r:r[2])[0]==5
        assert curve[-1][1]<1e-15
        assert curve[-1][2]>7*curve[4][2]
        assert end['metrics']['Контроль без шума']=='скрыт'
        assert end['comparison']['cursor']==12
        assert max(abs(y) for x,y in end['lines'][0]['xy'])>3
    assert m.evaluate({'params':{'final':1}})['metrics']['Контроль без шума']>0


def test_cost_matrix_and_cursor_always_agree():
    m=model('01.06')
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
    r=model('03.01').evaluate(dict(t=8))
    pts=np.array(r['surface'])
    assert (pts[1:,1]*pts[:-1,1]<0).all()
    assert min(abs(pts[:7,1]))>.3
    np.testing.assert_allclose(pts[:,2],(pts[:,0]**2+8*pts[:,1]**2)/2,atol=2e-7)
    assert (np.diff(pts[:,2])<0).all()
    for seed in (0,1,2,9):
        r=model('03.02').evaluate(dict(t=8,seed=seed))
        m=r['metrics']
        assert m['Примеров']==32 and m['Полных шагов']==1
        assert m['Q полного метода']==pytest.approx(3.4514)
        assert m['Q']<m['Q полного метода']
        assert r['comparison']['lines'][1]['xy'][-1]==[32,m['Q полного метода']]
    r=model('03.02').evaluate(dict(t=8,params=dict(batch=32,noise=0)))
    assert r['metrics']['Q']==r['metrics']['Q полного метода']
    assert model('03.01').evaluate(dict(t=32,params=dict(eta=.5)))['stepLimit']<32


def test_inactive_modes_and_real_termination():
    for key,params in [('03.09',dict(mode=2)),('03.09',dict(mode=1)),('07.06',dict(thr=1)),('X.09',{})]:
        s=model(key).evaluate(dict(t=9,params=params))
        assert s['stepLimit']==s['state']['t']==0
    for key in ['01.01','02.06','07.02','08.02','08.05','09.06','09.08','X.20']:
        m=model(key)
        for seed in (0,3,7):
            last=m.evaluate(dict(t=m.steps,seed=seed))
            end=last['state']['t']
            assert end<=m.steps and end>0
            assert last==m.evaluate(dict(t=end,seed=seed))
            assert last!=m.evaluate(dict(t=end-1,seed=seed))
