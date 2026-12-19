"""Reconstruct the validation week in a clean temporary directory.

Run from the repository root with a directory of authorized, single-symbol
CSV.zst ZIPs. Use --apple-only for the matched-marginal experiment.
"""
import argparse
import math
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import cross_direction, cross_validation, matched
from .mbo_cross_ingest import VALIDATION, SYMBOLS, discover_archives, replay
from .verify import verify, read, rows, require


def same(a, b, name, tol=2e-6):
    """Compare records recursively. Numeric fields tolerate optimizer noise."""
    if isinstance(a, dict):
        require(isinstance(b, dict) and a.keys() == b.keys(), name + " keys")
        for k in a:
            same(a[k], b[k], name + "/" + str(k), tol)
    elif isinstance(a, list):
        require(isinstance(b, list) and len(a) == len(b), name + " lengths")
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, name + "/" + str(i), tol)
    elif a != b:
        try:
            x, y = float(a), float(b)
        except (TypeError, ValueError):
            raise ValueError(name + " text mismatch") from None
        if x.is_integer() and y.is_integer():
            require(x == y, name + " integer mismatch")
        else:
            require(math.isclose(x, y, abs_tol=tol, rel_tol=tol), name + " numeric mismatch")


def compare_full(out, base):
    require(read(out / "source_provenance.json") == read(base / "source_provenance.json"),
            "source provenance")
    for name in ("frozen_mean_scores", "frozen_mean_contrasts", "timing_ablation",
                 "distribution_scores", "distribution_contrasts", "marginal_calibration",
                 "direction_scores", "direction_contrasts"):
        same(rows(out / (name + ".csv")), rows(base / (name + ".csv")), name)
    for name in ("gamma_calibration", "conditional_moments", "direction_models"):
        same(read(out / (name + ".json")), read(base / (name + ".json")), name)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sources = p.add_mutually_exclusive_group(required=True)
    sources.add_argument("--batch-dir", type=Path)
    sources.add_argument("--sources", type=Path, help="local split-archive mapping")
    p.add_argument("--apple-only", action="store_true")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--compiler", default="c++")
    p.add_argument("--output", type=Path, default=Path("reproduced/v07"))
    args = p.parse_args()
    verify(Path("."))
    if (args.output.resolve() == Path("results").resolve() or
            Path("results").resolve() in args.output.resolve().parents):
        p.error("use a working directory outside archived results")
    from .mbo_cross_audit import check
    names = ("AAPL",) if args.apple_only else SYMBOLS
    inputs = read(args.sources) if args.sources else discover_archives(args.batch_dir, names)
    base = Path("results/v06")
    prov = read(base / "source_provenance.json")
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output) as t:
        tmp = Path(t)
        exe = (tmp / "mbo").resolve()
        subprocess.run([args.compiler, "-std=c++20", "-O3", "cpp/replay_buffered.cpp",
                        "-o", str(exe)], check=True)

        def job(task):
            d, s = task
            meta = replay(inputs[s], s, d, tmp, exe)
            require(all(meta[k] == v for k, v in prov[d][s].items()), "daily provenance")
            check(inputs[s], s, d, tmp)
            return int(meta["raw_rows"])

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            n = sum(pool.map(job, [(d, s) for d in VALIDATION for s in names]))
        if not args.apple_only:
            results = args.output / "full"
            files = (tmp, results, Path("results/v05/development_models.json"),
                     base / "pre_replay_lock.json")
            cross_validation.run(*files)
            cross_direction.run(*files)
            compare_full(results, base)
        target = args.output / "matched.json"
        matched.run(tmp, Path("results"), target)
        same(read(target), read(Path("results/v07/matched.json")), "matched results")
        print(f"PASS | {n:,} normalized records | {', '.join(names)} | March 10–14, 2025")


if __name__ == "__main__":
    main()
