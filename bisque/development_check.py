"""Additional retrospective check. These development dates were previously seen."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from scipy.stats import nbinom, poisson

from .cross_distribution import fit_shapes, joint_ll
from .cross_hawkes import BURN, load_day, MODES
from .cross_validation import frozen_models
from .mbo_cross_ingest import DEVELOPMENT, SYMBOLS
from .verify import require, read, rows, unique, close


def generate(data, root):
    base = root / "results"
    lock = read(base / "v06/pre_replay_lock.json")
    models = frozen_models(base / "v05/development_models.json", lock["frozen_v05_mean_sha256"])
    source = read(base / "v05/source_provenance.json")
    train, check = DEVELOPMENT[:3], DEVELOPMENT[3:]
    days = {d: load_day(data, d) for d in DEVELOPMENT}
    for d, s in days.items():
        require(s.provenance == source[d], "development source mismatch")
    result = []
    for mode in MODES:
        def pair(day):
            x = days[day].counts
            return x[BURN:], models[mode].predict(x)[BURN:]
        yy, mm = zip(*(pair(d) for d in train))
        shape = np.array(fit_shapes(np.concatenate(yy), np.concatenate(mm), "independent_nb"))
        for d in check:
            y, mu = pair(d)
            lp = poisson.logpmf(y, mu)
            ln = nbinom.logpmf(y, shape, shape / (shape + mu))
            np.testing.assert_allclose(ln.sum(axis=1), joint_ll(y, mu, "independent_nb", shape),
                                       atol=1e-8, rtol=1e-9)
            for i, symbol in enumerate(SYMBOLS):
                k = slice(2 * i, 2 * i + 2)
                result.append(dict(date=d, symbol=symbol, model=mode, marks=int(y[:, k].sum()),
                                   poisson_nll=float(-lp[:, k].sum()), nb2_nll=float(-ln[:, k].sum())))
    return result


def summarize(table, root):
    reference = unique(rows(root / "results/v05/development_scores.csv"), "date", "symbol", "model")
    panel = unique(table, "date", "symbol", "model")
    require(panel.keys() == reference.keys() and len(panel) == 32, "incomplete development panel")
    for key, r in panel.items():
        require(int(r["marks"]) == int(reference[key]["executions"]), "different scored marks")
        close(r["poisson_nll"], -float(reference[key]["log_likelihood"]), "Poisson reconciliation")
        require(0 < float(r["nb2_nll"]) < np.inf, "invalid NB2 loss")

    def metrics(sample):
        n = sum(int(r["marks"]) for r in sample)
        p, b = (sum(float(r[k]) for r in sample) / n for k in ("poisson_nll", "nb2_nll"))
        return dict(marks=n, poisson=p, nb2=b, reduction_pct=100 * (1 - b / p))
    full = [r for r in table if r["model"] == "cross"]
    return dict(models={m: metrics([r for r in table if r["model"] == m]) for m in MODES},
                directed_by_target={s: metrics([r for r in full if r["symbol"] == s]) for s in SYMBOLS},
                directed_by_date={d: metrics([r for r in full if r["date"] == d]) for d in DEVELOPMENT[3:]},
                directed_cells_improved=sum(float(r["poisson_nll"]) > float(r["nb2_nll"]) for r in full))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, help="Recompute from the March 3–7 local replay")
    p.add_argument("--output", type=Path, default=Path("reproduced/development_nb2.csv"))
    args = p.parse_args()
    root = Path(".")
    if args.data:
        table = generate(args.data, root)
        summary = summarize(table, root)
        args.output.parent.mkdir(exist_ok=True, parents=True)
        with args.output.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
    else:
        summary = summarize(rows(root / "results/v07/development_nb2.csv"), root)
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
