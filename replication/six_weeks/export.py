"""Reduce private run output to daily scores and aggregate diagnostics only."""
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('Usage: export.py RUN_DIR NEW_DIR')
    src, dst = map(Path, sys.argv[1:])
    result = json.loads((src / 'report.json').read_text())
    dst.mkdir(exist_ok=False)
    with (dst / 'daily.jsonl').open('x') as out:
        for r in result.pop('daily'):
            row = {k: r[k] for k in ('date', 'marks', 'scores', 'split')}
            print(json.dumps(row, allow_nan=False, separators=(',', ':')), file=out)
    (dst / 'summary.json').write_text(json.dumps(result, allow_nan=False, indent=2) + '\n')
