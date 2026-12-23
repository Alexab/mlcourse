import pytest
import json
from mlcourse import labs, lab_reports, problems
from mlcourse.courseware import code
from tools.lab_examples import valid_summary


@pytest.mark.parametrize("unit,bad", [
    ("P.01", {"mean": 5}), ("P.02", {"k": 121}), ("P.03", {"c2": .2}),
    ("P.04", {"fit": -1}), ("P.05", {"nodes2": 4}), ("P.06", {"changed": 43}),
    ("P.07", {"sil2": 1.1}), ("P.08", {"r2_2": 1.01}), ("P.09", {"accepted3": 3}),
    ("P.10", {"mass": .52}), ("P.11", {"xor": "0 1 1"}), ("P.12", {"height": 8})
])
def test_fields(unit, bad):
    assert set(labs.LABS) == set(lab_reports.SCHEMAS)
    form = valid_summary(unit)
    assert lab_reports.validate(unit, form) == form
    field = next(x for x in lab_reports.SCHEMAS[unit]["fields"] if x["kind"] != "text" and not x["optional"])
    for change in (bad, {"_version": 999}, *({field["key"]: x} for x in ("", "NaN", "1e309", True, None, []))):
        with pytest.raises(ValueError):
            lab_reports.validate(unit, {**form, **change})
    assert lab_reports.validate(unit, json.loads(json.dumps(form))) == form


def test_edge_reports():
    for key, changes in [('P.01',dict(mean=4)),('P.02',dict(train=140)),
                         ('P.04',dict(shapes='0×64 и 50×64')),('P.09',dict(errors2=2))]:
        with pytest.raises(ValueError):
            lab_reports.validate(key, {**valid_summary(key), **changes})
    assert lab_reports.validate("P.07", {**valid_summary("P.07"), "sil2": ""}).get("sil2") is None
    assert lab_reports.validate("P.08", {**valid_summary("P.08"), "r2_1": "−0,25"})["r2_1"] == -.25
    for rows in (0, 2):
        form = dict(rows=rows, minimum=0, maximum=0, mean=0, letters=0, _version=1)
        assert lab_reports.validate("P.01", form) == form
    with pytest.raises(ValueError):
        lab_reports.validate("P.09", {**valid_summary("P.09"), "errors3": 1})


def test_labelled_p09_example(capsys):
    source = code("P.09", 0).replace("return None",
        "return [r.argmax() if abs(r[0]-r[1])>tau else -1 for r in P]")
    exec(source, {"__name__":"__main__"})
    assert [s.split("принято ")[1] for s in capsys.readouterr().out.splitlines()] == [
        "3 ошибок 1", "2 ошибок 0", "0 ошибок 0"]


def test_explained_precision():
    key="01.01"
    seed=next(s for s in range(5000) if problems.problem(key,s,1)[1] == 5/21)
    for value, cause in [("","empty"),("1e400","invalid"),("0,238","precision"),("−0.2381","sign"),
                         ("0,2381","correct"),("0.2381","correct")]:
        ok=problems.matches(value,5/21)
        category, explanation=problems.feedback(key,seed,1,value,ok)
        assert category==cause and bool(explanation)!=ok
    assert problems.matches("2",2) and problems.matches("0",0)
    assert problems.matches("1.000050",1) and not problems.matches("1.000052",1)
