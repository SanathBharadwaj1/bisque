"""Rebuild forecasts and stream updates from count files and saved parameters.

Uses NumPy and the original second scorer. No SciPy or Bisque imports.
"""
import csv
from pathlib import Path
import sys

import numpy as np
from rescore import counts, DAYS, ensure, log_scores, read, SYMS


def check(grid, tables):
    params = Path(__file__).resolve().parents[2] / 'results'
    frozen = read(params / 'v05/development_models.json')
    shapes = read(params / 'v06/gamma_calibration.json')['shapes']
    models = {k: frozen['models'][k] for k in ('own', 'pooled_external', 'cross')}
    models['matched'] = read(tables / 'matched.json')
    with (tables / 'calibration.csv').open(newline='') as f:
        rows = {(r['date'], r['symbol'], int(r['seconds'])): r for r in csv.DictReader(f)}
    errors = []
    windows = [0, 60, 300, 900]
    decay = np.exp2(-.5 / np.array(windows[1:]))[:, None, None]
    b = np.exp(-.5 / np.array(frozen['taus_seconds']))[:, None]
    for day in DAYS:
        y = counts(grid, day)
        past = np.zeros((len(y), 4, 8))
        for t in range(1, len(y)):
            past[t] = b * past[t-1] + (1-b) * y[t-1]
        base = []
        for m in models.values():
            pred = np.asarray(m['base'])[np.arange(len(y)) // 3600]
            for j, kernel in enumerate(m['kernels']):
                pred += past[:, j] @ np.asarray(kernel).T
            base.append(pred)
        base = np.stack(base, axis=1)
        updated = np.empty((len(y), 3, len(models), 8))
        actual = np.zeros((3, 1, 8))
        expected = np.zeros((3, len(models), 8))
        for t, obs in enumerate(y):
            updated[t] = base[t] * (100 + actual) / (100 + expected)
            actual = decay * actual + obs
            expected = decay * expected + base[t]
        for j, mode in enumerate(models):
            r = np.ones(8) if mode == 'matched' else shapes[mode]['independent_nb']
            for w, seconds in enumerate(windows):
                mu = base[:, j] if not w else updated[:, w-1, j]
                scores = log_scores(y[240:], mu[240:], r)
                for law in (['poisson'] if mode == 'matched' else ['poisson', 'nb2']):
                    for i, sym in enumerate(SYMS):
                        ref = float(rows[day, sym, seconds][mode + '_' + law])
                        score = scores[law][:, 2*i:2*i+2].sum()
                        errors.append(abs(score - ref))
                        ensure(errors[-1] < 1e-6, (day, sym, seconds, mode, law))
    ensure(len(errors) == 1120, 'expected 1120 scores')
    print('%d comparisons passed, largest absolute error %.3g nats' % (len(errors), max(errors)))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: rescore_calibration.py LATER_GRID_DIR PRIVATE_OUTPUT_DIR')
    check(Path(sys.argv[1]), Path(sys.argv[2]))
