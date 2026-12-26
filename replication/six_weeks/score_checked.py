"""Score audited, cached grids with the exact six-week draft estimator.

Use only after raw replay and independent count checks. This entry point
does not read market data from the network or certify raw-data provenance.
"""
import argparse
import json
from pathlib import Path
import sys

import validate as v

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bisque.cross_validation import frozen_models
from replication.calibrate import refit


def read(path):
    return json.loads(path.read_text())


def verify_lock():
    expected = read(v.HERE / 'DRAFT-manifest.json')
    v.require(json.loads(json.dumps(v.manifest(ROOT))) == expected, 'manifest mismatch')
    return expected


def inventory(grid, march):
    """Only the files used for scoring. Record before and after the run."""
    hashes = {}
    for label, folder, dates in (
        ('training', march, v.days('20250303')[:3]),
        ('evaluation', grid, [d for w in v.WEEKS for d in v.days(w)]),
    ):
        for d in dates:
            for s in v.SYMS:
                for ext in ('diag.json', 'counts.csv', 'grid.csv'):
                    name = f'{s}_{d}.{ext}'
                    hashes[label + '/' + name] = v.digest(folder / name)
    return hashes


def compile_report(rows):
    weeks = v.WEEKS
    report = dict(primary=v.summarize(rows, weeks), secondary=v.secondary(rows, weeks),
                  exploratory={}, daily=rows)
    for model in ('own', 'pooled_external', 'cross'):
        for h in (0, 300):
            contrast = []
            for r in rows:
                a = sum(r['scores'][300][model + '_activity_only'])
                b = sum(r['scores'][h][model + '_nb2'])
                contrast.append(dict(date=r['date'], fills=r['fills'], delta=a-b))
            result = v.summarize(contrast, weeks)
            result.pop('consistency_rule')
            report['exploratory'][f'{model}_vs_{h}'] = result
    return report


def run(march, grid, lock, out):
    v.require(not out.resolve().is_relative_to(ROOT), 'use a private output directory')
    baseline = verify_lock()
    before = read(lock)
    v.require(before == inventory(grid, march), 'input manifest mismatch')
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    v.save(out / 'manifest.json', baseline)
    v.save(out / 'inputs.json', before)
    c = read(ROOT / 'results/v06/gamma_calibration.json')
    models = frozen_models(ROOT / 'results/v05/development_models.json', c['frozen_mean_sha256'])
    matched = refit(march, models['pooled_external'])
    v.save(out / 'matched.json', matched.json())
    rows = v.score(ROOT, grid, v.WEEKS, matched)
    v.require(before == inventory(grid, march), 'inputs changed during scoring')
    verify_lock()
    v.save(out / 'report.json', compile_report(rows))
    print('Completed all 30 dates')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('march', 'grid', 'lock', 'out'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    run(args.march, args.grid, args.lock, args.out)
