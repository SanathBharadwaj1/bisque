"""Rebuild private 100 ms count grids and independent top checks from licensed files."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from bisque.mbo_cross_ingest import HOLDOUT, SYMBOLS, replay
from bisque.mbo_cross_audit import check
from verify_totals import require, read


def run(inputs, output, workers):
    # Prevent stale outputs and avoid writing market data into the repository.
    require(not output.is_relative_to(ROOT.parent), 'choose a private folder outside this repository')
    output.mkdir(mode=0o700, exist_ok=False, parents=True)
    engine = output/'engine'
    subprocess.run(['c++', '-std=c++20', '-O3', str(ROOT.parent/'cpp/replay_buffered.cpp'),
                    '-o', str(engine)], check=True)
    expected = read('results.json')['original_protocol']['data_checks']

    def process(task):
        d, s = task
        group = '2025-04-07' if d in HOLDOUT[:5] else '2025-06-02'
        path = inputs/group/s
        conditions = json.loads((path/'condition.json').read_text())
        status = {r['date']: r['condition'] for r in conditions}
        iso = datetime.strptime(d, '%Y%m%d').date().isoformat()
        require(status.get(iso)=='available', 'condition '+s+d)
        source = {'directory': str(path)}
        meta = replay(source, s, d, output, engine)
        require(all(meta[k]==v for k,v in expected[d][s].items()), 'provenance '+s+d)
        check(source, s, d, output)
        return meta['member_sha256']

    with ThreadPoolExecutor(max_workers=workers) as pool:
        hashes = list(pool.map(process, [(d,s) for d in HOLDOUT for s in SYMBOLS]))
    require(len(set(hashes))==40, '40 distinct inputs required')
    print('All 40 daily files and book checks matched.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--workers', type=int, default=3)
    args = p.parse_args()
    run(args.inputs.resolve(), args.output.resolve(), args.workers)
