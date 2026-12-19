# Bisque · Forecasting bursts in Nasdaq order flow

**Sanath Bharadwaj** · Market microstructure research · Python and C++20 · December 2026

[Read the paper](paper/Bisque-Thesis.pdf) · [Reproduction audit](research/AUDIT_V07.md) · [Model equations](research/METHODS_V06.md) · [Apple experiment](research/EXTENSION_V07.md)

How many visible executions will hit the bid and ask in the next half second? Bisque tests whether the answer improves more by tracking *which* instruments were active or by allowing a forecast to assign more probability to both quiet periods and sudden bursts.

**The distribution mattered more on these dates.** Across Apple, Microsoft, Nvidia and QQQ, changing the count law from Poisson to negative binomial (NB2) cut joint log loss by **52.2%** at identical expected counts. With NB2, replacing pooled outside activity with separate source weights saved **0.019%** on the same three dates. The study measures predictive probabilities. No trading return was established.

## The strongest comparison

| Question | Sample, March 2025 | Result |
|---|---|---|
| Does a directed model beat a pooled external signal? | 10–14 · 4,013,403 execution marks | +0.001138 nats/mark, 3 of 5 dates. The conditional interval spans zero. |
| Does NB2 beat Poisson with directed means fixed? | 12–14 · 1,983,970 marks | Loss falls from 1.605500 to 0.767097. NB2 wins each day. |
| Should both Apple sides share one shock? | 12–14 · 428,491 marks | A mixture with 9.86% weight on a shared shock improves on independence by 0.24%. Exploratory. |

The first comparison was primary. Microsoft supplies 92.5% of the **net** five-day gain. Removing its target scores while keeping all predictors reduces that gain to +0.000092 nats/mark. These checks argue for testing the simpler pooled forecast again on separate weeks.

![Apple intervals with ten or more executions constitute 8.1% of bins and 64.4% of the improvement over Poisson.](results/v07/bursts.png)

The Apple figure groups intervals by observed execution count **after** scoring. It uses the Apple-only mean, with separate bid and ask shapes. The matched-dependence experiment fixes a common shape for both sides and changes only their joint law.

## A second check on earlier dates

On March 6–7, NB2 lowered loss by 56.8% across 1.64 million visible execution marks. All four instruments improved on both dates. This [retrospective check](research/DEVELOPMENT_CHECK.md) reuses previously examined development dates. The 52.2% result above remains the estimate for the later validation window.

## Check the numbers without market data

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

## What was reproduced

The v0.4–v0.6 archive covers **710,370,053 normalized messages**, 50 instrument-days and 20 calendar dates on one venue. Messages include order adds, cancels and execution annotations. The current audit replayed **431,970,547 records** across 35 instrument-days and repeated 55 top-of-book checks. The refitted March model matched the frozen artifact byte for byte with two BLAS threads.

Only Apple had complete validation inputs available for this audit. Four-instrument headline estimates were recalculated from the included daily tables. Recomputing those scores and intervals directly from the feed still requires complete MSFT, NVDA and QQQ data for March 10–14. [Licensed-data workflow](research/AUDIT_V07.md#replay-the-validation-week) · [Daily receipt](results/v07/replay_receipt.json)

## Research map

| Component | Implementation and evidence |
|---|---|
| Feed replay | [Per-order C++ book](cpp/mbo_replay_v05.cpp) and [separate signed-depth audit](bisque/mbo_cross_audit.py) |
| Stable 360-parameter mean | [Constrained fit](bisque/cross_hawkes.py) and [development check](results/v05/REPORT.md) |
| Chronological validation | [Protocol](research/PROTOCOL_V06.md), [daily results](results/v06/REPORT.md) and [exact likelihood](bisque/cross_distribution.py) |
| Matched marginals | [Mixture fit](bisque/matched.py), [estimates](results/v07/matched.json) and [synthetic control tests](tests/test_v07.py) |
| Earlier studies | [AAPL quoting and abstention](results/v04/REPORT.md), [multiscale counts](results/v03/REPORT.md), [historical forecasting](results/v02/historical/REPORT.md) and [simulator](results/REPORT.md) |
| References | [Earlier work](research/PRIOR_WORK.md), [literature and data definitions](research/METHODS_V06.md#references) |

This is an independent, unreviewed working paper. AI tools assisted with code, analysis and drafting. The proposed April and June checks have no reported results. Raw feeds and event-level market derivatives are excluded. Readers need their own authorized data for feed-level replication.
