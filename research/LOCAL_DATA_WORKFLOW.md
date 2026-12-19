# Avoid future multi-GB uploads

Keep all original licensed Databento archives on your own computer. Each
validation/holdout week belongs in its own folder with the four single-symbol
ZIPs unmodified. This command requires Python 3.10+ and a C++20 compiler.
Use the original downloaded ZIPs, no splitting needed locally.

From this repository, on macOS or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
mkdir -p data/local
c++ -std=c++20 -O3 cpp/mbo_replay_v05.cpp -o /tmp/bisque-mbo-replay
python -m bisque.mbo_cross_ingest \
  --batch-dir "$HOME/Downloads/bisque-validation" \
  --dates 20250310 20250311 20250312 20250313 20250314 \
  --output data/local/validation --exe /tmp/bisque-mbo-replay --workers 2
```

The loader detects each symbol from the package metadata rather than
filenames and checks SHA-256 on every source file. The output includes
100 ms counts, 500 ms quote-shadow grids and diagnostic files. Retain
them locally. They are market-data derivatives, not public repository
material; only transmit them for authorized private analysis if your
market-data agreement permits it. Never upload raw or derived per-event
data to a public GitHub repository. On a Mac without the compiler,
install Apple Command Line Tools (`xcode-select --install`) first.

To reproduce the development model with March 3–7 (put those ZIPs in
a separate folder), change the date list/output path above to the
development week, then run:

```sh
OPENBLAS_NUM_THREADS=2 python -m bisque.cross_hawkes --phase train \
  --data data/local/development --output reproduced/v05
OPENBLAS_NUM_THREADS=2 python -m bisque.cross_hawkes --phase evaluate \
  --data data/local/development --output reproduced/v05
```

## Reproduce v0.6 validation

Install the optional dependencies for audit, figures and technical note.

```sh
python -m pip install ".[note,mbo-audit]"
python -m unittest discover -s tests -v
mkdir -p reproduced/v06
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2
python -m bisque.cross_validation --data data/local/validation --output reproduced/v06 \
  --models results/v05/development_models.json --lock results/v06/pre_replay_lock.json
python -m bisque.cross_direction --data data/local/validation --output reproduced/v06 \
  --models results/v05/development_models.json --lock results/v06/pre_replay_lock.json
python -m bisque.mbo_cross_audit --batch-dir "$HOME/Downloads/bisque-validation" \
  --dates 20250310 20250311 20250312 20250313 20250314 \
  --data data/local/validation --output reproduced/v06/opening_audit.csv --workers 2
python -m bisque.validation_figures --results reproduced/v06
```

The v0.6 PDF is a fixed written research note with generated charts, not a
general-purpose report that dynamically rewrites all numerical claims.
To regenerate the published note with its archived figures:

```sh
python -m bisque.technical_note_pdf --results results/v06 --output reproduced/v06/Bisque_Research_Note_v0.6.pdf
```

Compare reproduced numerical tables to results/v06 (allow for small floating
point differences across platforms); never overwrite the archived results or
protocol. No final April/June holdout model evaluation was performed.
