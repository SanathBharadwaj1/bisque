"""Recompute the retrospective tables with Python's standard library."""
import csv
import math
from pathlib import Path
import sys

TABLES = Path(__file__).resolve().parent / "tables"
TARGETS = ("AAPL", "MSFT", "NVDA", "QQQ")
DAYS = tuple("202504%02d" % i for i in range(7, 12)) + tuple("202506%02d" % i for i in range(2, 7))
WINDOWS = (0, 60, 300, 900)
KEYS = ("own_poisson", "own_nb2", "pooled_external_poisson", "pooled_external_nb2",
        "cross_poisson", "cross_nb2", "matched_poisson")


def read_table(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def require(test, msg):
    if not test:
        raise ValueError(msg)


def index(rows, keys, expected):
    data = {tuple(row[k] for k in keys): row for row in rows}
    require(len(data) == len(rows) and data.keys() == expected, 'duplicate or missing keys')
    return data


def total(rows, field):
    return math.fsum(float(row[field]) for row in rows)


def loss(rows, key, weight='fills'):
    if weight == 'fills':
        return -total(rows, key) / total(rows, 'marks')
    if weight not in ('date', 'symbol'):
        raise ValueError('unknown weighting')
    groups = sorted({r[weight] for r in rows})
    return math.fsum(loss([r for r in rows if r[weight] == g], key) for g in groups) / len(groups)


def verify(rows, pit, archived):
    originals = index(archived, ('date', 'symbol'), {(d,s) for d in DAYS for s in TARGETS})
    index(rows, ('date','symbol','seconds'), {(d,s,str(h)) for d,s in originals for h in WINDOWS})
    for r in rows:
        ref = originals[r['date'], r['symbol']]
        require(r['marks'] == ref['marks'] and int(r['marks']) > 0, 'marks')
        for k in KEYS:
            require(-math.inf < float(r[k]) < 0, 'invalid likelihood')
            if r['seconds'] == '0' and k != 'matched_poisson':
                require(abs(float(ref[k])-float(r[k])) < 1e-6, 'historical score')
        delta = float(r['cross_poisson']) - float(r['matched_poisson'])
        require(abs(delta - float(r['volume_nats']) - float(r['timing_nats'])) < 1e-6, 'split')
    index(pit, ('date','seconds','law'), {(d,h,m) for d in DAYS for h in ('0','300')
                                          for m in ('poisson','geometric','nb2')})
    for day in DAYS:
        subset = [r for r in pit if r['date'] == day]
        require(len({r['zeros'] for r in subset}) == 1, 'observed zeros')
        for r in subset:
            bins = int(r['bins'])
            hist = [int(r['d%d' % j]) for j in range(10)]
            require(sum(hist) == bins == 46560*8 and min(hist) >= 0, 'PIT histogram')
            require(0 <= int(r['zeros']) <= bins and 0 <= float(r['expected_zeros']) <= bins, 'zero count')


def report(folder):
    fixed = read_table(TABLES / 'likelihoods.csv')
    index(fixed, ('date','symbol'), {(d,s) for d in DAYS for s in TARGETS})
    if folder is not None:
        rows, pit = (read_table(folder / name) for name in ('calibration.csv', 'pit.csv'))
        verify(rows, pit, fixed)
    print('Own NB2 vs directed NB2 loss (nats/fill), directed gain, positive leave-one-day-out gains')
    for weight in ('fills','date','symbol'):
        def gain(sub):
            return loss(sub,'own_nb2',weight)-loss(sub,'cross_nb2',weight)
        wins = sum(gain([r for r in fixed if r['date'] != d]) > 0 for d in DAYS)
        print(weight, round(loss(fixed,'own_nb2',weight),9), round(loss(fixed,'cross_nb2',weight),9),
              '%+.9f' % gain(fixed), wins)
    if folder is None:
        print('For the adaptive comparison supply a private output directory from calibrate.py.')
        return
    for name, dates in [('April',DAYS[:5]),('June',DAYS[5:]),('Combined',DAYS)]:
        weekly = [r for r in rows if r['date'] in dates]
        raw = [r for r in weekly if r['seconds']=='0']
        print(name, int(total(raw,'marks')), 'losses in nats/fill')
        print('sec', *KEYS)
        for h in WINDOWS:
            sel = [r for r in weekly if int(r['seconds']) == h]
            print(h, *('%.9f' % loss(sel,k) for k in KEYS))
            print('  directed vs matched Poisson gain, count, timing: ',
                  '%+.9f' % (loss(sel,'matched_poisson')-loss(sel,'cross_poisson')),
                  *('%+.9f' % (total(sel,k)/total(sel,'marks')) for k in ('volume_nats','timing_nats')))
            for model, rival in [('cross_nb2','own_nb2'), ('cross_nb2','pooled_external_nb2'),
                                 ('cross_poisson','matched_poisson')]:
                def by(field, value):
                    group = [r for r in sel if r[field] == value]
                    return loss(group,rival) - loss(group,model)
                print('  gain', model, 'over', rival, 'days won',
                      sum(by('date', d) > 0 for d in dates), 'target gains', *TARGETS,
                      *('%+.9f' % by('symbol', s) for s in TARGETS))
            if h:
                wins = [sum(loss([r for r in sel if r['date']==d],k) <
                            loss([r for r in raw if r['date']==d],k) for d in dates) for k in KEYS]
                print('  reduction vs fixed (%)', *('%+.5f' % (100*(1-loss(sel,k)/loss(raw,k))) for k in KEYS))
                print('  dates won vs fixed', *wins)
        for law in ('poisson','geometric','nb2'):
            for h in ('0','300'):
                sub = [r for r in pit if r['law']==law and r['seconds']==h and r['date'] in dates]
                n = total(sub,'bins')
                dist = sum(abs(total(sub,'d%d'%j)/n-.1) for j in range(10))
                print(law,h,'PIT L1 %.6f, zero observed %.6f expected %.6f' %
                      (dist,total(sub,'zeros')/n,total(sub,'expected_zeros')/n))


if __name__ == '__main__':
    report(Path(sys.argv[1]) if len(sys.argv)>1 else None)
