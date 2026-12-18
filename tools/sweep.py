"""Repeatable numerical smoke run. This measures Python and JSON, not browser rendering."""
from pathlib import Path
import json
import random
from statistics import median
import time
import warnings

from mlcourse.courseware import MODELS


def run():
    rng=random.Random(92113)
    rows=[]
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        for k,m in MODELS.items():
            for seed in range(10):
                config={n:rng.randrange(len(a[2])) if len(a)==3 else rng.uniform(a[2],a[3])
                        for n,a in m.controls.items()}
                state=m.create(config,seed)
                state['t']=rng.randint(0,m.steps)
                t=time.perf_counter()
                z=m.evaluate(state)
                json.dumps(z,allow_nan=False)
                duration=round((time.perf_counter()-t)*1000,3)
                assert z['metrics'] and z['formula'] and z['summary']
                rows.append(dict(key=k,seed=seed,ms=duration,state=state))
    ms=sorted(r['ms'] for r in rows)
    out=Path('artifacts')
    out.mkdir(exist_ok=True)
    (out/'sweep.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
    print(len(ms),'median',median(ms),'p95',ms[int(len(ms)*.95)],'max',ms[-1])


if __name__=='__main__':run()
