"""Counterexamples and independent solutions for the lab and transfer graders."""

import numpy as np
import pytest
from test_learning import BODIES as b

from mlcourse import labs, transfer
from mlcourse.courseware import UNITS, model


def trial(key, body, seed):
    scope = {"__name__": "submission"}
    exec(labs.LABS[key]["starter"].replace("return None", body), scope)
    exec(labs.harness(key, seed).replace("from solution import solve", ""), scope)


MUTANTS = [
    b[0].replace('count("a")', 'count("b")'),
    'return [2-np.bincount(2-y[np.argsort(np.linalg.norm(X-q,axis=1),kind="stable")[:k]],minlength=3).argmax() for q in Q]',
    b[2].replace("w+eta", "w-eta"),
    b[3].replace("-gamma", "-1"),
    "return x[0],0.",
    b[5].replace("np.log(len(a))", "0"),
    b[6].replace("else c", "else c*0"),
    "return np.linalg.inv(X.T@X)@X.T@y",
    b[8].replace(">tau", ">=tau"),
    b[9].replace("v/v.sum()", "v"),
    b[10].replace("h*(1-h)", "1"),
    b[11].replace("),kernel)", "),kernel[::-1,::-1])"),
]

ALTERNATIVES = [
    """lines=[]
    for f in paths:
        lines.extend(f.read_text(encoding="utf-8").splitlines())
    if not lines:return (0,0,0.,0)
    sizes=sorted(len(x) for x in lines)
    return sizes[0],sizes[-1],float(np.mean(sizes)),sum(row.count('a') for row in lines)""",
    """from collections import Counter
    def classify(q):
        ids=sorted(range(len(y)),key=lambda i: sum((X[i]-q)**2))[:k]
        hist=Counter(y[i] for i in ids)
        return min(hist,key=lambda j:(-hist[j],j))
    return list(map(classify,Q))""",
    """from scipy.special import expit
    return w+eta*X.T@(y*expit(-y*(X@w)))/len(y)""",
    """from scipy.spatial.distance import cdist
    return np.exp(-gamma*cdist(X,Z,'sqeuclidean'))""",
    """def score(labels):
        counts=np.bincount(np.asarray(labels,dtype=int))
        return len(labels)-(counts@counts)/len(labels)
    best=-1
    for j in range(1,len(x)):
        s=(score(y)-score(y[:j])-score(y[j:]))/len(y)
        if s>best+1e-12:best=s; cut=0.5*(x[j-1]+x[j])
    return cut,best""",
    """from scipy.stats import norm
    def score(i):
        xs=X[y==i]
        return np.log(len(xs)/len(y))+norm.logpdf(Q,xs.mean(0),np.sqrt(np.var(xs,axis=0)+1e-9)).sum(1)
    return np.argmax([score(j) for j in np.unique(y)],axis=0)""",
    """from scipy.spatial.distance import cdist
    labels=cdist(X,centers).argmin(axis=1)
    a=np.asarray(centers,dtype=float).copy()
    for j in np.unique(labels):
        a[j]=np.mean(X[labels==j],axis=0)
    return a""",
    "return np.linalg.lstsq(X,y,rcond=None)[0]",
    """def vote(row):
        i=int(np.argmax(row))
        return i if row[i]-max(np.delete(row,i))>tau else -1
    return [vote(row) for row in P]""",
    """mask=(y!=pred)
    err=sum(w[mask])
    return np.where(mask,w/(2*err),w/(2*(1-err)))""",
    """a=expit(W.dot(x))
    prob=expit(np.dot(a,v))
    delta=(prob-y)*prob*(1-prob)
    return np.einsum("i,j->ij",v*a*(1-a),delta*x)""",
    """h,w=kernel.shape
    return [[np.sum(image[i:i+h,j:j+w]*kernel) for j in range(image.shape[1]-w+1)] for i in range(image.shape[0]-h+1)]""",
]


