"""Offline replay for weekly four-symbol XNAS.ITCH exports split by day and symbol."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile

import numpy as np

from score_checked import ROOT, inventory, read, verify_lock
from validate import HERE, SYMS, WEEKS, days, require, save
from bisque.mbo_cross_ingest import open_seconds
from bisque.mbo_cross_audit import check
from bisque.cross_hawkes import load_day


def iso(day):
    return datetime.strptime(day, '%Y%m%d').date().isoformat()


def filename(day, symbol):
    return f'xnas-itch-{day}.mbo.{symbol}.csv.zst'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return 'sha256:' + h.hexdigest()


def manifest(src, week):
    m = read(src / 'manifest.json')
    entries = {r['filename']: r for r in m['files']}
    expected = {filename(d, s) for d in days(week) for s in SYMS}
    require(len(m['files']) == 22 and set(entries) == expected | {'metadata.json', 'condition.json'},
            'unexpected split or duplicate entry')
    for name in ('metadata.json', 'condition.json'):
        require(digest(src / name) == entries[name]['hash'], 'metadata hash')
    meta = read(src / 'metadata.json')
    q, options = meta['query'], meta['customizations']
    start = datetime.strptime(week, '%Y%m%d').replace(tzinfo=timezone.utc)
    require(m['job_id'] == meta['job_id'] and q['dataset'] == 'XNAS.ITCH' and q['schema'] == 'mbo'
            and tuple(sorted(q['symbols'])) == SYMS and not q.get('limit')
            and q['encoding'] == 'csv' and q['compression'] == 'zstd', 'metadata')
    require(q['start'] == int(start.timestamp()) * 10**9 and
            q['end'] == int((start + timedelta(days=5)).timestamp()) * 10**9, 'range')
    require(options['split_duration'] == 'day' and all(options[k] for k in
            ('pretty_ts', 'pretty_px', 'split_symbols', 'map_symbols')), 'format')
    conditions = read(src / 'condition.json')
    require(len(conditions) == 5 and sorted(r['date'] for r in conditions if r['condition'] == 'available')
            == list(map(iso, days(week))), 'conditions')
    return entries


def pipe(path, args, output=sp.PIPE):
    with sp.Popen(['zstd', '-dc', str(path.resolve())], stdout=sp.PIPE) as proc:
        try:
            result = sp.run(args, stdin=proc.stdout, stdout=output, check=True)
        finally:
            proc.stdout.close()
        require(proc.wait() == 0, 'decompression')
    return result.stdout


def build(out):
    for source, target in [(ROOT/'cpp/replay_buffered.cpp', 'engine'), (HERE/'session_check.cpp', 'counter')]:
        sp.run(['c++', '-std=c++20', '-O3', str(source), '-o', str(out / target)], check=True)


def replay(src, entries, day, symbol, out):
    name = filename(day, symbol)
    path = src / name
    item = entries[name]
    require(path.stat().st_size == item['size'] and digest(path) == item['hash'], 'source hash')
    opening = open_seconds(day)
    prefix = out / 'grid' / f'{symbol}_{day}'
    pipe(path, [str(out/'engine'), str(prefix), str(opening)], sp.DEVNULL)
    diag = prefix.with_suffix('.diag.json')
    meta = read(diag)
    require(meta['symbol'] == symbol and meta['date'] == iso(day), 'identity')
    require(meta['regular_invalid_or_crossed_groups'] == meta['clamped_receive_timestamps'] == 0, 'book')
    header, payload = pipe(path, [str(out/'counter'), symbol, iso(day), str(opening)]).split(b'\n', 1)
    n, fills, flags, scored, bad = map(int, header.split())
    require(n == meta['raw_rows'] and fills == meta['executions'] and scored > 0
            and flags == bad == 0, 'fill audit')
    direct = np.fromstring(payload, sep=' ', dtype=np.int64).reshape(234000, 2)
    sparse = np.loadtxt(prefix.with_suffix('.counts.csv'), delimiter=',', dtype=np.int64,
                        skiprows=1, usecols=(0, 5, 6))
    replayed = np.zeros_like(direct)
    replayed[sparse[:, 0]] = sparse[:, 1:]
    require(np.array_equal(direct, replayed) and direct[1200:].sum() == scored, 'count audit')
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        (Path(tmp) / f'xnas-itch-{day}.mbo.csv.zst').symlink_to(path.resolve())
        check({'directory': tmp}, symbol, day, out / 'grid')
    meta.update(member_sha256=item['hash'].split(':')[1], session_open_utc_seconds=opening,
                count_bin_ms=100, member_bytes=item['size'])
    diag.write_text(json.dumps(meta, indent=2))
    return int(scored)


def run(source, march, out):
    verify_lock()
    require(not out.resolve().is_relative_to(ROOT), 'use a private output location')
    out.mkdir(mode=0o700, exist_ok=False)
    (out / 'grid').mkdir()
    build(out)
    seen = set()
    for week in WEEKS:
        src = source / week
        entries = manifest(src, week)
        for day in days(week):
            totals = []
            for symbol in SYMS:
                key = entries[filename(day, symbol)]['hash']
                require(key not in seen, 'duplicate source')
                seen.add(key)
                totals.append(replay(src, entries, day, symbol, out))
            y = load_day(out / 'grid', day).counts
            require(y[240:].reshape(-1, 4, 2).sum((0, 2)).tolist() == totals, 'scored counts')
    save(out / 'lock.json', inventory(out / 'grid', march))


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('Usage: replay_split.py WEEKLY_EXPORTS MARCH_GRIDS NEW_DIR')
    run(*map(Path, sys.argv[1:]))
