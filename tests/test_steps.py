"""Every visible step player must change something on screen."""
import json
import warnings

import pytest

from mlcourse.courseware import UNITS, model
from tools.content_lint import questioning


def _modes(m):
    menus = [k for k, spec in m.controls.items() if len(spec) == 3]
    if not menus:
        return [None]
    key = menus[0]
    return [(key, i) for i in range(len(m.controls[key][2]))]


def _visible(scene):
    return json.dumps({k: v for k, v in scene.items() if k != 'state'}, sort_keys=True, default=str)


@pytest.mark.parametrize('key', [k for k in UNITS if model(k).steps])
def test_steps_change_scene(key):
    m = model(key)
    for mode in _modes(m):
        base = m.create()
        if mode:
            base['params'][mode[0]] = mode[1]
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            first = m.evaluate(m.apply(base, {'t': 0}))
            assert not questioning(first["title"]), (key, first["title"])
            limit = first.get('stepLimit', m.steps)
            if limit == 0:
                continue
            t = min(limit, max(1, limit // 2))
            state = m.apply(base, {'t': t})
            sweep = first.get('sweepValues')
            if sweep:  # The page moves the swept control together with the step.
                state['params'][sweep['key']] = sweep['values'][t]
            middle = m.evaluate(state)
        assert _visible(first) != _visible(middle), f'{key} {mode}: шаги ничего не меняют'
