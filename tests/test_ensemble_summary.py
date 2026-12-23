"""Reproduce the fixed five-fold table shown in 08.10."""
import numpy as np
import sklearn
from sklearn.model_selection import cross_val_score

from mlcourse.experiments.ensemble2 import _FOLD_HITS, _summary, ensemble_summary


def test_summary_all_models_and_folds():
    x, y, models = _summary()
    assert len(models) == len(_FOLD_HITS) == 5
    for i, (name, mean, estimator) in enumerate(models):
        scores = cross_val_score(estimator, x, y, cv=5)
        if sklearn.__version__ == '1.7.2':
            np.testing.assert_array_equal(scores, np.array(_FOLD_HITS[i]) / 60)
        assert scores.mean() == mean
        frame = ensemble_summary(None, i, None)
        assert frame['metrics'] == {'Метод': name, 'Доля верных (CV)': mean}
        assert [row[-1] for row in frame['rows']] == [m[1] for m in models]
