"""Synthetic valid reports for isolated browser and API regressions. Not distributed."""
EXAMPLES = {
    "P.01": dict(rows=3, minimum=0, maximum=4, mean=2, letters=1),
    "P.02": dict(folds=5, train=120, k=3, uniform=.92, distance=.94),
    "P.03": dict(eta=.2, before=.42, after=.45, c1=.2, norm1=3, c2=1, norm2=4),
    "P.04": dict(c=1, gamma=.1, fit=2, predict=1, shapes="80×64 и 60×64", noise=.8, linear=1, constant=.5),
    "P.05": dict(threshold=1.5, gain=.5, depth1=1, nodes1=3, depth2=2, nodes2=5),
    "P.06": dict(iris=1, synthetic=.93, queries=42, changed=0),
    "P.07": dict(colors1=4, mse1=50, colors2=8, mse2=20, method1="KMeans", method2="DBSCAN",
                 method3="single", method4="ward", ari1=.4, ari2=-.1, ari3=0, ari4=.5,
                 sil1=.3, sil2=-.2, sil3=0, sil4=.45),
    "P.08": dict(rank=2, residual=0, split="5 блоков", method1="OLS", method2="Ridge", method3="Lasso",
                 mse1=6, r2_1=-.2, mse2=4, r2_2=.2, mse3=3, r2_3=.4),
    "P.09": dict(rows=4, tau1=0, accepted1=3, errors1=1, tau2=.25, accepted2=2, errors2=0,
                 tau3=.75, accepted3=0, errors3=0),
    "P.10": dict(error=.25, total=1, mass=.5, boost=.75, bag=.8),
    "P.11": dict(index="0, 1", step=.00001, analytic=-.2, numeric=-.2, delta=0, xor="0 1 1 0"),
    "P.12": dict(h=2, w=2, height=7, width=7, filters="Горизонтальный и вертикальный", folds=5, raw=.8, mapped=.75),
}


def valid_summary(key):
    return {"_version": 1, **EXAMPLES[key]}
