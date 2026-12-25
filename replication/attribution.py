"""Post-hoc Poisson score attribution. Only aggregate totals leave the replay directory."""
import csv
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
SYMS = ('AAPL', 'MSFT', 'NVDA', 'QQQ')


def split(y, directed, pooled):
    """Return daily volume and within-day allocation terms for one side."""
    import numpy as np
    y, directed, pooled = (np.asarray(x, dtype=float) for x in (y, directed, pooled))
    if not (y.shape == directed.shape == pooled.shape and y.ndim == 1 and y.size):
        raise ValueError('unaligned arrays')
    if not (np.isfinite([y, directed, pooled]).all() and (y >= 0).all() and
            (directed > 0).all() and (pooled > 0).all()):
        raise ValueError('invalid counts or means')
    n = y.sum()
    a, b = directed.sum(), pooled.sum()
    volume = n * np.log(a/b) - (a-b)
    timing = np.dot(y, np.log((directed/a)/(pooled/b)))
    joint = np.sum(y*np.log(directed/pooled) - directed + pooled)
    if not np.isclose(volume+timing, joint, atol=1e-7, rtol=1e-10):
        raise ValueError('additivity')
    return float(volume), float(timing)


def derive(grids):
    sys.path.insert(0, str(ROOT.parent))
    from bisque.cross_hawkes import load_day, BURN
    from bisque.cross_validation import frozen_models
    from bisque.mbo_cross_ingest import HOLDOUT
    base = ROOT.parent/'results'
    lock = json.loads((base/'v06/gamma_calibration.json').read_text())
    models = frozen_models(base/'v05/development_models.json', lock['frozen_mean_sha256'])
    for d in HOLDOUT:
        y = load_day(grids, d).counts
        a, b = (models[k].predict(y)[BURN:] for k in ('cross', 'pooled_external'))
        y = y[BURN:]
        for i, s in enumerate(SYMS):
            parts = [split(y[:,j], a[:,j], b[:,j]) for j in (2*i,2*i+1)]
            yield dict(date=d, symbol=s, marks=int(y[:,2*i:2*i+2].sum()),
                       volume_nats=sum(t[0] for t in parts), timing_nats=sum(t[1] for t in parts))


def reconcile(rows, data, show=True):
    expected = {(day,s) for day in data for s in SYMS}
    if len(rows)!=40 or {(r['date'],r['symbol']) for r in rows} != expected:
        raise ValueError('missing or duplicate instrument-day')
    for r in rows:
        item = data[r['date']][r['symbol']]
        ll = item['log_likelihood']
        delta = ll['cross_poisson'] - ll['pooled_external_poisson']
        total = float(r['volume_nats']) + float(r['timing_nats'])
        if int(r['marks']) != item['marks'] or not math.isclose(total,delta,abs_tol=1e-6,rel_tol=1e-9):
            raise ValueError('score mismatch for '+r['date']+r['symbol'])
    if show:
        print('Directed minus pooled Poisson, nats per execution')
        print('Period    Target       Volume       Timing        Total')
        for month in ['202504','202506','2025']:
            for sym in ['ALL',*SYMS]:
                sub = [r for r in rows if r['date'].startswith(month) and sym in ('ALL',r['symbol'])]
                n = sum(int(r['marks']) for r in sub)
                v,t = [math.fsum(float(r[k]) for r in sub)/n for k in ('volume_nats','timing_nats')]
                print(f'{month:9s} {sym:6s} {v:+12.7f} {t:+12.7f} {v+t:+12.7f}')


if __name__ == '__main__':
    daily = json.loads((ROOT/'results.json').read_text())['original_protocol']['daily']
    if len(sys.argv)==3:
        rows = list(derive(Path(sys.argv[1])))
        reconcile(rows, daily)
        with Path(sys.argv[2]).open('x',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    elif len(sys.argv)==1:
        with (ROOT/'tables/attribution.csv').open() as f:
            reconcile(list(csv.DictReader(f)),daily)
    else:
        raise SystemExit('usage: python attribution.py [PRIVATE_GRIDS NEW_CSV]')
