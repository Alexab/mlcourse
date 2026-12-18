"""Read the packaged data without a download or a per-user cache."""
from pathlib import Path
from functools import lru_cache

DATA=Path(__file__).with_name("data")

@lru_cache(maxsize=12)
def table(name):
    import pandas as pd
    if name in ('iris','digits'):
        from sklearn.datasets import load_iris, load_digits
        if name=='iris':
            return load_iris(as_frame=True).frame
        # Older sklearn reshapes its own array via .shape (deprecated by NumPy 2.5).
        # Limit the compatibility exception to that exact upstream operation.
        import warnings
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',r'Setting the shape on a NumPy array has been deprecated in NumPy 2\.5',
                                    DeprecationWarning, module=r'sklearn\.datasets\._base')
            return load_digits(as_frame=True).frame
    if name in ('robot2','robot4','robot24'):
        n=int(name[5:])
        columns=[f'US{i+1}' for i in range(n)] if n==24 else ['front','left','right','back'][:n]
        return pd.read_csv(DATA/(name+'.csv.gz'),names=columns+['class'])
    if name=='meter':
        return pd.read_csv(DATA/'meter.csv.gz',sep=r'\s+',header=None,names=[f'x{i+1}' for i in range(43)]+['state'])
    if name in ('ai4i','iot','power'):
        return pd.read_csv(DATA/(name+'.csv.gz'))
    raise ValueError('Неизвестный набор данных')

def xy(name):
    df=table(name)
    if name=='ai4i':
        return df.iloc[:,2:8].copy(),df.iloc[:,8].copy()
    return df.iloc[:,int(name=='iot'):-1].copy(),df.iloc[:,-1].copy()


@lru_cache(maxsize=2)
def cardio():
    """Synthetic 'pulse and hemoglobin' set with the picture of slides 01/13-14.

    114 training patients and 400 new ones. Class +1 (myocarditis) is the main class.
    The classes overlap: no rule separates them without errors.
    """
    import numpy as np
    rng = np.random.default_rng(114)
    def draw(n):
        sick = rng.random(n) < .4
        pulse = np.where(sick, rng.normal(90, 11, n), rng.normal(72, 9, n))
        hb = np.where(sick, rng.normal(124, 12, n), rng.normal(142, 12, n))
        return np.c_[pulse, hb].round(0), np.where(sick, 1, -1)
    return draw(114), draw(400)
