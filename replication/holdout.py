"""Frozen four-instrument, two-week scorecard. No fitting or selection in this module."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import nbinom, poisson
from verify_totals import require
HERE = Path(__file__).resolve().parent
from bursts import evaluate
from bisque.cross_hawkes import BURN, MODES, SYMBOLS, N, load_day
from bisque.mbo_cross_ingest import HOLDOUT
from bisque.cross_validation import block_ratio, frozen_models

# Positive numbers favor the first entry. First contrast is the new primary.
PAIRS = (("cross_nb2", "cross_poisson"), ("cross_nb2", "cross_geometric"),
         ("cross_nb2", "pooled_external_nb2"),
         ("cross_poisson", "pooled_external_poisson"), ("cross_nb2", "own_nb2"),
         ("cross_nb2", "seasonal_nb2"))


def geometric(y, mu):
    """Geometric log probability on nonnegative integers, with mean mu."""
    return y*np.log(mu) - (y+1)*np.log1p(mu)


def read(p):
    return json.loads(p.read_text())


def models_and_shapes(repo):
    cal = read(repo / "results/v06/gamma_calibration.json")
    models = frozen_models(repo / "results/v05/development_models.json", cal["frozen_mean_sha256"])
    shapes = {k: np.array(cal["shapes"][k]["independent_nb"]) for k in MODES}
    return models, shapes


def transform(y, models, shapes):
    require(y.shape == (N, 8) and np.issubdtype(y.dtype, np.integer) and np.all(y >= 0), "counts")
    obs = y[BURN:]
    size = len(obs)
    scores = {}
    for key in MODES:
        mu = models[key].predict(y)[BURN:]
        require(np.all(mu > 0) and np.isfinite(mu).all(), "invalid forecast")
        if key == "own":
            apple = obs[:, :2].copy(), mu[:, :2].copy()
        r = shapes[key]
        for name, values in [("poisson", poisson.logpmf(obs, mu)),
                             ("geometric", geometric(obs, mu)),
                             ("nb2", nbinom.logpmf(obs, r, r / (r + mu)))]:
            require(np.isfinite(values).all(), "nonfinite score")
            scores[key + "_" + name] = values.reshape(size, 4, 2).sum(axis=2)
    return dict(counts=obs.reshape(size,4,2).sum(axis=2), scores=scores, apple=apple)


def describe(sessions):
    marks = np.stack([s["counts"].sum(axis=0) for s in sessions])
    require(np.all(marks > 0), "empty instrument-day")
    ll = {k:np.stack([s["scores"][k].sum(axis=0) for s in sessions])
          for k in sessions[0]["scores"]}
    def compare(x, y):
        delta = ll[x] - ll[y]
        def gain(idx):
            return float(delta[:,idx].sum()/marks[:,idx].sum())
        avg = delta.sum(axis=1) / marks.sum(axis=1)
        d = [(s["scores"][x]-s["scores"][y]).sum(axis=1) for s in sessions]
        c = [s["counts"].sum(axis=1) for s in sessions]
        return dict(nats_per_mark=gain(slice(None)), equal_date=float(avg.mean()),
                    dates_won=int(np.sum(avg > 0)), dates=len(avg),
                    reduction_percent=float(100*(1-ll[x].sum()/ll[y].sum())),
                    conditional_95_by_block_minutes={
                        str(m):list(block_ratio(d,c,m)[1:]) for m in (1,5,15)},
                    by_target={s:gain([i]) for i,s in enumerate(SYMBOLS)},
                    omit_target={s:gain([j for j in range(4) if j!=i]) for i,s in enumerate(SYMBOLS)})
    return dict(marks=int(marks.sum()), loss_per_mark={k:float(-v.sum()/marks.sum()) for k,v in ll.items()},
                contrasts={x+"_vs_"+y:compare(x,y) for x,y in PAIRS})


def report(days, shapes, baseline):
    require(tuple(days) == HOLDOUT, "must score all dates in order")
    output = {}
    for name, dates in (("april", HOLDOUT[:5]), ("june", HOLDOUT[5:]), ("combined", HOLDOUT)):
        output[name] = describe([days[d] for d in dates])
        output[name]["apple_bursts"] = evaluate({d:days[d]["apple"] for d in dates},
                                                shapes["own"][:2], baseline)
    output["daily"] = {
        d:{sym:dict(marks=int(s["counts"][:,i].sum()),
                    log_likelihood={k:float(v[:,i].sum()) for k,v in s["scores"].items()})
           for i,sym in enumerate(SYMBOLS)} for d,s in days.items()}
    return output


def score(tmp, repo):
    models, shapes = models_and_shapes(repo)
    days, provenance = {}, {}
    for day in HOLDOUT:
        data = load_day(tmp, day)
        days[day] = transform(data.counts, models, shapes)
        provenance[day] = data.provenance
    result = report(days, shapes, read(HERE / "evidence/apple.json")["baselines"])
    result["data_checks"] = provenance
    return result