@pytest.mark.parametrize("i", range(12))
def test_wrong_and_equivalent_solutions(i, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    key = f"P.{i + 1:02d}"
    for seed in (0, 12, 23, 59):
        trial(key, ALTERNATIVES[i], seed)
    with pytest.raises(np.linalg.LinAlgError if i == 7 else (AssertionError, ValueError)):
        trial(key, MUTANTS[i], 12)


def test_p12_full_kernel():
    from scipy.signal import correlate2d

    image = np.arange(1, 9).reshape(2, 4)
    kernel = np.array([[1, 0, -1], [0, 2, 1]])
    assert correlate2d(image, kernel, "valid").tolist() == [[17, 20]]
    head = "from scipy.signal import correlate2d; return "
    trial("P.12", head + "correlate2d(image,kernel,'valid')", 12)
    for result in (
        "correlate2d(image,kernel[:,:2],'valid')",
        "correlate2d(image,kernel,'valid').T",
        "correlate2d(image,kernel,'same')",
        "np.zeros((2,2))",
        "np.nan",
        "np.inf",
    ):
        with pytest.raises((AssertionError, ValueError)):
            trial("P.12", head + result, 12)


@pytest.mark.parametrize(
    "key,seed,t,params",
    [
        ("01.04", 0, 4, dict(noise=3, slope=0.75, b=0.5)),
        ("01.04", 0, 4, dict(noise=3.8, slope=0.75, b=0.5)),
        ("01.04", 0, 0, dict(noise=4, slope=0.75, b=0.5)),
        ("04.03", 0, 0, dict(outlier=2, C=0.1)),
        ("04.08", 0, 0, dict(C=4.5, epsilon=0.6)),
        ("04.08", 0, 0, dict(C=4.9, epsilon=0.6)),
        ("04.08", 0, 0, dict(C=5.1, epsilon=0.6)),
        ("05.02", 0, 0, dict(mode=1, eps=0.25, p1=80, n1=20, p2=40, n2=1)),
        ("05.02", 0, 0, dict(mode=1, delta=0.1, p1=80, n1=4, p2=40, n2=1)),
        ("07.04", 3, 0, dict(shape=1, m=4, eps=0.75)),
    ],
)
def test_transfer_constraints(key, seed, t, params):
    exp = model(key)
    state = exp.create(params, seed)
    state["t"] = t
    verdict = transfer.check(key, seed, [], exp.evaluate(state))
    assert not verdict["correct"]
    assert verdict["why"] and "получено" in verdict["why"].lower()


def test_lab_rejection_survives_report_and_restart(tmp_path):
    from test_learning import run

    from mlcourse.server import Service
    from tools.lab_examples import valid_summary

    s = Service(tmp_path)
    key = "P.12"
    base = dict(unit=key, aid=s.api("open", dict(unit=key))["attempt"]["id"])
    reflection = dict(base, note="x" * 50, summary=valid_summary(key))
    text = s.api("source", base)["text"]
    bad = 'from scipy.signal import correlate2d; return correlate2d(image,kernel[:,:2],"valid")'
    try:
        failure = run(s, base, text.replace("return None", bad))
        assert failure["status"] == "error" and not failure.get("passed"), failure
        with pytest.raises(ValueError):
            s.api("reflection", reflection)
        assert s.store.progress()[key] < 2
    finally:
        s.jobs.close()
    s = Service(tmp_path)
    try:
        assert s.store.progress()[key] < 2
        assert run(s, base, text.replace("return None", b[11]))["passed"]
        assert s.store.progress()[key] == 2
        assert s.api("reflection", reflection)["phase"] == 3
        assert s.api("reflection", reflection)["phase"] == 3
    finally:
        s.jobs.close()


@pytest.mark.parametrize("key", [key for key in UNITS if key.startswith("X.")])
def test_reflection_after_trimming(tmp_path, key):
    from mlcourse import choices
    from mlcourse.server import Service

    s = Service(tmp_path)
    try:
        a = s.api("open", dict(unit=key))["attempt"]
        picks = choices.correct(key, a["seed"])
        request = dict(unit=key, aid=a["id"], choices=picks, note="  " + "я" * 19 + "  ")
        with pytest.raises(ValueError):
            s.api("reflection", request)
        request.update(note="  " + "я" * 20 + "  ")
        if picks:
            wrong = dict(picks)
            wrong["0"] = (wrong["0"] + 1) % len(choices.BANK[key][0][1])
            try:
                assert s.api("reflection", dict(request, choices=wrong))["phase"] < 3
            except ValueError:
                assert s.store.progress()[key] < 3
        assert s.api("reflection", request)["phase"] == 3
    finally:
        s.jobs.close()


def test_dbscan_thresholds():
    sample = {"state": {"params": {"shape": 2, "m": 4}}, "metrics": {"Групп": 2, "Ядер": 48, "Шум": 1}}
    assert transfer.check("07.04", 0, [], sample)["correct"]
    for name, value in [("Групп", 1), ("Групп", 3), ("Ядер", 47), ("Шум", 2)]:
        scene = dict(sample, metrics={**sample["metrics"], name: value})
        assert not transfer.check("07.04", 0, [], scene)["correct"]
    sample["state"]["params"]["m"] = 3
    assert not transfer.check("07.04", 0, [], sample)["correct"]


def test_double_inversion_is_clean():
    m = model("08.03")
    state = m.create(dict(noise=1))
    state["t"] = 8
    changed = m.evaluate(state)
    assert changed["metrics"]["Изменена метка"] == "да"
    x, y, v = changed["points"][0]
    state["edits"] = {"0": [x, y, 1 - v]}
    clean = m.evaluate(state)
    assert clean["metrics"]["Изменена метка"] == "нет"
    assert not transfer.check("08.03", 0, [], clean)["correct"]
