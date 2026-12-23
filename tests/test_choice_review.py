"""Reviewed cases are indexed within a lesson, never by shuffled position."""

import json
from pathlib import Path

import pytest

from mlcourse import choices


def read(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_text("utf8"))


ANSWERS = read("choice_answers")
REASONS = read("choice_reasoning")


def test_choices_covered():
    assert set(ANSWERS) == set(REASONS) == set(choices.BANK)


def review(key):
    for seed in (0, 47, 59):
        items = choices.public(key, seed)
        assert len(items) == len(ANSWERS[key]) == len(REASONS[key])
        for i, (q, answer, case) in enumerate(zip(items, ANSWERS[key], REASONS[key])):
            options = q["options"]
            assert len(case) > 12 and options.count(answer) == 1, (key, i, case)
            assert len(set(options)) == len(options)
            for pos, text in enumerate(options):
                flags, reasons = choices.check(key, seed, {str(i): pos})
                assert flags[i] == (text == answer), (key, i, text, case)
                assert reasons[i].strip() and reasons[i] == next(
                    why for t, _, why in choices.BANK[key][i][1] if t == text
                )


@pytest.mark.parametrize("key", ANSWERS)
def test_reviewed_choices(key):
    review(key)


def test_agreeing_wrong_key_cannot_pass(monkeypatch):
    key = "03.05"
    (q, options), *rest = choices.BANK[key]
    wrong = [(text, i == 1, why) for i, (text, _, why) in enumerate(options)]
    monkeypatch.setitem(choices.BANK, key, [(q, wrong), *rest])
    assert all(choices.check(key, 0, choices.correct(key, 0))[0])
    with pytest.raises(AssertionError, match=key):
        review(key)


def test_ridge_and_forecast_use_distinct_starts():
    from mlcourse.courseware import model
    from mlcourse.forecast import pair

    m = model("03.11")
    state = m.create()
    assert state["params"]["alpha"] == 0
    assert m.evaluate(state)["metrics"]["Ненулевых"] == 5
    forecast = pair("03.11")
    assert [s["state"]["params"]["alpha"] for s in forecast.values()] == [0.5, 0]
    assert forecast["before"]["metrics"]["Ненулевых"] < forecast["after"]["metrics"]["Ненулевых"] == 5
