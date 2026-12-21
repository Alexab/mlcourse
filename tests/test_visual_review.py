"""Independent checks for material added during the review of the rendered slides."""
from math import comb, sqrt

import numpy as np
import pytest

from mlcourse.courseware import DETAILS, SLIDE_INDEX, UNITS, lesson, model
from tools.visual_review import verify


def run(key, step=0, seed=4, **config):
    m = model(key)
    return m.evaluate({**m.create(config, seed), 't':step})


def test_ledger():
    assert verify() == dict(slides=706, visible=458, hidden=248, topic=639,
                            context=67, **{'cross-reference':40})
    from mlcourse.courseware import SLIDE_ACTIONS
    assert {s for s,(k,_,_,owner) in SLIDE_INDEX.items() if k not in ('-',owner)} <= SLIDE_ACTIONS.keys()
    assert len(SLIDE_INDEX) == 706
    assert SLIDE_INDEX['07/24'][:3] == ('07.05', 'Центры и Уорд', True)
    assert SLIDE_INDEX['05/60'][0] == 'X.08'
    assert not SLIDE_INDEX['05/51'][2]
    assert SLIDE_INDEX['09/54'][0] == '04.08'


def test_supplements():
    assert set(DETAILS) == {k for k,u in UNITS.items() if u['route'] != 'lab'}
    titles = set()
    for k, entries in DETAILS.items():
        assert entries == lesson(k, 1)['details'] and entries
        for d in entries:
            assert set(d) == {'title', 'body', 'question', 'answer'}
            assert d['title'] not in titles
            titles.add(d['title'])
            for item in d.values():
                assert item.strip()
                for line in item.splitlines():
                    assert line.count('$') % 2 == 0, (k,line)
                    if line.startswith('$$'):
                        assert line.endswith('$$') and line.count('$') == 4, k
    assert len(titles) == 130


@pytest.mark.parametrize('k', ['00.01','00.02','00.03','00.04'])
def test_supplemental_python(k, capsys):
    code = '\n'.join(row[2:] for row in DETAILS[k][0]['body'].splitlines() if row.startswith('@@'))
    exec(compile(code, f'lesson {k}', 'exec'), {})
    assert capsys.readouterr().out.strip()


def test_exact_table_is_one_term_of_fisher_tail():
    result = run('05.01', kind=1)
    labels = [int(p[2]) for p in result['points']]
    P, N = labels.count(1), labels.count(0)
    strict = False
    for _,p,n,_,_,_,tail,mass,margin in result['rows']:
        probabilities = [comb(P,j)*comb(N,p+n-j)/comb(P+N,p+n)
                         for j in range(p,min(P,p+n)+1)]
        assert tail == pytest.approx(sum(probabilities), abs=1e-8)
        assert mass == pytest.approx(probabilities[0], abs=1e-8)
        assert margin == pytest.approx(sqrt(p)-sqrt(n), abs=1e-8)
        strict |= tail > mass
    assert strict


@pytest.mark.parametrize('kind,gain', [(0,1.),(1,1.)])
def test_second_level_xor(kind,gain):
    data = run('X.10', xor=1, kind=kind)['historyTable']
    for threshold, *counts, first, second, total in data['rows']:
        assert first == 0
        if threshold < 3:
            assert counts == [1,1,1,1]
            assert second == total == gain
        else:
            assert second == total == 0


def test_two_routes_and_fitted_surrogate():
    records = run('X.08', mode=2, miss=.45)['rows']
    known = [(x,z) for x,z,missing,*_ in records if not missing]
    share = sum(x>0 for x,_ in known)/len(known)
    assert 0 < share < 1 and len(known) < len(records)
    for x,z,missing,q,p,answer in records:
        assert q == pytest.approx(share if missing else float(x>0))
        assert p == pytest.approx(.1+.7*q, abs=1e-8)
        assert answer == ('B' if p>.5 else 'A')
    ordered = sorted(known, key=lambda pair:pair[1])
    target = np.array([x>0 for x,_ in ordered])
    # Enumerate hard cuts including both constant predictions.
    candidates = []
    for split in range(len(ordered)+1):
        for rev in (False,True):
            pred = (np.arange(len(ordered))>=split)^rev
            candidates.append((np.count_nonzero(pred!=target),split,rev))
    _,i,rev = min(candidates)
    z = [v for _,v in ordered]
    cut = (z[i]+z[i-1])/2 if 0<i<len(z) else z[-1] if i else np.nextafter(z[0],-np.inf)
    for x,v,missing,q,p,answer in run('X.08', mode=1, miss=.45)['rows']:
        assert q == int(((v>cut)^rev) if missing else x>0)


def test_weights_loo_timing_and_diagonal():
    first = np.array(run('02.09',mode=4,out=6)['rows'])
    clean = np.array(run('02.09',mode=4,out=0)['rows'])
    second = np.array(run('02.09',step=1,mode=4,out=6)['rows'])
    assert first[24,3] == clean[24,3] and first[24,2] > clean[24,2]
    np.testing.assert_array_equal(first[:,5], 1)
    np.testing.assert_array_equal(first[:,6], second[:,5])
    assert second[24,5] == 0
    x,y = first[:,:2].T
    for i,xi in enumerate(x):
        keep = np.arange(len(y)) != i
        weights = np.maximum(0, 1-(np.abs(x[keep]-xi)/.85)**3)**3
        assert first[i,3] == pytest.approx(np.average(y[keep],weights=weights),abs=1e-7)
    residual = np.abs(y-first[:,3])
    expected = np.maximum(0, 1-(residual/(6*np.median(residual)))**2)**2
    np.testing.assert_allclose(first[:,6],expected,atol=2e-7)
    assert all(row[5] == 1 for row in run('02.09',mode=0,out=6)['rows'])


def test_narrow_window_no_support():
    for step in (0,1,4,8):
        result = run('02.09', step=step, mode=4, h=.2, out=6)
        assert result['metrics']['Без соседей в LOO'] == sum(r[3] is None for r in result['rows'])
        assert result['metrics']['Нет прогноза'] == sum(r[2] is None for r in result['rows'])
        for row in result['rows']:
            assert 0 <= row[5] <= 1 and 0 <= row[6] <= 1
            if row[3] is None:
                assert row[4] is None and row[5] == row[6]
