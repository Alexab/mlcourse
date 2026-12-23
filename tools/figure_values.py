"""Independent values for the plotted series. Inputs come from visible controls."""

import math
import re
from math import comb, exp, log, log2, pi, sqrt
from statistics import NormalDist

import numpy as np
from scipy.special import expit
from scipy.stats import entropy


def expected(name, x):
    def H(p):
        return entropy([p, 1 - p], base=2)

    def normal(z, sigma):
        return NormalDist(0, sigma).pdf(z)

    def majority(n):
        return sum(comb(n, k) * x**k * (1 - x) ** (n - k) for k in range(n // 2 + 1))

    hinge = max(0, 1 - x)
    if name == "residual":
        return [abs(x), x * x]
    if name == "alarms":
        return [int(x <= p + 1e-12) for p in (0.15, 0.42, 0.55, 0.72, 0.95)]
    if name == "votes":
        return [1 / x, 5 / 6]
    if name == "variance":
        return [4 / x, sqrt(4 / x)]
    if name == "bernoulli":
        return [expit(x), expit(-x)]
    if name == "soft":
        return [expit(x - log(2)), 1 / (exp(x) + 2), 1 / (exp(x) + 2)]
    if name == "prior":
        return [x * x / 2, abs(x)]
    if name == "entropy":
        return [H(x)]
    if name == "partition":
        return [H(x), 1 - H(x)]
    if name == "correlation":
        return [(2 + 2 * x) / 4]
    if name == "bayes":
        return [0.9 * x, 0.1 * (1 - x), 9 * x / (1 + 8 * x)]
    if name == "lda":
        return [normal(0, 1), normal(0, x)]
    if name == "kl":
        kl = entropy([0.3, 0.7], [x, 1 - x])
        return [kl + H(0.3) * log(2), kl]
    if name == "chain":
        return [x - 1, -x * (1 - x) ** 2]
    if name == "dropout":
        return [1, 1 / (1 - x), 1 / (1 - x) - 1]
    if name == "forget":
        return [x, x**5, x**10]
    if name == "gru":
        return [0.6 * x, -0.2 * (1 - x), 0.6 * x - 0.2 * (1 - x)]
    if name == "minkowski":
        d = np.linalg.norm([1, 0.6], ord=x)
        return [d, d / math.hypot(1, 0.6)]
    if name == "parzen_kernels":
        return [exp(-2 * x * x), max(0, 1 - x * x), hinge]
    if name == "potential_decay":
        return [exp(-2 * x * x), 2 * exp(-2 * x * x)]
    if name == "kernel_bw":
        return [0.18 * x**4, 0.08 / x, 0.18 * x**4 + 0.08 / x]
    if name == "momentum_damp":
        return [1 - x, 1 / (1 - x)]
    if name == "loss_bounds":
        return [hinge, log2(1 + exp(-x)), exp(-x)]
    if name == "roc_power":
        return [expit(1.5 * (m - x)) for m in (1, -1)]
    if name == "svm_width":
        return [2 / x, 0.5 * x * x]
    if name == "soft_margin":
        return [c * hinge for c in (0.5, 1, 2)]
    if name == "kernel_gram":
        return [exp(-x * x / 2), (0.5 + 0.15 * x) ** 2]
    if name == "rvm_occams":
        return [log(sqrt(1 + x)), 0.4 / (1 + x)]
    if name == "penalties_four":
        return [x, math.log1p(x), -math.expm1(-x)]
    if name == "svr_tube":
        return [max(0, abs(x) - 0.5), x * x / 2]
    if name == "pn_informativity":
        return [9 / (9 + x), max(0, 1 - sqrt(x) / 3)]
    if name == "cost_complexity":
        return [exp((1 - x) / 4) + c * x for c in (0, 0.04)]
    if name == "laplace_smooth":
        return [(k + x) / (8 + 2 * x) for k in (0, 6)]
    if name == "kde_sum":
        return [(normal(t, x) + normal(t - 2, x)) / 2 for t in (0, 1)]
    if name == "mle_sigma":
        return [-log(normal(1, x) * sqrt(2 * pi))]
    if name == "outlier_trim":
        return [x / 10, 0]
    if name == "em_resp":
        return [expit(2 * x), expit(-2 * x)]
    if name == "som_decay":
        return [exp(-0.5 * (x / s) ** 2) for s in (1.5, 0.6)]
    if name == "tsvm_hat":
        return [max(0, 1 - abs(x))]
    if name == "ensemble_vote":
        return [majority(n) for n in (1, 3, 5)]
    if name == "boost_losses":
        return [exp(-x), log2(1 + exp(-x)), math.expm1(-x) ** 2 / 2]
    if name == "margin_cdf":
        return [exp(-2 * x * m * m) for m in (0.15, 0.25)]
    if name == "gbdt_step":
        return [abs(1 - x), (1 - x) ** 2]
    if name == "comboost_band":
        return [int(-1 < x <= 1), min(4, exp(-x))]
    if name == "oob_prob":
        return [1 - (1 - x) ** n for n in (1, 5, 10)]
    if name == "bias_variance":
        v = [1.6 * x**-1.4, 0.03 * x**1.6]
        return v + [sum(v)]
    if name == "mlp_params":
        return [3 * x + x + 1, 3 * x + (x + 1) * x + x + 1]
    if name == "bptt_decay":
        return [x**10]
    raise AssertionError(name)


def check_values(widget, name, spec):
    low, high, step, default = spec["range"]
    values = widget.evaluate("""el=>{
        const slider=el.querySelector('input'), pic=el.querySelector('.picture')
        const set=x=>{slider.value=x; slider.dispatchEvent(new Event('input',{bubbles:true}))}
        const lo=+slider.min,hi=+slider.max,d=+slider.step
        const seen=[]
        for(let i=0;i<=Math.floor((hi-lo)/d+1e-6);i++){
          set(lo+i*d)
          const txt=pic.querySelector('svg')?.getAttribute('aria-label')
          const gauges=[...pic.querySelectorAll('.gauge strong')].map(e=>Number(e.textContent.replace(',','.')))
          const dots=[...pic.querySelectorAll('circle[r="5"]')].map(e=>[e.cx.baseVal.value,e.cy.baseVal.value])
          seen.push([+slider.value,gauges,txt,dots])
        }
        slider.dispatchEvent(new Event('input'))
        set(lo)
        return seen
    }""")
    assert len(values) == 1 + math.floor((high - low) / step + 1e-6), name
    if spec.get("plot"):
        grid = [expected(name, low + i * (high - low) / 120) for i in range(121)]
        peak = math.ceil(10 * max(1, np.abs(grid).max()) - 1e-10) / 10
    for i, (x, got, label, dots) in enumerate(values):
        assert abs(low + i * step - x) < 1e-8, (name, x)
        if name in ("projection", "noise", "clusters"):
            nums = list(map(float, re.findall(r"\d+(?:\.\d+)?", label.replace(",", "."))))
            if name == "clusters":
                assert nums == [2, 42 if x < 0.16 else 2 if x < 0.55 else 1], (x, nums)
            elif name == "noise":
                np.testing.assert_allclose(nums, [np.mean(np.square(np.array(spec["z"]) * x)), x], rtol=6e-6)
            else:
                angle = np.radians(x)
                coord = np.array(spec["data"]) @ [
                    [np.cos(angle), -np.sin(angle)],
                    [np.sin(angle), np.cos(angle)],
                ]
                np.testing.assert_allclose(nums, np.mean(coord**2, axis=0), rtol=6e-6)
            continue
        target = expected(name, x)
        np.testing.assert_allclose(got, target, rtol=6e-6, atol=1e-10, err_msg=f"{name} {x}")
        if spec.get("plot"):
            for j, val in enumerate(target):
                pos = (val / peak + 1) / 2 if spec.get("signed") else val / peak
                np.testing.assert_allclose(
                    dots[j],
                    [48 + 518 * (x - low) / (high - low), 160 - 145 * pos],
                    atol=0.0002,
                    err_msg=f"{name} {x}",
                )
    return len(values)
