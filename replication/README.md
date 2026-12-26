# Bisque | Two later weeks on Nasdaq

The [July–December evaluation](six_weeks/README.md) now reports all 30 dates from the proposed calendar. The earlier work below informed the design.

The original March code and score tables remain in place. This extension uses AAPL, MSFT, NVDA and QQQ for April 7–11 and June 2–6, 2025. It includes the failures, the 12 candidate count forecasts and the shorter Apple study. The [two-page note](../paper/Bisque-Nasdaq-Replication.pdf) covers the fixed comparisons. The attribution below was devised afterward.

## Read the numbers without a data subscription

From the repository root, with Python 3.10 or later, run

~~~sh
python3 replication/verify_totals.py
python3 replication/integrity_tests.py
python3 replication/attribution.py
~~~

The first command verifies release checksums and recounts losses from the daily log likelihoods in [results.json](results.json). The second tests corrupted inputs. The third reconciles both terms of the diagnostic below to each of the 40 instrument-day score differences. These commands need only the standard library. Validating the split itself requires the underlying forecasts.

For a separate check in a spreadsheet, add each model column in [likelihoods.csv](tables/likelihoods.csv), negate the sum and divide by total marks. A positive percentage reduction is 100 × (1 − candidate loss / baseline loss). Use the same rows in both arms. Check against [all six contrasts](tables/contrasts.csv) and [date and target omissions](tables/omissions.csv). Each omitted target leaves its inputs available to the model. With Matplotlib installed, run `python3 replication/figure.py` to regenerate the chart from this table.

## Did June go wrong on daily volume or intraday timing?

The original comparison asks whether each outside bid and ask stream deserves its own coefficient. Under a Poisson likelihood, the directed model won every April date and lost every June date against the pooled external model. To locate the loss, split the realized score difference for each day, instrument and side. Write d and p for the two forecast vectors over half-second bins, D and P for their sums, y for observed counts, and N for the total observed count. All logs are natural.

~~~text
Daily count term    N log(D / P) − (D − P)
Timing term         sum over t of y[t] log((d[t] / D) / (p[t] / P))
~~~

These terms add to the directed log likelihood minus the pooled log likelihood. The first term compares predicted totals for a side over a scored day. The second compares which half-seconds receive forecast mass. This is an algebraic attribution of sequential scores after the fact. Normalizing with a full day's forecasts would leak future information into any live feature.

| Period | Daily count | Timing | Total |
|---|---:|---:|---:|
| April | −0.000407 | +0.001216 | +0.000809 |
| June | −0.004256 | −0.000111 | −0.004367 |
| Combined | −0.001481 | +0.000845 | −0.000636 |

Units are nats per scored execution. In June, daily totals accounted for 97.46% of the net deficit. Timing gains and losses offset across instruments. Excluding NVDA from target scores turns June's total from −12,149.77 to +394.98 nats. This sensitivity and the short calendar limit generalization. The [daily terms](tables/attribution.csv) and [implementation](attribution.py) are exploratory.

## What the frozen test measures

- Each daily sequence consists of 46,800 half-seconds. Discard the first 240 bins after initializing the lag filters. Include zeros throughout scoring. The main score is the sum of negative log probabilities across eight streams, divided by total visible fills. Each matched resting-order fill and decrement counts once.
- March 3–5 supplied conditional mean parameters. March 10–11 supplied NB2 dispersion shapes. Within a mean specification, Poisson, geometric and independent per-side NB2 share expected counts. The geometric distribution fixes NB2 shape at one. Each different mean specification has its own calibrated NB2 shapes.
- [The Apple study](tables/apple.csv) uses a separate March 10–14 fit and the 09:35–15:55 window. Its marks overlap the four-symbol score. Book and flow features raised loss by 0.60% versus the intensity-only gate. All shadow-quote calculations are hypothetical.
- The 95% intervals resample synchronized blocks within each date, with 4,000 draws and seed 20261218. The 1, 5 and 15 minute results condition on these dates. They cannot establish how representative two weeks are.
- The original [cross-instrument plan](methods/PROTOCOL.md), [Apple plan](methods/PLAN.md) and [burst design](methods/DESIGN.md) are historical records. The local manifest had no external timestamp. The requested methods critique and independent registration did not occur before scoring. Prior access to the dates is uncertain. All ten dates now count as used. AI assisted with implementation, analysis and drafting.

## What the audit established

The [inventory](inventory.json) reconciles 50 earlier instrument-days with 40 additional ones. The [March replay](methods/march-check.txt) recovered all 20 validation files and matched the original summaries within the repository's numerical tolerances. A separate signed-depth calculation checked bid, ask and both displayed sizes at 09:35 on all 40 new instrument-days. The second C++ counter agreed with the main book engine in 18,720,000 side-specific 100 ms bins. A second implementation of the lag recursion and log scores matched 480 likelihood totals to within 1e−9 nats in this run.

Across the new inputs, 152,835 messages carried a timestamp flag. No F row carried it. No receive times were clamped. No invalid or crossed regular-session groups were recorded. There were 31,627 queue-priority mismatches in hypothetical quote checks. The feed, assumptions and authorship are shared across checks. No independent validation or profitable trading result is claimed.

## Reproduce from licensed data

Use an isolated Python environment and install the project with its mbo-audit extra. The reference run used Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, pandas 2.2.3, zstandard 0.25.0 and g++ 14.2.0. The direct recount also needs the zstd command. Put private inputs and outputs outside the clone. These scripts do not request or purchase data.

Use single-symbol XNAS.ITCH MBO daily CSV.zst exports with ISO nanosecond timestamps, decimal prices and a mapped symbol column. Under a tape directory, create one directory per Monday and ticker, for example 2025-04-07/AAPL. Each of eight directories contains the five original daily files and metadata.json, manifest.json and condition.json. Use full UTC days ending just before the following Saturday. The replay checks member digests against the reference study. A changed provider export requires investigation.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m pip install '.[mbo-audit]'
python3 replication/replay.py ../tape ../grids
python3 replication/reproduce.py ../grids
python3 replication/checks/compare.py ../tape ../grids ../recount.json
python3 replication/checks/rescore.py ../grids
python3 replication/attribution.py ../grids ../terms.csv
python3 replication/checks/test_attribution.py
~~~

Use new output paths. The scoring code adapts the original private runner to the repository layout. The original runner's digest in results.json refers to that historical package. The root SHA256SUMS covers the current implementation. The direct counter uses the UTC offset for the ten selected daylight-time sessions only.
