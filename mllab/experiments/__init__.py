"""Deterministic educational experiments. Replaying a prefix restores all states."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

REGISTRY = {}


def clean(x):
    if isinstance(x, (tuple, list, np.ndarray)):
        return [clean(v) for v in x]
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, np.generic):
        return clean(x.item())
    if isinstance(x, float):
        return (float(f'{x:.9g}') if 0 < abs(x) < 1e-5 else round(x, 8)) if math.isfinite(x) else None
    return x


@dataclass
class Experiment:
    calc: Callable
    steps: int
    controls: dict
    editable: bool

    def create(self, config=None, seed=0):
        c = config or {}
        v = {}
        for key, spec in self.controls.items():
            value = float(c.get(key, spec[1]))
            if not math.isfinite(value):
                raise ValueError("Требуется конечное число")
            lo, hi, step = (0, len(spec[2])-1, 1) if len(spec)==3 else spec[2:]
            value = min(hi, max(lo, lo+step*round((value-lo)/step)))
            v[key] = int(value) if step == 1 else round(value, 9)
        return dict(seed=int(seed)%2**31, t=0, params=v, edits={})

    def restore(self, snapshot):
        s = self.create(snapshot.get('params'), snapshot.get('seed',0))
        s['t'] = min(self.steps, max(0, int(snapshot.get('t',0))))
        if self.editable:
            for i, point in list(snapshot.get('edits',{}).items())[:128]:
                if point is None:
                    s['edits'][str(int(i))] = None
                else:
                    x,y,c = point
                    if not (abs(x) <= 100 and abs(y) <= 100 and c in (0,1,2)):
                        raise ValueError("Проверьте координаты")
                    s['edits'][str(int(i))] = [float(x),float(y),int(c)]
        return s

    def apply(self, state, action):
        return self.restore({**state, **action})

    def step(self, state):
        return self.apply(state, {'t':state['t']+1})

    def snapshot(self, state):
        return self.restore(state)

    def evaluate(self, state):
        s = self.restore(state)
        rng = np.random.default_rng(s['seed'])
        model = self.calc(rng,s['t'],s['edits'],**s['params'])
        if 'stepLimit' in model:
            model['stepLimit']=min(self.steps,max(0,int(model['stepLimit'])))
            if s['t']>model['stepLimit']:
                return self.evaluate({**s,'t':model['stepLimit']})
        return clean({'state':s, **model})


# Shared calculation engines should still open on the topic of the lesson.
PRESETS = {
    '03.02':dict(mode=1), '04.02':dict(outlier=-1), '04.05':dict(kind=2,penalties=1),
    '05.01':dict(kind=0), '06.02':dict(cost=5), '06.06':dict(rho=.95),
    '07.02':dict(shape=0), '07.05':dict(labels=8,compare=1), '08.04':dict(kind=1),
    '08.05':dict(m=2), '09.08':dict(mode=2), 'X.09':dict(n=1,m=2,boot=0,depth=10),
    'X.10':dict(right=1), 'X.12':dict(obs=1), 'X.13':dict(kind=0),
    'X.18':dict(mix=1), 'X.22':dict(bn=1,drop=0),
}


def register(ids, steps=0, edit=False, **controls):
    def wrap(fn):
        for key in ids.split():
            if key in REGISTRY:
                raise RuntimeError(key)
            preset = PRESETS.get(key,{})
            specs = {k:(s[0],preset.get(k,s[1]),*s[2:]) for k,s in controls.items()}
            REGISTRY[key] = Experiment(fn,steps,specs,edit)
        return fn
    return wrap


def scene(title, summary, formula, metrics, columns=(), rows=(), **plots):
    return dict(title=title, summary=summary, formula=formula, metrics=metrics,
                columns=columns, rows=list(rows)[:150], **plots)


def curve(label,x,y):
    return dict(label=label, xy=np.column_stack([x,y]))


def field(fn, bounds=(-4,4,-4,4), n=52):
    x,y = np.meshgrid(np.linspace(*bounds[:2],n),np.linspace(*bounds[2:],n))
    return dict(z=np.asarray(fn(np.c_[x.ravel(),y.ravel()])).reshape(n,n), bounds=bounds)


def points(rng,edits,base=None,n=9):
    if base is None:
        a = rng.normal(0,0.84,(2*n,2))
        a[:n] -= [1.25,0.72]
        a[n:] += [1.25,0.72]
        base = np.c_[a,np.repeat([0,1],n)]
    out = dict(enumerate(base))
    for k,item in edits.items():
        i=int(k)
        if item is None:
            out.pop(i,None)
        else:
            out[i]=item
    if len(out)<2:
        raise ValueError("Оставьте как минимум два объекта")
    data=np.array(list(out.values()),dtype=float)
    return data[:,:2],data[:,2].astype(int),list(out)


def require_binary(y):
    if set(y)!={0,1}:
        raise ValueError("Оставьте хотя бы по одному объекту классов A и B")


def cloud(x,y,ids,**kw):
    return dict(points=np.column_stack([x,y]),ids=ids,**kw)


def load():
    from importlib import import_module
    from pkgutil import iter_modules
    for mod in sorted(iter_modules(__path__),key=lambda m:m.name):
        if not mod.name.startswith('_'):
            import_module('.'+mod.name,__name__)
    return REGISTRY
