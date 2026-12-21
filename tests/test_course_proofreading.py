"""Independent numerical checks of examples, generated tasks and plotted decisions."""
from pathlib import Path

import numpy as np
import pytest

from mlcourse import courseware, problems


def panel(key, t=0, **params):
    model = courseware.model(key)
    state = model.create(seed=42)
    state['t'] = t
    state['params'].update(params)
    return model.evaluate(state)


def test_validation_example_is_reproducible():
    rows = panel('01.05')['rows']
    assert [rows[i][2] for i in (1, 3, 5, 9)] == pytest.approx(
        [.33166372, .12235104, .12007758, .84928193])
    assert min(rows, key=lambda row: row[2])[0] == 5


@pytest.mark.parametrize('data', [0, 1])
def test_each_metric_boundary_uses_its_own_rule(data):
    for step in range(5):
        view = panel('02.10', step, data=data)
        heat = view['heat']
        actual = np.asarray(heat['z'])
        x0, x1, y0, y1 = heat['bounds']
        x, y = np.meshgrid(np.linspace(x0, x1, actual.shape[1]),
                           np.linspace(y0, y1, actual.shape[0]))
        pts = np.asarray(view['points'])
        distance = np.hypot(x.ravel()[:, None] - pts[:, 0], y.ravel()[:, None] - pts[:, 1])
        arg = str(view['rows'][step][1]).split()[-1]
        if step < 3:
            k = int(arg)
            ids = np.argsort(distance, kind='stable')[:, :k]
            weights = .6 ** np.arange(k) if step == 2 else np.ones(k)
            b = (pts[ids, 2] * weights).sum(axis=1)
            a = weights.sum() - b
        else:
            width = float(arg) if step == 3 else np.sort(distance)[:, 3:4]
            votes = np.maximum(1 - (distance / width) ** 2, 0) ** 2
            a, b = [votes[:, pts[:, 2] == label].sum(axis=1) for label in (0, 1)]
        expected = np.where(np.isclose(a, b, atol=0, rtol=1e-9), -1, (b > a).astype(int))
        np.testing.assert_array_equal(actual.ravel(), expected)


def test_nondifferentiable_margin_losses():
    rows = panel('03.06', 2, m=0)['rows']
    assert rows[0][2] == rows[2][2] == 'нет'
    assert rows[1][2] == -1
    assert panel('03.06', 1, m=1)['metrics']['Производная'] == 'нет'
    assert panel('03.06', 2, m=-.5)['metrics']['Производная'] == -1


@pytest.mark.parametrize('example', [False, True])
def test_generated_input_invariants(example):
    for stage in range(3):
        for seed in range(100):
            def values(key):
                return problems._context(key, seed, stage, example=example)[0]['v']

            v = values('03.14')
            assert 1 / (1 + np.exp(-v['z'])) == pytest.approx(v['p'], abs=2e-7)
            v = values('07.13')
            assert 0 <= v['b'] <= v['a'] <= v['n'] // 2
            v = values('08.04')
            assert v['b'] > 0 and abs(v['c']) <= v['b']


def test_gaussian_votes_and_leave_one_out_curve():
    view = panel('06.05', window=1, k=8)
    pts = np.asarray(view['points'])
    d = np.linalg.norm(pts[:, None, :2] - pts[None, :, :2], axis=-1)
    np.fill_diagonal(d, np.inf)
    labels = pts[:, 2]

    def error(width):
        # Log-domain class sums avoid losing very small nonzero votes.
        log_weight = -.5 * (d / width) ** 2
        a, b = [np.logaddexp.reduce(log_weight[:, labels == y], axis=1) for y in (0, 1)]
        return np.mean((b > a) != labels)

    assert min(view['rows'], key=lambda row: row[1]) == pytest.approx([.811, 7/82])
    assert panel('06.05', window=1, k=3)['metrics']['LOO'] == pytest.approx(6/82)
    expected = error(np.sort(d)[:, 8:9])
    assert expected == pytest.approx(8/82)
    assert view['metrics']['LOO'] == pytest.approx(expected)
    assert view['metrics']['Без голосов (LOO)'] == 0
    for h, fixed in view['rows']:
        assert fixed == pytest.approx(error(h))
    assert panel('06.05', 8, window=1, k=8)['metrics']['LOO'] == view['metrics']['LOO']


@pytest.mark.parametrize('step', [0, 5, 9, 10])
def test_pca_table_matches_reconstruction(step):
    view = panel('07.12', step)
    m = view['metrics']['m']
    assert len(view['rows']) == 64
    assert view['rows'][view['activeRow']][0] == m
    residual = sum(row[1] for row in view['rows'][m:])
    assert view['metrics']['Ошибка восстановления'] == pytest.approx(residual, abs=1e-6)


def test_sigmoid_bounds_error_but_bell_does_not():
    rows = panel('08.02', noise=-2)['rows']
    assert rows[3][1] == pytest.approx(np.exp(-.25))
    assert rows[3][-1] == 'нет'
    assert rows[4][1] == pytest.approx(2 / (1 + np.exp(-2)))
    assert rows[4][-1] == 'да'


def test_recurrent_jacobian_order_against_central_differences():
    # A symmetric W or a single time step would mask the transpose error.
    chapter = (Path(courseware.ROOT) / '11.md').read_text(encoding='utf-8')
    assert r"J_i=\frac{\partial h_i}{\partial h_{i-1}}=\mathrm{diag}(\sigma_h'(z_i))W" in chapter
    assert 'u_3=d_3+J_3d_2+J_3J_2d_1' in chapter
    w = np.array([[.2, -.8], [.5, .4]])
    delta = np.array([[0., 1.], [0., 0.]])
    inputs = [.4, -.7], [.8, .2], [-.1, .6]

    def forward(weights):
        h = np.array([-.3, .7])
        jac, local = [], []
        for x in inputs:
            previous = h
            h = np.tanh(weights @ previous + x)
            slopes = np.diag(1 - h*h)
            jac.append(slopes @ weights)
            local.append(slopes @ delta @ previous)
        derivative = local[2] + jac[2] @ local[1] + jac[2] @ jac[1] @ local[0]
        return h, derivative

    eps = 1e-6
    numerical = (forward(w + eps*delta)[0] - forward(w - eps*delta)[0]) / (2*eps)
    np.testing.assert_allclose(forward(w)[1], numerical, atol=1e-9)


def test_lab_guides_use_the_displayed_samples():
    rbf = panel('P.04', 2)
    assert rbf['metrics']['γ'] == pytest.approx(.1)
    assert rbf['metrics']['Опорных'] < panel('P.04')['metrics']['Опорных']
    cut, left_b, left_n, right_b, right_n, _, gain = panel('P.05', 2)['rows'][2]
    assert [cut, left_b, left_n, right_b, right_n] == [3.5, 2, 3, 7, 17]

    def gini(q):
        return 2*q*(1-q)

    assert gain / 2 == pytest.approx(gini(9/20) - 3/20*gini(2/3) - 17/20*gini(7/17))
    assert panel('P.12', 1)['metrics']['Отклик'] == 18
