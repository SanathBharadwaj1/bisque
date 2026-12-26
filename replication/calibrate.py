"""Historical sensitivity analysis. No data downloads, no new dates."""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import gammaln, pdtr, betainc, xlogy

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from bisque.calibration import adapt
from bisque.cross_hawkes import BURN, design, fit, load_day
from bisque.cross_validation import frozen_models
from bisque.mbo_cross_ingest import DEVELOPMENT, HOLDOUT, SYMBOLS
from replication.attribution import split

PARAMS = ROOT.parent / 'results/v05/development_models.json'
HALF_LIVES = (0, 60, 300, 900)  # seconds, zero denotes no adaptation
SEED = 20261226


def refit(folder, control):
    """Only the pooled lag basis changes the ridge term under expansion."""
    expected = json.loads(PARAMS.read_text())['training_provenance']
    sessions = [load_day(folder, day) for day in DEVELOPMENT[:3]]
    for s in sessions:
        if s.provenance != expected[s.day]:
            raise ValueError('training grid provenance: ' + s.day)
    args = design(sessions)
    original = fit(*args, 'pooled_external')
    for key in ('rates', 'base', 'kernels'):
        np.testing.assert_allclose(getattr(original, key), getattr(control, key),
                                   rtol=1e-6, atol=1e-7)
    return fit(*args, 'pooled_external', matched=True)


def scores(y, mu, shape):
    """Entrywise log probability. No parameter fitting on scoring dates."""
    fac = gammaln(y + 1)
    out = {'poisson': xlogy(y, mu) - mu - fac}
    if shape is not None:
        out['nb2'] = (gammaln(y + shape) - gammaln(shape) - fac
                      - shape * np.log1p(mu / shape) - y * np.log1p(shape / mu))
    return out


def diagnostics(day, y, mu, shape, half_life, uniforms):
    """Randomized marginal PIT and zero-event probabilities. Pool eight streams."""
    for r, name in [(None, 'poisson'), (np.ones_like(shape), 'geometric'), (shape, 'nb2')]:
        if r is None:
            left = pdtr(np.maximum(y - 1, 0), mu)
            zeros = np.exp(-mu)
        else:
            left = betainc(r, np.maximum(y, 1), r / (r + mu))
            zeros = np.exp(-r * np.log1p(mu / r))
        mass = np.exp(scores(y, mu, r)['poisson' if r is None else 'nb2'])
        pit = np.where(y > 0, left, 0.) + uniforms * mass
        edges = np.linspace(0, 1, 11)
        hist = np.histogram(np.clip(pit, 0, 1), bins=edges)[0]
        if hist.sum() != y.size:
            raise ValueError('incomplete PIT')
        yield dict(date=day, seconds=half_life, law=name, bins=y.size,
                   zeros=int((y == 0).sum()), expected_zeros=float(zeros.sum()),
                   **{'d%d' % j: int(h) for j, h in enumerate(hist)})


def run(march, later):
    cal = json.loads((ROOT.parent / 'results/v06/gamma_calibration.json').read_text())
    frozen = frozen_models(PARAMS, cal['frozen_mean_sha256'])
    models = {k: frozen[k] for k in ('own', 'pooled_external', 'cross')}
    models['matched'] = refit(march, models['pooled_external'])
    archive = json.loads((ROOT / 'results.json').read_text())['original_protocol']
    rows, checks = [], []
    for day in HOLDOUT:
        print('Evaluating', day, flush=True)
        session = load_day(later, day)
        for sym, observed in session.provenance.items():
            if observed['member_sha256'] != archive['data_checks'][day][sym]['member_sha256']:
                raise ValueError('source mismatch: ' + day + sym)
        counts = session.counts
        y = counts[BURN:]
        means = {name: model.predict(counts) for name, model in models.items()}
        uniforms = np.random.default_rng(SEED + int(day)).random(y.shape)
        for seconds in HALF_LIVES:
            pred = {k: (adapt(counts, v, seconds) if seconds else v)[BURN:]
                    for k, v in means.items()}
            ll = {}
            for name, mu in pred.items():
                r = None if name == 'matched' else np.array(cal['shapes'][name]['independent_nb'])
                for law, values in scores(y, mu, r).items():
                    ll[name + '_' + law] = values.reshape(len(y), 4, 2).sum(axis=(0, 2))
                if name == 'cross' and seconds in (0, 300):
                    checks.extend(diagnostics(day, y, mu, r, seconds, uniforms))
            for j, sym in enumerate(SYMBOLS):
                ix = [2*j, 2*j+1]
                marks = int(y[:, ix].sum())
                vals = {k: float(v[j]) for k, v in ll.items()}
                if not seconds:
                    old = archive['daily'][day][sym]
                    if marks != old['marks']:
                        raise ValueError('count mismatch')
                    for k, val in vals.items():
                        if k != 'matched_poisson':
                            np.testing.assert_allclose(val, old['log_likelihood'][k],
                                                       rtol=0, atol=1e-6)
                volume, timing = np.sum([split(y[:, i], pred['cross'][:, i],
                                                pred['matched'][:, i]) for i in ix], axis=0)
                np.testing.assert_allclose(volume + timing,
                    vals['cross_poisson'] - vals['matched_poisson'], atol=1e-6, rtol=0)
                rows.append(dict(date=day, symbol=sym, seconds=seconds, marks=marks,
                                 **vals, volume_nats=volume, timing_nats=timing))
    return rows, checks, models["matched"].json()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('march', type=Path)
    p.add_argument('later', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    if a.output.exists():
        p.error('choose a new output directory')
    rows, pit, params = run(a.march, a.later)
    a.output.mkdir(parents=True)
    (a.output / 'matched.json').write_text(json.dumps(params, indent=2) + '\n')
    for filename, rows in zip(('calibration.csv', 'pit.csv'), (rows, pit)):
        with (a.output / filename).open('x', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
