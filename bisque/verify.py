"""Run from the repository root. No licensed data or network connection needed.

Rebuild aggregate point estimates from per-day logs, never from the report.
A pass establishes consistency. It cannot regenerate per-bin confidence limits.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np

from .mbo_cross_ingest import DEVELOPMENT, VALIDATION, SYMBOLS
from .cross_hawkes import MODES
from .cross_distribution import DISTRIBUTIONS


def require(flag, message):
    if not flag:
        raise ValueError(message)


def close(actual, expected, label):
    require(math.isclose(float(actual), float(expected), rel_tol=2e-9, abs_tol=1e-10),
            f"{label}: {actual} != {expected}")


def read(path):
    return json.loads(path.read_text())


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def unique(data, *fields):
    indexed = {tuple(r[k] for k in fields): r for r in data}
    require(len(indexed) == len(data), f"duplicate row in {fields}")
    return indexed


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rate(values, weights):
    return math.fsum(values) / sum(weights)


def weighted(data, field):
    return rate([float(r[field]) * int(r["decisions"]) for r in data],
                [int(r["decisions"]) for r in data])


def verify(root):
    root = Path(root)
    v4, v5, v6, v7 = [root / "results" / f"v0{i}" for i in range(4, 8)]
    lock = read(v6 / "pre_replay_lock.json")
    for name, sha in read(v4 / "freeze_manifest.json")["files"].items():
        require(digest(root / name) == sha, f"v0.4 hash {name}")
    require(digest(root / "research/PROTOCOL_V06.md") == lock["protocol_sha256"], "protocol hash")
    model_path = v5 / "development_models.json"
    sha = digest(model_path)
    cal = read(v6 / "gamma_calibration.json")
    require(sha == lock["frozen_v05_mean_sha256"] == cal["frozen_mean_sha256"]
            == read(v5 / "development_score_provenance.json")["model_sha256"], "model hashes")
    model = read(model_path)
    dates = VALIDATION
    check = dates[2:]
    require(tuple(model["training_dates"]) == DEVELOPMENT[:3] and
            tuple(model["development_check_dates"]) == DEVELOPMENT[3:] and
            tuple(cal["calibration_dates"]) == dates[:2] and tuple(cal["check_dates"]) == check,
            "time partitions")
    radii = {}
    for k in MODES:
        m = model["models"][k]
        w, a = np.array(m["rates"]), np.asarray(m["kernels"])
        require(a.shape == (4, 8, 8) and np.asarray(m["base"]).shape == (13, 8), "dimensions")
        require((a >= 0).all() and (w > 0).all() and (np.array(m["base"]) > 0).all(), "positivity")
        b = a.sum(0)
        rho = float(np.max(np.abs(np.linalg.eigvals(b))))
        close(rho, m["rho"], k)
        mass = float(np.max((b @ w) / w))
        close(mass, m["weighted_row_mass"], k)
        require(rho <= mass + 1e-9 and mass <= .9800001, "stability cap")
        radii[k] = rho

    records, checkpoints, seen = {}, 0, set()
    for stage, folder, n in (("v04", v4, 10), ("v05", v5, 20), ("v06", v6, 20)):
        diag = read(folder / "replay_diagnostics.json")
        require(len(diag) == n, "missing diagnostics")
        records[stage] = sum(d["raw_rows"] for d in diag)
        if n == 20:
            prov = read(folder / "source_provenance.json")
            require(tuple(sorted(prov)) == (DEVELOPMENT if stage == "v05" else dates), "source dates")
            ck = rows(folder / "opening_audit.csv")
            require(all(r["all_four_fields_match"] == "True" for r in ck), "book top")
            require(set(unique(ck, "date", "symbol")) == {(d, s) for d in prov for s in SYMBOLS},
                    "opening audit coverage")
        else:
            ck = rows(v4 / "pretest_audit.csv") + rows(v4 / "holdout_audit.csv")
            require(len(unique(ck, "date", "checkpoint_utc")) == 30 and
                    all(r["matched"] == r["all_four_fields"] == "True" for r in ck), "February audit")
        checkpoints += len(ck)
        for r in diag:
            d, s = r["date"].replace("-", ""), r["symbol"]
            require((d, s) not in seen, "double counted instrument-day")
            seen.add((d, s))
            if n == 20:
                require(all(r[k] == v for k, v in prov[d][s].items()), f"provenance {d} {s}")
    require(sum(records.values()) == 710370053 and len(seen) == 50 and checkpoints == 70, "scope")
    f = unique(rows(v6 / "frozen_mean_scores.csv"), "date", "model", "symbol")
    require(len(f) == 100, "mean panel size")
    for d in dates:
        for m in MODES:
            panel = [f[d, m, s] for s in SYMBOLS]
            total = f[d, m, "ALL"]
            for field in ("log_likelihood", "scored_executions"):
                close(sum(float(r[field]) for r in panel), total[field], field)
            for s in (*SYMBOLS, "ALL"):
                row = f[d, m, s]
                n = int(row["scored_executions"])
                require(n == int(f[d, "cross", s]["scored_executions"]), "inconsistent mask")
                close(float(row["log_likelihood"]) / n, row["log_score_per_execution"], "mean score")

    def compare(base, ds=dates, symbols=SYMBOLS):
        pairs = [(f[d, "cross", s], f[d, base, s]) for d in ds for s in symbols]
        diffs = [float(a["log_likelihood"]) - float(b["log_likelihood"]) for a, b in pairs]
        ns = [int(a["scored_executions"]) for a, _ in pairs]
        return rate(diffs, ns), sum(ns), math.fsum(diffs)

    means = {}
    contrasts = unique(rows(v6 / "frozen_mean_contrasts.csv"), "baseline", "block_minutes")
    for m in MODES[:-1]:
        gain, n, _ = compare(m)
        daily = [compare(m, [d])[0] for d in dates]
        for interval in ("1", "5", "15"):
            c = contrasts[m, interval]
            close(gain, c["delta_nats_per_execution"], m)
            close(np.mean(daily), c["equal_date_mean"], "day average")
            require(sum(v > 0 for v in daily) == int(c["positive_dates"])
                    and int(c["scored_executions"]) == n == 4013403, "mean totals")
        means[m] = dict(gain=gain, daily=daily, wins=sum(x > 0 for x in daily))
    pool = "pooled_external"
    _, n, net = compare(pool)
    symbols = {}
    for s in SYMBOLS:
        value, marks, contribution = compare(pool, dates, [s])
        symbols[s] = dict(marks=marks, gain=value, share_of_net=contribution/net,
                          gain_excluding_target=compare(pool, dates, [x for x in SYMBOLS if x != s])[0])

    dist = unique(rows(v6 / "distribution_scores.csv"), "date", "mean_model", "distribution")
    require(len(dist) == 48, "distribution panel")
    loss, by_day = {}, {}
    ns = [int(f[d, "cross", "ALL"]["scored_executions"]) for d in check]
    require(sum(ns) == 1983970, "distribution marks")
    for m in MODES:
        loss[m], by_day[m] = {}, {}
        for family in DISTRIBUTIONS:
            vals = []
            for d, count in zip(check, ns):
                r = dist[d, m, family]
                require(count == int(r["scored_executions"]), "distribution mask")
                ll = float(r["joint_log_likelihood"])
                if family == "poisson":
                    close(ll, f[d, m, "ALL"]["log_likelihood"], "Poisson bridge")
                close(ll/count, r["log_score_per_execution"], "distribution score")
                vals.append(-ll)
            loss[m][family] = rate(vals, ns)
            by_day[m][family] = [v / k for v, k in zip(vals, ns)]
    dc = rows(v6 / "distribution_contrasts.csv")
    require(len(dc) == 9, "distribution contrasts")
    for row in dc:
        m, law, bm, blaw = [row[k] for k in ("mean_model", "distribution",
                                                 "baseline_mean", "baseline_distribution")]
        close(loss[bm][blaw] - loss[m][law], row["delta_nats_per_execution"], "distribution gain")
        require(sum(a < b for a, b in zip(by_day[m][law], by_day[bm][blaw]))
                == int(row["positive_dates"]), "win count")
    cross = loss["cross"]
    rel = 100 * (1 - cross["independent_nb"] / cross["poisson"])
    calibration = unique(rows(v6 / "marginal_calibration.csv"), "date", "distribution")
    marginal = {}
    for law in DISTRIBUTIONS:
        items = [calibration[d, law] for d in check]
        for row in items:
            count = int(row["marginal_observations"])
            h = np.array([int(row[f"pit_bin_{j}"]) for j in range(10)])
            require(sum(h) == count == 46560*8, "PIT totals")
            close(np.abs(h / count - .1).sum(), row["pit_l1_uniform"], "PIT")
            close(float(row["interval_90_coverage"]) + float(row["lower_tail_rate"])
                  + float(row["upper_tail_rate"]), 1, "coverage")
        marginal[law] = {k: float(np.mean([float(a[k]) for a in items]))
                         for k in ("interval_90_coverage", "interval_90_mean_width", "pit_l1_uniform")}

    direction = {}
    directions = unique(rows(v6 / "direction_scores.csv"), "date", "model", "symbol")
    for mode in ("book", "own", pool, "cross"):
        panel = [directions[d, mode, s] for d in check for s in SYMBOLS]
        require(len(panel) == 12 and sum(int(r["decisions"]) for r in panel) == 547080, "decisions")
        direction[mode] = {k: weighted(panel, k) for k in ("log_loss", "accuracy", "brier")}
    for row in rows(v6 / "direction_contrasts.csv"):
        close(direction[row["baseline"]]["log_loss"] - direction["cross"]["log_loss"],
              row["cross_log_loss_reduction"], "direction contrast")
    a = read(v7 / "matched.json")
    require(tuple(a["fit_dates"]) == dates[:2] and tuple(a["daily"]) == check, "extension dates")
    sizes = [int(f[d, "own", "AAPL"]["scored_executions"]) for d in check]
    require(sum(sizes) == a["marks"] == 428491, "Apple marks")
    for d, size in zip(check, sizes):
        require(a["daily"][d]["marks"] == size, "Apple daily marks")
        close(a["daily"][d]["loss"]["poisson"], -float(f[d, "own", "AAPL"]["log_score_per_execution"]),
              "Apple Poisson")
    for family, loss_value in a["loss"].items():
        daily_loss = [a["daily"][d]["loss"][family] for d in check]
        close(np.average(daily_loss, weights=sizes), loss_value, "Apple aggregate")
    attribution = list(a["apple_nb_vs_poisson_by_count"].values())
    require(sum(g["bins"] for g in attribution) == 3*46560 and
            sum(g["marks"] for g in attribution) == a["marks"], "regime totals")
    close(sum(g["gain_nats"] for g in attribution) / a["marks"],
          a["loss"]["poisson"] - a["loss"]["per_side_nb"], "additive log-score attribution")
    for key, stats in a["paired_5min"].items():
        first, second = key.split("_vs_")
        close(a["loss"][second] - a["loss"][first], stats["gain"], key)
        require(sum(r["loss"][first] < r["loss"][second] for r in a["daily"].values())
                == stats["wins"], "Apple wins")
    return dict(records=records, checkpoints=checkpoints, model_sha256=sha, spectral_radii=radii,
                mean_comparisons=means, target_attribution=symbols, distribution_loss=loss,
                cross_daily_loss=by_day["cross"], reduction_pct=rel, calibration=marginal,
                direction=direction, apple_mixture_gain=a["paired_5min"]["mixture_vs_independent"]["gain"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    report = verify(args.root)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print("PASS | archive consistency only, no market data replay")
    print(f"Source records: {sum(report['records'].values()):,} | book checks: {report['checkpoints']}")
    print(f"NB2 relative loss reduction: {report['reduction_pct']:.4f}%")
    print(f"Directed vs pooled: {report['mean_comparisons']['pooled_external']['gain']:+.6f} nats/mark")
    print(f"AAPL mixture vs independent: {report['apple_mixture_gain']:+.6f} nats/mark")


if __name__ == "__main__":
    main()
