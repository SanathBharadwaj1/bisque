"""Post-score falsification check. Hold the conditional positive-count law fixed.

Two simple causal benchmarks have no fitted coefficients. Evaluate both even
if neither improves the archived models. Reset at every session open.
"""
import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.signal import lfilter
from scipy.special import expit, logit

import validate as v

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from bisque.calibration import adapt
from bisque.cross_hawkes import BURN, load_day
from bisque.cross_validation import frozen_models


def alternatives(y, p):
    """Each row sees only previously completed bins and its current prediction."""
    def past(x):
        return lfilter([0., 1.], [1., -2.**(-.5 / 300)], x, axis=0)

    seen = past((y > 0).astype(float))
    exposure = past(np.ones_like(p))
    expected = past(p)
    # Jeffreys half-counts avoid infinite log loss before seeing both outcomes.
    trailing = (seen + .5) / (exposure + 1)
    # Add 100 pseudo-events to each cell of the realized/forecast odds ratio.
    adjustment = (np.log(100 + seen) - np.log(100 + exposure - seen)
                  - np.log(100 + expected) + np.log(100 + exposure - expected))
    return trailing, expit(logit(p) + adjustment)


def calculate(folder):
    config = json.loads((ROOT / 'results/v06/gamma_calibration.json').read_text())
    model = frozen_models(ROOT / 'results/v05/development_models.json',
                          config['frozen_mean_sha256'])['cross']
    shape = np.array(config['shapes']['cross']['independent_nb'])

    def positive(mu):
        return -np.expm1(-shape * np.log1p(mu / shape))

    for week in v.WEEKS:
        for date in v.days(week):
            y = load_day(folder, date).counts
            mu = model.predict(y)
            p = positive(mu)
            full = positive(adapt(y, mu, 300., 100.))
            trailing, odds = alternatives(y, p)
            target = y[BURN:] > 0
            for name, pred in [('fixed', p), ('activity', full),
                               ('trailing', trailing), ('odds', odds)]:
                q = pred[BURN:]
                v.require(((q > 0) & (q < 1)).all(), 'probability range')
                ll = np.where(target, np.log(q), np.log1p(-q))
                for i, symbol in enumerate(v.SYMS):
                    ix = slice(2*i, 2*i+2)
                    yield dict(date=date, symbol=symbol, model=name,
                               positive=int(target[:, ix].sum()),
                               predicted=float(q[:, ix].sum()),
                               log_prob=float(ll[:, ix].sum()),
                               brier_sum=float(np.square(target[:, ix] - q[:, ix]).sum()))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: benchmarks.py GRID_DIR NEW_CSV')
    path = Path(sys.argv[2])
    rows = list(calculate(Path(sys.argv[1])))
    with path.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
