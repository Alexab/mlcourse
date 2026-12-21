"""Reproducible before/after experiments, independent of slider history."""
from .experiments import POE
from .courseware import model


def pair(key, evaluate=None):
    spec=POE[key]
    m=model(key)
    run=evaluate or m.evaluate
    start=m.create(spec.get('baseParams'),seed=spec.get('seed',0))
    if spec.get('baseT') is not None:
        start=m.apply(start,dict(t=spec['baseT']))
    before=run(start)
    start=before['state']
    param=spec.get('targetParam')
    if param:
        end=m.apply(start,dict(params={**start['params'],param:spec['targetValue']}))
    else:
        end=start
    if not param or spec.get('targetT') is not None:
        t=spec.get('targetT')
        end=m.apply(end,dict(t=t if t is not None else start['t']+1))
    after=run(end)
    return dict(before=before,after=after)
