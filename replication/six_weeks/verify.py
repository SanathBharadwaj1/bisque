"""Recalculate the six-week claims with the standard library and aggregate files."""
import csv
from datetime import date, timedelta
import json
from math import isclose, isfinite
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent / 'evidence'
SYMBOLS = ('AAPL', 'MSFT', 'NVDA', 'QQQ')
GATES = ('fixed', 'activity', 'trailing', 'odds')
WEEKS = ('20250714', '20250811', '20250908', '20251013', '20251110', '20251208')
DATES = [(date.fromisoformat(f'{w[:4]}-{w[4:6]}-{w[6:]}') + timedelta(days=i)).strftime('%Y%m%d')
         for w in WEEKS for i in range(5)]
BASE = {'cross_nb2', 'cross_poisson', 'own_nb2', 'own_poisson',
        'pooled_external_nb2', 'pooled_external_poisson', 'matched_poisson'}
EXTRA = {'cross_activity_only', 'own_activity_only', 'pooled_external_activity_only'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def same(x, y):
    require(isclose(x, y, rel_tol=1e-10, abs_tol=1e-10), f'{x} differs from {y}')


def validate_rows(rows):
    require([r['date'] for r in rows] == DATES, 'missing, duplicate or reordered date')
    for r in rows:
        require(len(r['marks']) == 4 and all(type(n) is int and n > 0 for n in r['marks']), 'counts')
        require(set(r['scores']) == set(r['split']) == {'0', '60', '300', '900'}, 'windows')
        for h, table in r['scores'].items():
            require(set(table) == (BASE | EXTRA if h == '300' else BASE), 'model coverage')
            for vector in table.values():
                require(len(vector) == 4 and all(isfinite(x) and x < 0 for x in vector), 'log score')
            require(len(r['split'][h]) == 2, 'split length')
            delta = sum(table['cross_poisson']) - sum(table['matched_poisson'])
            require(abs(sum(r['split'][h]) - delta) < 1e-6, 'Poisson decomposition')


def weight(rows, h, key):
    marks = [r['marks'] for r in rows]
    totals = [r['scores'][h][key] for r in rows]
    def loss(values, fills):
        return -sum(values) / sum(fills)
    return dict(fills=loss(sum(totals, []), sum(marks, [])),
                dates=sum(map(loss, totals, marks)) / len(rows),
                symbols=sum(map(loss, zip(*totals), zip(*marks))) / 4)


def contrast(rows, key, h, ref):
    values = [sum(r['scores']['300'][key]) - sum(r['scores'][h][ref]) for r in rows]
    def gain(indices):
        return sum(values[i] for i in indices) / sum(sum(rows[i]['marks']) for i in indices)
    weekly, omitted = {}, {}
    for j, w in enumerate(WEEKS):
        weekly[w] = gain(range(j*5, j*5 + 5))
        omitted[w] = gain([i for i in range(30) if i//5 != j])
    return dict(gain_nats_per_fill=gain(range(30)), days_won=sum(x > 0 for x in values),
                weekly=weekly, leave_one_week_out=omitted)


def check_summary(rows, report):
    results = contrast(rows, 'cross_nb2', '0', 'cross_nb2')
    results['consistency_rule'] = (results['gain_nats_per_fill'] > 0
                                   and min(results['leave_one_week_out'].values()) > 0
                                   and sum(x > 0 for x in results['weekly'].values()) >= 5)
    require(results == report['primary'], 'primary or omission result')
    for model in ('cross', 'own', 'pooled_external'):
        for h in ('0', '300'):
            calculated = contrast(rows, model + '_activity_only', h, model + '_nb2')
            require(calculated == report['exploratory'][model + '_vs_' + h], 'activity contrast')
    for i, week in enumerate((*WEEKS, 'all')):
        group = rows if week == 'all' else rows[5*i:5*i+5]
        for h, table in group[0]['scores'].items():
            entry = report['secondary'][week][h]
            for name in table:
                for key, value in weight(group, h, name).items():
                    same(value, entry['losses'][name][key])
            for j in range(2):
                same(sum(r['split'][h][j] for r in group) / sum(sum(r['marks']) for r in group),
                     entry['volume_timing'][j])
            if h in ('0', '300'):
                streams = entry['streams']
                require([(x['symbol'], x['side']) for x in streams] ==
                        [(s, side) for s in SYMBOLS for side in ('bid', 'ask')], 'streams')
                for x in streams:
                    require(len(x['pit']) == 10 and min(x['pit']) >= 0, 'PIT bins')
                    same(sum(x['pit']), 1.)
    return results


def binary(rows, path, summary):
    with path.open(newline='') as f:
        records = list(csv.DictReader(f))
    index = {(x['date'], x['symbol'], x['model']): x for x in records}
    expected = {(d, s, m) for d in DATES for s in SYMBOLS for m in GATES}
    require(len(records) == len(index) and set(index) == expected, 'binary coverage')
    output = {}
    for m in GATES:
        values = []
        for row in rows:
            d = row['date']
            total = 0.
            for i, s in enumerate(SYMBOLS):
                x, fixed = index[d, s, m], index[d, s, 'fixed']
                require(x['positive'] == fixed['positive'] and 0 < int(x['positive']) <= min(
                    93120, row['marks'][i]), 'binary count')
                require(0 < float(x['predicted']) < 93120 and 0 <= float(x['brier_sum']) <= 93120
                        and isfinite(float(x['log_prob'])) and float(x['log_prob']) < 0, 'binary score')
                increment = float(x['log_prob']) - float(fixed['log_prob'])
                if m == 'activity':
                    delta = row['scores']['300']['cross_activity_only'][i] - row['scores']['0']['cross_nb2'][i]
                    require(abs(increment - delta) < 1e-6, 'activity identity')
                total += increment
            values.append(total)
        group = [x for x in records if x['model'] == m]
        size = 93120 * len(group)
        output[m] = dict(daily=values, zero=1-sum(float(x['predicted']) for x in group)/size,
                         brier=sum(float(x['brier_sum']) for x in group)/size,
                         loss=-sum(float(x['log_prob']) for x in group)/size)
        if m in ('fixed', 'activity'):
            streams = summary['secondary']['all']['0' if m == 'fixed' else '300']['streams']
            same(output[m]['zero'], sum(x['expected_zero'] for x in streams)/8)
            same(1-sum(int(x['positive']) for x in group)/size, sum(x['observed_zero'] for x in streams)/8)
    return output


def run(folder=EVIDENCE):
    rows = [json.loads(line) for line in (folder / 'daily.jsonl').read_text().splitlines()]
    validate_rows(rows)
    report = json.loads((folder / 'summary.json').read_text())
    primary = check_summary(rows, report)
    gates = binary(rows, folder / 'binary.csv', report)
    fills = sum(sum(r['marks']) for r in rows)
    gain = primary['gain_nats_per_fill']
    fixed = weight(rows, '0', 'cross_nb2')['fills']
    print(f"{fills:,} fills, gain {gain:+.9f} nats/fill ({gain/fixed:.4%}), {primary['days_won']} days won")
    print('Week       Gain         Gain omitting week')
    for w, value in primary['weekly'].items():
        print(w, f"{value:+.8f}  {primary['leave_one_week_out'][w]:+.8f}")
    print('Symbol   Gain       Net share   Gain omitting symbol    Days won without')
    for i, s in enumerate(SYMBOLS):
        n = sum(r['marks'][i] for r in rows)
        deltas = [[a-b for a, b in zip(r['scores']['300']['cross_nb2'], r['scores']['0']['cross_nb2'])]
                  for r in rows]
        part = sum(v[i] for v in deltas)
        rest = [sum(v)-v[i] for v in deltas]
        print(s, f'{part/n:+.8f}  {part/(gain*fills):.2%}       {sum(rest)/(fills-n):+.8f}               {sum(x>0 for x in rest)}')
    for m, x in gates.items():
        print(f"{m:9} binary loss {x['loss']:.7f}  Brier {x['brier']:.7f}  implied count loss {fixed-sum(x['daily'])/fills:.7f}")
    print('Odds beats trailing on', sum(a > b for a, b in zip(gates['odds']['daily'],
                                                           gates['trailing']['daily'])), 'dates')
    print('Aggregate checks passed. No raw data read.')


if __name__ == '__main__':
    run()
