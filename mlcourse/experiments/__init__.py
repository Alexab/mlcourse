"""Deterministic educational experiments. Replaying a prefix restores all states."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

REGISTRY = {}

# Axis meanings are part of the exported figure, also in the offline report.
AXES = {
    'robot':('Впереди, м','Слева, м'), 'errors':('Признак x','Ответ y'),
    'generalize':('Аргумент x','Измерение y'), 'metrics':('Порог','Цена ошибок'),
    'nw':('Запрос x','Ответ y'), 'optimize':('Параметр x','Параметр y'),
    'logistic':('Отступ M','Значение функции'), 'multi':('Ложные тревоги, FPR','Полнота, TPR'),
    'regularize':('lg λ','Вес'), 'svr':('Признак x','Ответ y'),
    'platt':('Балл','Вероятность'), 'tree':('x','y'),
    'bayes':('Показание датчика','Взвешенная плотность'),
    'density':('Значение x','Плотность'), 'semi':('Сдвиг b','Целевая функция Q'),
    'em':('Наблюдение x','Вероятность группы 2'), 'bias':('Признак x','Ответ y'),
    'gradient':('Признак x','Значение'), 'deep':('Номер слоя','Стандартное отклонение'),
    'memory':('Такт','Сигнал'), 'spike':('Такт','Потенциал'),
    'embedding':('Проекция 1','Проекция 2'), 'first_fit':('Признак x','Ответ y'),
    'least':('Признак x','Ответ y'), 'svd':('Координата 1','Координата 2'),
    'newton':('Признак x','Ответ y'), 'robust':('Признак x','Ответ y'),
    'irls':('Признак x','Значение'), 'missing':('Признак x','Резервный признак z'),
}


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
    sweep: str = ""
    descending: bool = False
    unit: str = ''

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
        t=0
        if self.sweep:
            lo,_,step=self.controls[self.sweep][2:]
            pos=round((v[self.sweep]-lo)/step)
            t=self.steps-pos if self.descending else pos
        return dict(seed=int(seed)%2**31, t=t, params=v, edits={})

    def restore(self, snapshot):
        s = self.create(snapshot.get('params'), snapshot.get('seed',0))
        t = min(self.steps, max(0, int(snapshot.get('t',0))))
        if self.sweep:
            key=self.sweep
            lo,_,step=self.controls[key][2:]
            # Explicit slider values take precedence, including pre-sweep snapshots.
            if key not in snapshot.get('params',{}) and 't' in snapshot:
                s['t']=t
                pos=self.steps-t if self.descending else t
                s['params'][key]=round(lo+pos*step,9)
        else:
            s['t']=t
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
        if self.sweep and 't' in action and 'params' not in action:
            state={**state,'params':{k:v for k,v in state['params'].items() if k!=self.sweep}}
        return self.restore({**state, **action})

    def step(self, state):
        return self.apply(state, {'t':state['t']+1})

    def snapshot(self, state):
        return self.restore(state)

    def evaluate(self, state):
        s = self.restore(state)
        rng = np.random.default_rng(s['seed'])
        model = self.calc(rng,s['t'],s['edits'],**s['params'])
        if self.unit=='03.13' and s['params'].get('view')==2:
            model['axes']=('Номер строки','Ответ y')
        elif 'axes' in model:
            pass
        elif self.calc.__name__ in AXES:
            model['axes']=AXES[self.calc.__name__]
        elif 'heat' in model or 'ids' in model:
            model['axes']=('Признак 1','Признак 2')
        if self.unit=='X.24':
            model['formula']=r'Z=XV_k,\qquad \widehat X=ZV_k^\top'
        if self.unit=='11.03':
            for key in ('½Hⱼⱼwⱼ²','С линейным членом','ΔL при удалении'):
                model['metrics'].pop(key,None)
        if self.unit in ('04.01','04.02'):
            # Defer the dual coefficients and KKT constraints until 04.03.
            model['title']='Ширина разделяющей полосы' if self.unit=='04.01' else 'Нарушение и цена ошибки'
            model['summary']='Синее кольцо отмечает выбранную точку. Отступ M меньше единицы означает нарушение ξ = 1 − M. В режиме «Своя» длина нормали равна единице.'
            model['metrics']={k:x for k,x in model['metrics'].items() if k in ('Ширина','Функционал','M','ξ')}
            model['columns']=model['columns'][:4]
            model['rows']=[row[:4] for row in model['rows']]
            model['emphasis']=[row[2] for row in model['rows']]
        if 'stepLimit' in model:
            model['stepLimit']=min(self.steps,max(0,int(model['stepLimit'])))
            if s['t']>model['stepLimit']:
                return self.evaluate({**s,'t':model['stepLimit']})
        return clean({'state':s, **model})


# Shared calculation engines should still open on the topic of the lesson.
PRESETS = {
    '03.02':dict(mode=1,eta=.17,batch=4), '04.02':dict(outlier=-1), '04.05':dict(kind=2),
    '02.05':dict(mode=1),'03.03':dict(mode=2,noise=0,eta=.12),'03.04':dict(mode=4,eta=.3),
    '03.09':dict(mode=1),'06.06':dict(mode=0),
    '07.08':dict(mode=1),'08.04':dict(kind=1),'11.04':dict(drop=0,train=0),'11.05':dict(drop=.5,train=1),
    '11.08':dict(mode=0),'11.10':dict(mode=2),
    '05.01':dict(kind=0), '06.02':dict(cost=5), '06.08':dict(rho=.95),
    '07.02':dict(shape=0,start=1), '07.05':dict(labels=8,compare=1), '08.05':dict(kind=1),
    '08.06':dict(m=2), '09.08':dict(mode=2), 'X.09':dict(n=1,m=2,boot=0,depth=10),
    'X.02':dict(kind=0), 'X.07':dict(kind=0), 'X.10':dict(right=1), 'X.12':dict(obs=1), 'X.13':dict(kind=0),
    'X.18':dict(mix=1), 'X.22':dict(bn=1,drop=0),
}


def register(ids, steps=0, edit=False, sweep='', descending=False, **controls):
    def wrap(fn):
        for key in ids.split():
            if key in REGISTRY:
                raise RuntimeError(key)
            preset = PRESETS.get(key,{})
            specs = {k:(s[0],preset.get(k,s[1]),*s[2:]) for k,s in controls.items()}
            REGISTRY[key] = Experiment(fn,steps,specs,edit,sweep,descending,key)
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
