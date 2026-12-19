# Bisque v0.7.0 reproduction audit

December 19, 2026 · [Paper](../paper/Bisque-Thesis.pdf) · [Project](../README.md)

The input was `bisque-research-v0.6.0.zip` with SHA-256
`37676958fd241d0d4e52dbb4330fb52ca00b8e28071c34e2c614d8332742c640`.
Archive integrity passed. The standalone v0.6 PDF and the embedded PDF had
identical extracted text. Their PDF containers differ. The 126 original tests
passed before any changes. Results below distinguish saved quantities from new
calculations. This package excludes raw market data, per-event outputs and credentials.
In v0.7.1, generic February filenames replace the two provider job identifiers.
The original data digests are unchanged. See the [retrospective check](DEVELOPMENT_CHECK.md).

## Reproduction ledger

| Stage | Daily source files replayed | Rows replayed | Independent top checks | Result |
|---|---:|---:|---:|---|
| AAPL, Feb 3–14 | 10 / 10 | 37,807,689 | 30 / 30 | Forecast and policy test tables, contrast tables and book checks identical by byte |
| Four instruments, Mar 3–7 | 20 / 20 | 353,006,402 | 20 / 20 | Retrained all four models. Two-thread artifact, scores and contrasts identical by byte |
| AAPL, Mar 10–14 | 5 / 5 | 41,156,456 | 5 / 5 | Daily totals, own and seasonal Poisson scores, shapes, and book checks reconciled |
| MSFT, NVDA, QQQ, Mar 10–14 | 0 / 15 | 0 | 0 / 15 | Incomplete inputs. Checked archive consistency only |
| Total | 35 / 50 | 431,970,547 | 55 / 70 | [Member-level evidence](../results/v07/replay_receipt.json) |

The 35 daily members passed provider SHA-256 checks and matched the saved
diagnostics. A separate signed-volume reconstruction checked both best prices
and displayed quantities. A checkpoint samples the book at one instant.
It cannot establish exact queue priority or validate every event. The
February audit samples three times per date. The March audit samples 09:35 ET.

- Re-estimation used Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, pandas 2.2.3,
  zstandard 0.25.0 and g++ 14.2.0. With a single BLAS thread, the largest
  absolute change in a fitted mean coefficient across models was about
  1.01 × 10⁻¹² or less. Two threads reproduced the frozen artifact exactly.
  The archive lock identifies the original model. It cannot certify a date
  of creation or establish independent preregistration.
- The original February guide passed a file where a directory was required.
  The [corrected command](../results/v04/REPRODUCIBILITY.md) reproduced the
  original policy table. This audit evaluated the frozen February models
  and policies. It did not retrain them.
- The buffered replay wrapper disables synchronized standard I/O. It uses
  the unchanged v0.5 parser. Its AAPL March 12 outputs matched the standard
  executable byte for byte. All five AAPL validation dates were processed
  through both entry points. The new command uses fresh temporary outputs
  to avoid the legacy ingest tool's reuse of existing cache files.
- The new checks cover the February and March work. Earlier experiments are
  preserved with their original evidence. The new run includes unit tests and
  quick simulations for those components, without a fresh LOBSTER replay.
- The full validation table has 113,455 timestamp flags, zero timestamp
  clamps, zero crossed or invalid completed regular-session groups and
  15,034 shadow-queue priority mismatches. Handling clock flags differently
  could affect the timing comparison. No latency or execution guarantee follows.

## Checks without paid data

Run `python -m bisque.verify` from the repository root. It checks the v0.4
freeze list, v0.6 protocol and v0.5 model lock, coefficient signs, spectral
bounds, source totals and paired score arithmetic. It uses the 100 mean score
rows, all 48 distribution rows and 48 direction rows. It cross-checks the
Poisson likelihood in both tables, marginal histogram counts, attribution
and mixture estimates. It does not reconstruct the original intraday block
resamples or re-estimate the multi-symbol dispersion parameters.

A positive gain is the baseline loss minus the candidate loss. Compute each
loss by summing negative log probabilities over all scored bins and dividing
by their total execution count. This weights daily per-mark losses by executions.
Use 100 × (1 − 0.7670970406 / 1.6054996770) for the fixed-mean comparison.
With NB2, the analogous pooled-to-directed reduction is
100 × (1 − 0.7670970406 / 0.7672427358). Each NB2 mean specification had its own
shape calibration. A different scoring period or a different law can change
the sign. Over March 12–14 the directed Poisson model actually trails the
pooled Poisson model by 0.000432 nats per mark.

The Apple count groups are a retrospective description added during this
revision. The denominator for contribution is the total sum of per-bin NB2
log-probability gains over Poisson. Zero-execution bins contribute to the
numerator even though they add no marks to the score denominator. The cutoff
of ten executions has no role in fitting or predicting.

## Replay the validation week

Requires a C++20 compiler and locally authorized Databento XNAS.ITCH files.
Each original batch ZIP should cover one symbol and the entire March 10–14,
2025 week. Specify MBO, daily CSV with zstd compression, pretty UTC timestamps,
pretty prices and mapped symbols. Keep the provider metadata and manifest.
The parser here expects the CSV format. No API credentials are needed.

~~~sh
python -m pip install ".[mbo-audit,plots]"
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2
# Set this directory to the folder holding the original ZIPs.
BATCH="$HOME/Downloads/bisque-validation"
python -m bisque.replay_check --apple-only --batch-dir "$BATCH" --workers 2
# With all four original ZIPs, omit --apple-only.
python -m bisque.replay_check --batch-dir "$BATCH" --workers 2
~~~

The Apple-only path was rerun on the complete three-part AAPL archive. The
four-symbol branch uses the original scoring functions and compares the daily
scores, intervals, direction models and calibration tables. It has not been
executed end to end on those 20 raw members in this revision. New comparison
code was tested with the archived results and intentionally changed values.
Integer totals must match. The floating tolerance for regenerated tables is
2 × 10⁻⁶ absolute or relative. The local output directory defaults to
`reproduced/v07`. All temporary grids are removed after the run.

A split ZIP can be passed via `--sources data/local/sources.json` instead
of `--batch-dir`. Use paths relative to the repository root or absolute
paths. For Apple only, the mapping looks like this.

~~~json
{"AAPL":{"parts":["data/local/AAPL-val-part-aa","data/local/AAPL-val-part-ab","data/local/AAPL-val-part-ac"]}}
~~~

The [development guide](LOCAL_DATA_WORKFLOW.md) covers refitting the mean model.
Use a fresh data directory for each run. To rebuild the chart after installing
the plots extra, run `python -m bisque.evidence_figure`.

## Evidence still needed

Recover all five days for MSFT, NVDA and QQQ, then run the full comparison.
For the proposed April 7–11 and June 2–6 studies, fix the models, data filters
and contrasts in advance. Evaluate each week separately with the same scoring
denominators. Report negative results as well as positive ones. Retain all
licensed raw files and per-bin grids locally. No new data purchase or release
to an external repository occurred during the audit.

## Render the working paper

From the repository root, run the following commands.

~~~sh
python -m pip install ".[note]"
python -m bisque.verify
python paper/render.py
~~~

The PDF appears at `reproduced/paper/Bisque-Thesis.pdf`. The renderer uses
the archived summary, matched estimates and fixed v0.7 text and tables. New
data require editing the manuscript. The fonts in `paper/fonts` retain
their original licenses. The math font comes from Matplotlib.
