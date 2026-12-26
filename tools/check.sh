#!/usr/bin/env bash
# Requires Python with the project and plots extra installed, plus a C++20 compiler.
set -euo pipefail
cd "$(dirname "$0")/.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 - <<'PY'
from pathlib import Path
from hashlib import sha256
for entry in Path('SHA256SUMS').read_text().splitlines():
    digest, filename = entry.split('  ', 1)
    if sha256(Path(filename).read_bytes()).hexdigest() != digest:
        raise SystemExit('Release file changed: ' + filename)
print('Release checksums match')
PY
python3 replication/verify_totals.py
python3 replication/six_weeks/verify.py
python3 -m unittest discover -s replication/six_weeks -v
python3 replication/integrity_tests.py
python3 replication/attribution.py
python3 replication/checks/test_attribution.py
python3 -m bisque.verify
python3 -m bisque.development_check
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
"${CXX:-c++}" -std=c++20 -O3 cpp/replay_buffered.cpp -o "$scratch/bisque-replay"
python3 -m unittest discover -s tests -v
python3 -m bisque research --quick --output "$scratch/sim"
python3 -m bisque.empirical --fixture --quick --output "$scratch/empirical"
echo 'All local checks passed.'
