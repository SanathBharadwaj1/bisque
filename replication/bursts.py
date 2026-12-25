"""Exploratory burst forecasts for Bisque. See DESIGN.md. No per-bin output."""
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import nbinom, poisson

CUT = 10
METHODS = ("frequency", "poisson", "nb2", "logistic")


def tail(mu, shapes):
    """P(B + A >= CUT) for independent, not necessarily identical, NB marginals."""
    mu, r = np.asarray(mu), np.asarray(shapes)
    if (mu.ndim != 2 or mu.shape[1] != 2 or r.shape != (2,)
            or not np.all(np.isfinite(mu) & (mu > 0))
            or not np.all(np.isfinite(r) & (r > 0))):
        raise ValueError("need two finite positive means and shapes")
    p, q = (r / (r + mu)).T
    total = nbinom.sf(CUT - 1, r[0], p)
    for k in range(CUT):
        total += nbinom.pmf(k, r[0], p) * nbinom.sf(CUT - k - 1, r[1], q)
    return np.clip(total, 0, 1)


def design(mu):
    x = np.log(mu.sum(axis=1))
    return np.column_stack((np.ones(len(x)), x))


def fit_baselines(data):
    """Only the calibration sessions enter this function."""
    x = np.concatenate([design(mu) for y, mu in data])
    z = np.concatenate([y.sum(axis=1) >= CUT for y, mu in data]).astype(float)
    if not 0 < z.mean() < 1:
        raise ValueError("degenerate calibration sample")
    def obj(b):
        v = x @ b
        return np.mean(np.logaddexp(0, v) - z * v), x.T @ (expit(v) - z) / len(x)
    fit = minimize(obj, [-3., 1.], method="BFGS", jac=True, options={"gtol": 1e-9})
    if np.max(np.abs(fit.jac)) > 1e-7 or not np.isfinite(fit.fun):
        raise RuntimeError(fit.message)
    return {"frequency": float(z.mean()), "coefficients": fit.x.tolist()}


def forecasts(mu, shapes, fit):
    return {"frequency": np.full(len(mu), fit["frequency"]),
            "poisson": poisson.sf(CUT - 1, mu.sum(axis=1)),
            "nb2": tail(mu, shapes),
            "logistic": expit(design(mu) @ fit["coefficients"])}


def metrics(z, p):
    if z.shape != p.shape or not np.all((p >= 0) & (p <= 1)):
        raise ValueError("invalid probabilities")
    alert = p >= .2
    fp, fn = int((alert & ~z).sum()), int((~alert & z).sum())
    q = np.clip(p, 1e-15, 1 - 1e-15)  # binary log loss only
    return dict(predicted=float(p.mean()), brier=float(np.mean((p - z)**2)),
                log_loss=float(-np.where(z, np.log(q), np.log1p(-q)).mean()),
                false_positives=fp, misses=fn, alerts=int(alert.sum()),
                cost_per_1000=1000 * (fp + 4 * fn) / len(z))


def evaluate(data_by_date, shapes, fit):
    def score(data):
        z = np.concatenate([y.sum(axis=1) >= CUT for y, mu in data])
        mu = np.concatenate([mu for y, mu in data])
        return dict(bins=len(z), executions=sum(int(y.sum()) for y, _ in data),
                    bursts=int(z.sum()), observed=float(z.mean()), never_cost=4000 * float(z.mean()),
                    models={k: metrics(z, p) for k, p in forecasts(mu, shapes, fit).items()})
    out = {d: score([pair]) for d, pair in data_by_date.items()}
    out["overall"] = score(list(data_by_date.values()))
    return out


def apple(data, repo):
    from bisque.matched import apple_mean, load_apple
    from bisque.cross_validation import frozen_models
    from bisque.cross_hawkes import BURN
    from bisque.mbo_cross_ingest import VALIDATION
    base = repo / "results/v06"
    cal = json.loads((base / "gamma_calibration.json").read_text())
    models = frozen_models(repo / "results/v05/development_models.json", cal["frozen_mean_sha256"])
    prov = json.loads((base / "source_provenance.json").read_text())
    r = cal["shapes"]["own"]["independent_nb"][:2]
    def pair(d):
        y = load_apple(data, d, prov[d]["AAPL"])
        return y[BURN:], apple_mean(models["own"], y)[BURN:]
    fit = fit_baselines([pair(d) for d in VALIDATION[:2]])
    scores = evaluate({d: pair(d) for d in VALIDATION[2:]}, r, fit)
    return dict(baselines=fit, own_nb_shapes=r, scores=scores)
