# Reproduce v0.4

Requirements: Python 3.10+, C++20-capable g++, sufficient RAM for
full-day dense model design, and authorized Databento XNAS.ITCH MBO
AAPL **CSV.zst** batch files covering February 3–7 and 10–14, 2025.
Raw data and per-event/decision derivatives are deliberately excluded.
The two original batch archives were roughly 763 MiB combined;
the local replay outputs were ~117 MiB. Do not publish proprietary
market data; consult the applicable license before redistributing
any market-derived artifact. This release shares only aggregates
and fitted parameters.

From repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install ".[plots,mbo-audit]"
python -m unittest discover -s tests -v
mkdir -p reproduced/v04/models data/local
g++ -std=c++20 -O3 cpp/mbo_replay.cpp -o reproduced/mbo_replay
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1

# Set these paths to your authorized batches.
FIRST=data/raw/AAPL-20250203-07.zip
SECOND=data/raw/AAPL-20250210-14.zip
python -m bisque.mbo --archive "$FIRST" --dates 20250203 20250204 20250205 20250206 20250207 --output data/local --exe reproduced/mbo_replay
python -m bisque.mbo_audit --archive "$FIRST" --dates 20250203 20250204 20250205 20250206 20250207 --data data/local --output reproduced/v04/pretest_audit.csv

# Refit from pretest only; compare coefficients against supplied artifacts.
python -m bisque.mbo_forecast train --data data/local --output reproduced/v04/models
python -m bisque.mbo_control train --data data/local --models reproduced/v04/models/frozen_models.json --output reproduced/v04/models

# Decode test only after model/decision policy lock.
python -m bisque.mbo --archive "$SECOND" --dates 20250210 20250211 20250212 20250213 20250214 --output data/local --exe reproduced/mbo_replay
python -m bisque.mbo_audit --archive "$SECOND" --dates 20250210 20250211 20250212 20250213 20250214 --data data/local --output reproduced/v04/holdout_audit.csv
# Exact published model/policy, no fit on test:
python -m bisque.mbo_forecast evaluate --data data/local --models results/v04/models/frozen_models.json --output reproduced/v04
python -m bisque.mbo_control evaluate --data data/local --models results/v04/models/frozen_models.json --policies results/v04/models --output reproduced/v04
python -m bisque.mbo_mandate --data data/local --models results/v04/models/frozen_models.json --output reproduced/v04/exploratory_mandate
python -m bisque.mbo_report --results reproduced/v04
```

Check the frozen code and model hashes:
```sh
python - <<'PY'
from pathlib import Path
import hashlib,json
f=json.loads(Path('results/v04/freeze_manifest.json').read_text())
for name,h in f['files'].items():
    assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h,name
print('All primary frozen hashes match')
PY
```

Python/library/solver versions can change numerical fit results slightly.
The supplied immutable model and policy files allow evaluation independent
of refitting. Input metadata is validated, each compressed day is streamed
and hashed against its provider manifest, and the raw/derived files
stay in ignored local directories. The released reports and figures
require only aggregate CSVs.
