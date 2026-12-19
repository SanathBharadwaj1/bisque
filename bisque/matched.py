"""AAPL matched-marginal dependence check. See research/EXTENSION_V07.md."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, binom, poisson

from .cross_hawkes import BURN, N, history, segments
from .cross_distribution import fit_shapes, gamma_group_ll
from .cross_validation import block_ratio, frozen_models
from .mbo_cross_ingest import VALIDATION, open_seconds


def endpoints(y, mu, r):
    """Two NB marginals. For S, use an NB total and binomial allocation."""
    if y.shape != mu.shape or y.ndim != 2 or y.shape[1] != 2:
        raise ValueError("expected paired counts and means")
    if not np.isfinite(r) or r <= 0 or not np.all(np.isfinite(mu) & (mu > 0)):
        raise ValueError("invalid shape or mean")
    if not np.all(np.isfinite(y) & (y >= 0) & (y == np.floor(y))):
        raise ValueError("counts must be finite nonnegative integers")
    n, m = y.sum(axis=1), mu.sum(axis=1)
    independent = nbinom.logpmf(y, r, r / (r + mu)).sum(axis=1)
    shared = nbinom.logpmf(n, r, r / (r + m)) + binom.logpmf(y[:, 0], n, mu[:, 0] / m)
    # Check the total and allocation factorization against the original analytic expression.
    np.testing.assert_allclose(shared, gamma_group_ll(y, mu, r), rtol=1e-9, atol=1e-9)
    return independent, shared


def mixture(a, b, weight):
    if not 0 <= weight <= 1:
        raise ValueError("mixture weight outside [0,1]")
    if weight in (0, 1):
        return (a, b)[int(weight)]
    return np.logaddexp(a + np.log1p(-weight), b + np.log(weight))


def fit_weight(a, b):
    if a.shape != b.shape or not a.size or not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError("invalid endpoint likelihoods")
    def objective(w):
        return -float(mixture(a, b, w).mean())
    fit = minimize_scalar(objective, method="bounded", bounds=(0., 1.), options={"xatol": 1e-10})
    if not fit.success:
        raise RuntimeError("mixture optimizer failed")
    return min((0., 1., float(fit.x)), key=objective)


def estimate(y, mu):
    # Flatten only for the common marginal shape fit. Preserve pairs for dependence.
    r = fit_shapes(y.reshape(-1, 1), mu.reshape(-1, 1), "independent_nb")[0]
    i, s = endpoints(y, mu, r)
    return dict(marginal_shape=r, shared_weight=fit_weight(i, s),
                shared_mle=fit_shapes(y, mu, "instrument_gamma")[0],
                side_shapes=fit_shapes(y, mu, "independent_nb"))


def score(y, mu, p):
    i, s = endpoints(y, mu, p["marginal_shape"])
    ii, ss = endpoints(y, mu, p["shared_mle"])
    r = np.asarray(p["side_shapes"])
    return {"poisson": poisson.logpmf(y, mu).sum(axis=1),
            "per_side_nb": nbinom.logpmf(y, r, r / (r + mu)).sum(axis=1),
            "independent": i, "shared": s,
            "mixture": mixture(i, s, p["shared_weight"]),
            "independent_at_shared_mle": ii, "shared_at_shared_mle": ss}


def load_apple(data, day, provenance):
    prefix = Path(data) / f"AAPL_{day}"
    meta = json.loads(prefix.with_suffix(".diag.json").read_text())
    if (meta["symbol"] != "AAPL" or meta["date"].replace("-", "") != day
            or meta["count_bin_ms"] != 100 or meta["session_open_utc_seconds"] != open_seconds(day)
            or any(meta[k] != v for k, v in provenance.items())):
        raise ValueError(f"replay metadata mismatch on {day}")
    path = prefix.with_suffix(".counts.csv")
    with path.open() as f:
        if f.readline().strip() != "bin,add_bid,add_ask,cancel_bid,cancel_ask,execute_bid,execute_ask,other":
            raise ValueError("unexpected event mapping")
    a = np.loadtxt(path, delimiter=",", skiprows=1, dtype=np.int64, ndmin=2)
    if (a.shape[1] != 8 or np.any(a < 0) or np.any(a[:, 0] >= N * 5)
            or np.any(np.diff(a[:, 0]) <= 0) or a[:, 1:].sum() != meta["regular_events"]):
        raise ValueError("malformed event counts")
    y = np.zeros((N, 2), dtype=np.int64)
    np.add.at(y, a[:, 0] // 5, a[:, 5:7])
    return y


def apple_mean(model, y):
    if np.any(model.kernels[:, :2, 2:] != 0):
        raise ValueError("forecast requires unavailable external history")
    return model.base[segments(len(y)), :2] + np.einsum(
        "nkj,kij->ni", history(y), model.kernels[:, :2, :2], optimize=True)


def run(data, archive, output):
    base = archive / "v06"
    lock = json.loads((base / "pre_replay_lock.json").read_text())
    models = frozen_models(archive / "v05/development_models.json", lock["frozen_v05_mean_sha256"])
    provenance = json.loads((base / "source_provenance.json").read_text())
    with (base / "frozen_mean_scores.csv").open() as f:
        known = {(r["date"], r["model"]): r for r in csv.DictReader(f) if r["symbol"] == "AAPL"}

    def day_data(day):
        y = load_apple(data, day, provenance[day]["AAPL"])
        obs = y[BURN:]
        for key in ("seasonal", "own"):
            mu = apple_mean(models[key], y)[BURN:]
            row = known[day, key]
            if int(obs.sum()) != int(row["scored_executions"]):
                raise ValueError(f"execution count mismatch on {day}")
            np.testing.assert_allclose(poisson.logpmf(obs, mu).sum(), float(row["log_likelihood"]),
                                       rtol=1e-10, atol=1e-7)
        return obs, mu

    cy, cm = zip(*(day_data(day) for day in VALIDATION[:2]))
    params = estimate(np.concatenate(cy), np.concatenate(cm))
    saved = json.loads((base / "gamma_calibration.json").read_text())["shapes"]["own"]
    np.testing.assert_allclose(params["side_shapes"], saved["independent_nb"][:2], rtol=1e-6)
    np.testing.assert_allclose(params["shared_mle"], saved["instrument_gamma"][0], rtol=1e-6)
    days, scores, totals = {}, [], []
    # Retrospective attribution by realized two-sided count, never used as input.
    contributions = {k: {"bins": 0, "marks": 0, "gain_nats": 0.0}
                     for k in ("empty", "one_to_nine", "ten_plus")}
    for day in VALIDATION[2:]:
        obs, mu = day_data(day)
        ll = score(obs, mu, params)
        total = obs.sum(axis=1)
        for k, mask in (("empty", total == 0), ("one_to_nine", (total > 0) & (total < 10)),
                        ("ten_plus", total >= 10)):
            contributions[k]["bins"] += int(mask.sum())
            contributions[k]["marks"] += int(total[mask].sum())
            contributions[k]["gain_nats"] += float((ll["per_side_nb"] - ll["poisson"])[mask].sum())
        scores.append(ll)
        totals.append(obs.sum(axis=1))
        days[day] = {"marks": int(obs.sum()), "bins": len(obs),
                     "loss": {k: float(-v.sum() / obs.sum()) for k, v in ll.items()}}
    n = sum(int(c.sum()) for c in totals)
    losses = {k: float(-sum(z[k].sum() for z in scores) / n) for k in scores[0]}
    contrasts = {}
    for lhs, rhs in (("independent", "shared"), ("mixture", "independent"),
                     ("mixture", "shared"), ("mixture", "per_side_nb"),
                     ("per_side_nb", "poisson"), ("independent_at_shared_mle", "shared_at_shared_mle")):
        ds = [s[lhs] - s[rhs] for s in scores]
        gain, lo, hi = block_ratio(ds, totals, 5)
        contrasts[lhs + "_vs_" + rhs] = dict(gain=gain, low=lo, high=hi,
                                               wins=sum(int(d.sum() > 0) for d in ds))
    result = dict(status="post_hoc_AAPL_own_mean", fit_dates=VALIDATION[:2], parameters=params,
                  daily=days, marks=n, loss=losses, paired_5min=contrasts,
                  apple_nb_vs_poisson_by_count=contributions)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", required=True, type=Path)
    p.add_argument("--archive", default=Path("results"), type=Path)
    p.add_argument("--output", default=Path("reproduced/v07/matched.json"), type=Path)
    args = p.parse_args()
    run(args.data, args.archive, args.output)
