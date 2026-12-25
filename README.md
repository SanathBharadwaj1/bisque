# Bisque · Forecasting Nasdaq execution counts

**Sanath Bharadwaj** · Market microstructure · C++20 and Python · December 2026

[Two-page replication note](paper/Bisque-Nasdaq-Replication.pdf) · [Evidence and methods](replication/README.md) · [Original paper](paper/Bisque-Thesis.pdf) · [Model equations](research/METHODS_V06.md)

How many visible fills will hit each side of the Nasdaq book over the next 500 milliseconds? Bisque compares two ways to improve that forecast. One gives each outside instrument its own weight. The other allows quiet intervals and trading bursts to occur more often than a Poisson model predicts.

**Allowing for bursts helped on all ten later dates.** Holding expected counts fixed, negative binomial (NB2) reduced joint log loss by **55.07% against Poisson** and **10.53% against geometric**. Separate cross-instrument weights won all five April dates under Poisson, then lost all five June dates.

## Two later weeks with March parameters frozen

The test covers 9,964,616 scored visible executions across AAPL, MSFT, NVDA and QQQ. The table shows percentage reductions in joint log loss per execution. Positive values favor the first model.

| Comparison | April 7–11 | June 2–6 | Combined | Dates won |
|---|---:|---:|---:|---:|
| NB2 vs. Poisson, identical directed means | +57.03% | +51.77% | **+55.07%** | 10/10 |
| NB2 vs. geometric, identical directed means | +8.57% | +13.32% | **+10.53%** | 10/10 |
| Directed vs. pooled external, Poisson | +0.069% | −0.246% | −0.048% | 5/10 |
| Directed vs. pooled external, NB2 | +0.030% | −0.060% | −0.006% | 6/10 |

![NB2 beat geometric on ten dates. Directed Poisson beat pooling on five April dates and lost on five June dates.](replication/daily.png)

Across the 12 specifications, an own-instrument NB2 forecast achieved the lowest combined loss (0.600282 nats per fill). The directed NB2 model was close (0.600417). Giving the Apple occurrence model additional order-book and flow features also raised its loss by 0.60% in a separate test.

**Where did the June loss come from?** A [post-hoc decomposition](replication/README.md#did-june-go-wrong-on-daily-volume-or-intraday-timing) attributes 97.46% of the net directed Poisson shortfall to errors in daily fill totals by instrument and side. Excluding Nvidia from scoring reverses the sign. The result motivates a fresh test of calibration using only information available before each prediction.

## Recalculate in under a minute

The following checks require Python 3.10+ and no market data or extra packages.

~~~sh
python3 replication/verify_totals.py
python3 replication/integrity_tests.py
python3 replication/attribution.py
~~~

[Daily likelihoods](replication/tables/likelihoods.csv) · [Contrasts and intervals](replication/tables/contrasts.csv) · [Omission checks](replication/tables/omissions.csv) · [Licensed replay instructions](replication/README.md#reproduce-from-licensed-data)

## What the counts mean

The research archive spans **1,462,375,972 normalized messages**, **19,959,634 full-day visible executions**, 90 instrument-days and 30 distinct dates on one venue. Adds, cancellations and execution annotations contribute separate messages. Each visible fill counts once. The main April–June score includes empty bins and uses only the 9,964,616 fills in the scoring windows. Apple analyses overlap the same data.

The original [v0.7 audit](research/AUDIT_V07.md) lacked three March validation exports. The [completed March replay](replication/methods/march-check.txt) matched all 20 daily inputs and archived results. The new weeks passed 40 top-of-book checks. A second implementation recovered all 480 daily model-by-instrument likelihood totals. Both implementations use the same feed.

This AI-assisted historical study has no external registration or independent review. Prior access to the two later weeks is uncertain. The intervals condition on the specific sessions examined. The study establishes no trading return. Licensed data and per-bin observations are excluded.

## March baseline

| Question | Sample, March 2025 | Result |
|---|---|---|
| Does a directed model beat a pooled external signal? | 10–14 · 4,013,403 execution marks | +0.001138 nats/mark, 3 of 5 dates. The conditional interval spans zero. |
| Does NB2 beat Poisson with directed means fixed? | 12–14 · 1,983,970 marks | Loss falls from 1.605500 to 0.767097. NB2 wins each day. |
| Should both Apple sides share one shock? | 12–14 · 428,491 marks | A mixture with 9.86% weight on a shared shock improves on independence by 0.24%. Exploratory. |

The first comparison was primary. Microsoft supplies 92.5% of the **net** five-day gain. Removing its target scores while keeping all predictors reduces that gain to +0.000092 nats/mark. The later weeks test the pooled comparator again.

![Apple intervals with ten or more executions constitute 8.1% of bins and 64.4% of the improvement over Poisson.](results/v07/bursts.png)

The Apple figure groups intervals by observed execution count **after** scoring. It uses the Apple-only mean, with separate bid and ask shapes. The matched-dependence experiment fixes a common shape for both sides and changes only their joint law.

### Development sample

On March 6–7, NB2 lowered loss by 56.8% across 1.64 million visible execution marks. All four instruments improved on both dates. This [retrospective check](research/DEVELOPMENT_CHECK.md) reuses previously examined development dates. The 52.2% result above remains the estimate for the later validation window.

## Run the original checks

From the extracted repository root on macOS or Linux, with Python 3.10 or later (tested on 3.12), run

~~~sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m bisque.verify --output reproduced/summary.json
python -m bisque.development_check
python -m unittest discover -s tests -v
~~~

The verifier checks the frozen artifacts, reconciles symbol and daily totals, rebuilds the mean and distribution comparisons from likelihoods, and recalculates the Apple attribution. Tests include simulation recovery, timing, exact probability identities, checksum failure and changed score detection. [Archived summary](results/v07/summary.json) · [Test log](results/v07/tests.txt)

For the full local check, install the plotting extra and use a C++20 compiler. The [script](tools/check.sh) checks the release hashes, compiles the replay engine, exercises both simulations and runs the tests. Use a clean checkout because changes to tracked files invalidate the release checksums.

~~~sh
python -m pip install ".[plots]"
bash tools/check.sh
~~~

## Research map

| Component | Implementation and evidence |
|---|---|
| Feed replay | [Per-order C++ book](cpp/mbo_replay_v05.cpp) and [separate signed-depth audit](bisque/mbo_cross_audit.py) |
| Stable 360-parameter mean | [Constrained fit](bisque/cross_hawkes.py) and [development check](results/v05/REPORT.md) |
| Chronological validation | [Protocol](research/PROTOCOL_V06.md), [daily results](results/v06/REPORT.md) and [exact likelihood](bisque/cross_distribution.py) |
| Matched marginals | [Mixture fit](bisque/matched.py), [estimates](results/v07/matched.json) and [synthetic control tests](tests/test_v07.py) |
| Earlier studies | [AAPL quoting and abstention](results/v04/REPORT.md), [multiscale counts](results/v03/REPORT.md), [historical forecasting](results/v02/historical/REPORT.md) and [simulator](results/REPORT.md) |
| References | [Earlier work](research/PRIOR_WORK.md), [literature and data definitions](research/METHODS_V06.md#references) |
