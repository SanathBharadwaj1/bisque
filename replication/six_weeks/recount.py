"""Independent recurrence and likelihood check. Requires NumPy and local grids.

Reads no estimator or SciPy code. The feed, parameters and matched fit are shared.
"""
from datetime import date, timedelta
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'checks'))
from rescore import SYMS, counts, ensure, log_scores, read


def calendar():
    for month in range(7, 13):
        start = date(2025, month, 8)
        for i in range(5):
            yield (start + timedelta(days=(-start.weekday()) % 7 + i)).strftime('%Y%m%d')


def forecasts(y, models, times):
    decay = np.exp(-0.5 / np.array(times))[:, None]
    history = np.zeros((len(y), len(times), 8))
    for t in range(1, len(y)):
        history[t] = decay * history[t-1] + (1-decay) * y[t-1]
    base = []
    for model in models.values():
        mu = np.repeat(np.array(model['base']), 3600, axis=0)
        for k, kernel in enumerate(model['kernels']):
            mu += history[:, k] @ np.asarray(kernel).T
        base.append(mu)
    base = np.stack(base, axis=1)
    weights = np.exp2(-0.5 / np.array([60, 300, 900]))[:, None, None]
    adjusted = np.empty((len(y), 3, len(models), 8))
    observed = np.zeros((3, 1, 8))
    expected = np.zeros((3, len(models), 8))
    for t in range(len(y)):
        adjusted[t] = base[t] * (100 + observed) / (100 + expected)
        observed = weights * observed + y[t]
        expected = weights * expected + base[t]
    return [base[240:]] + [adjusted[240:, h] for h in range(3)]


def activity(y, fixed, old_mean, new_mean, shape):
    # Keep the truncated fixed law for y > 0. Replace only the probability of zero.
    before = (shape / (shape + old_mean)) ** shape
    after = (shape / (shape + new_mean)) ** shape
    return np.where(y == 0, np.log(after), fixed + np.log((1-after)/(1-before)))


def check(grid, output):
    params = HERE.parents[1] / 'results'
    frozen = read(params / 'v05/development_models.json')
    shapes = read(params / 'v06/gamma_calibration.json')['shapes']
    models = {k: frozen['models'][k] for k in ('own', 'pooled_external', 'cross')}
    models['matched'] = read(output / 'matched.json')
    days = read(output / 'report.json')['daily']
    ensure([r['date'] for r in days] == list(calendar()), 'calendar')
    errors = []
    for row in days:
        d = row['date']
        y = counts(grid, d)
        obs = y[240:]
        ensure(obs.reshape(-1, 4, 2).sum((0, 2)).tolist() == row['marks'], d)
        paths = forecasts(y, models, frozen['taus_seconds'])
        for j, mode in enumerate(models):
            shape = np.ones(8) if mode == 'matched' else np.array(shapes[mode]['independent_nb'])
            for h, path in zip(('0', '60', '300', '900'), paths):
                mu = path[:, j]
                ll = log_scores(obs, mu, shape)
                del ll['geometric']
                if mode == 'matched':
                    del ll['nb2']
                elif h == '0':
                    fixed = ll['nb2']
                elif h == '300':
                    ll['activity_only'] = activity(obs, fixed, paths[0][:, j], mu, shape)
                for law, values in ll.items():
                    reference = row['scores'][h][mode + '_' + law]
                    for i, sym in enumerate(SYMS):
                        actual = values[:, 2*i:2*i+2].sum()
                        errors.append(abs(actual - reference[i]))
                        ensure(errors[-1] < 1e-6, (d, sym, mode, law, h))
    ensure(len(errors) == 3720, 'incomplete comparison')
    print('%d comparisons passed, largest absolute error %.3g nats' % (len(errors), max(errors)))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: recount.py GRID_DIR RUN_DIR')
    check(Path(sys.argv[1]), Path(sys.argv[2]))
