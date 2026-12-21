"""Numerical checkpoints used while reading the course at normal scale."""
import numpy as np
import pytest

from mlcourse.courseware import model, UNITS


def view(key, t=0, **params):
    return model(key).evaluate(dict(t=t, params=params))


@pytest.mark.parametrize('key', UNITS)
def test_all_bar_lengths_are_scalars(key):
    for title, length in view(key).get('bars', []):
        assert np.isscalar(length) and np.isfinite(length), (key, title, length)


@pytest.mark.parametrize('rho', [0, .99, 1])
@pytest.mark.parametrize('lam', [0, .1, 1])
def test_singular_shrinkage_matches_table(rho, lam):
    panel = view('X.19', rho=rho, lam=lam, rank=2)
    for i, row in enumerate(panel['rows']):
        s = row[1]
        keep = int(i < 2 and s > 1e-10)
        value = s*s / (s*s+lam) if s > 1e-10 else 0
        assert row[-2:] == pytest.approx((keep, value), abs=1e-7)
        assert [b[1] for b in panel['bars'][2*i:2*i+2]] == pytest.approx((keep, value), abs=1e-7)


def test_examples_are_counted_only_at_completed_updates():
    for step in (0, 1, 7, 8, 9, 16):
        m = view('03.03', step, mode=1, eta=.17, batch=4, noise=.3)['metrics']
        assert m['Примеров'] == 4*step
        assert m['Полных шагов'] == step//8


def test_two_equal_columns_and_distinct_penalties():
    for t, (u, v, l1, square) in enumerate(view('04.07')['rows']):
        assert u + v == l1 == 2
        assert square == 2 + 2*(u-1)**2
        assert view('04.07', t)['metrics']['L2²'] == square


def test_kmeans_movement_is_simultaneous():
    now, later = view('07.02'), view('07.02', 1)
    data = np.array(now['points'])
    for j, current in enumerate(now['centers']):
        part = data[data[:, 2]==j, :2]
        expected = part.mean(axis=0) if len(part) else current
        np.testing.assert_allclose(now['historyTable']['rows'][j][-2:], expected, atol=1e-7)
        np.testing.assert_allclose(later['centers'][j], expected, atol=1e-7)


def test_pseudo_threshold_before_cap():
    v = view('P.09', 1, thr=.3)
    count = 0
    for _, a, b, delta, answer in v['historyTable']['rows']:
        assert a+b == pytest.approx(1)
        assert abs(b-a) == pytest.approx(delta, abs=1e-7)
        assert answer == ('нет' if delta <= .3 else ('A' if a>b else 'B'))
        count += answer != 'нет'
    assert count == v['metrics']['Кандидатов']


def test_weights_before_and_after_boosting():
    for step in (1, 3, 5):
        v = view('P.10', step)
        target, stump, before, after = np.array(v['rows']).T[[1,4,5,6]]
        mask = target != stump
        assert before[mask].sum() == pytest.approx(v['metrics']['Взвешенная ошибка'], abs=1e-7)
        assert after[mask].sum() == pytest.approx(.5, abs=1e-7)
        assert after.sum() == pytest.approx(1, abs=1e-7)


def test_pruning_does_not_train_other_weights():
    for idx in range(9):
        old = view('11.05', 4, edge=idx)
        new = view('11.05', 5, edge=idx)
        expected = old['network']['weights'].copy()
        expected[idx] = 0
        assert new['network']['weights'] == expected
        assert new['metrics']['L'] - old['metrics']['L'] == pytest.approx(
            old['metrics']['ΔL при удалении'], abs=2e-8)


def test_threshold_and_reset_timing():
    v = view('X.23', 4)
    assert [r[0] for r in v['rows'] if r[4]] == [4,10,16,22,28]
    assert v['rows'][4][2] == pytest.approx(.55*(1+.85**2+.85**4))
    assert v['rows'][4][3:] == [0,1]
    assert not view('X.23', leak=.5)['links']


def test_gaussian_lab_has_a_counterexample():
    scores = [view('P.06', t)['metrics']['P(B|x)'] for t in range(4)]
    np.testing.assert_allclose(scores, 1/(1+np.exp(-np.array([0,1,-.5,.5]))), atol=1e-7)


@pytest.mark.parametrize('a', [1,2,3,4])
def test_minimum_norm_solution(a):
    rows = np.array(view('P.08', total=a)['rows'])
    system = np.array([[1.,1.],[2.,2.]])
    solution = np.linalg.pinv(system) @ np.array([a,2*a])
    np.testing.assert_allclose(rows[:,:2] @ system.T, rows[:,2:4])
    np.testing.assert_allclose(rows[rows[:,4].argmin(),:2], solution)


@pytest.mark.parametrize('y', [0, 1])
def test_lab_gradient_and_numerical_check(y):
    g = np.array([r[-2:] for r in view('P.11', 4, y=y, x2=0)['rows']])
    np.testing.assert_allclose(g[:,0], g[:,1], atol=1e-7)
    assert np.all(g[1::2] == 0)
    assert np.sign(g[0,0]) == 1-2*y


@pytest.mark.parametrize('kind', [0,1,2])
def test_image_indices_and_filters(kind):
    v = view('P.12', 1, kind=kind)
    (_, kernel), (_, outputs) = v['matrices']
    windows = np.lib.stride_tricks.sliding_window_view(v['matrix'], np.shape(kernel))
    np.testing.assert_allclose(outputs, (windows*kernel).sum(axis=(-1,-2)))
    assert v['outputBox'] == [0,1,1]
    if kind == 0:
        assert v['metrics']['Отклик'] == 18
