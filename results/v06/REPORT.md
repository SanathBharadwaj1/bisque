# Bisque | Beyond activity prediction: uncertainty and cross-asset timing
**v0.6 | independent research technical note, not peer reviewed**

## Data and controls

March 10–14, 2025: 20 instrument-days, 319,555,962 normalized source
records, 299,335,625 regular-session marks. Each source member matched
its provider SHA-256. 20/20 independent 09:35 book-top reconstructions,
392 internal level checks, zero crossed/invalid completed regular-session
groups, zero timestamp clamps. Bad clock flags: 113,455; shadow queue
priority mismatches: 15,034 (censored, not real exchange errors).
Daylight-saving transition handled by exchange-local clock.

Together with v0.5 (353,006,402) and v0.4 (37,807,689), 710,370,053
normalized records and 50 instrument-days were replayed across separate
studies on one venue. 70 independently checked top-of-book checkpoints
across all three releases. Counts are not executed trades or independent
observations. No raw or per-event data distributed.

## 1. Chronological replication of frozen v0.5 means

The v0.5 360-parameter model was fitted March 3–5 with development check
March 6–7; its identical SHA-256 was verified before decoding validation.
March 10–14 scores contain 4,013,403 visible execution marks.

| Benchmark | Gain in nats/mark | Conditional 5-min 95% interval | Dates won |
|---|---:|---:|---:|
| Seasonal Poisson | 0.182019 | [0.158945, 0.208030] | 5/5 |
| Own instrument | 0.003755 | [0.000521, 0.007646] | 5/5 |
| Pooled external | 0.001138 | [-0.001076, 0.004025] | 3/5 |

Cross-asset activity helps relative to own-instrument history. The
strongest incremental directed-versus-pooled timing contrast is small
and inconclusive. One- and 15-minute intervals give the same qualitative
conclusion. Under the timing ablation, live external histories beat
delayed external histories by 0.011881 (5 s), 0.015391 (30 s) and
0.015134 (120 s) nats/mark, each on 5/5 dates. These are diagnostic
associations, not causal order-flow transmission.

![Frozen mean and timing results](figures/frozen_and_timing.png)

## 2. Conditional predictive distributions

Estimate only Gamma shape(s) on March 10–11. Check the later three dates
(1,983,970 execution marks) with identical frozen cross means:

| Distribution | Negative joint log score (nats/mark) | Gain vs Poisson | Central 90% marginal coverage |
|---|---:|---:|---:|
| Poisson | 1.605500 | 0 | 83.70% |
| Independent NB2 | 0.767097 | 0.838403 | 95.88% |
| Per-instrument shared gamma | 0.926802 | 0.678698 | 95.22% |
| Market-wide shared gamma | 1.120068 | 0.485432 | 94.05% |

Independent NB2 reduces negative joint log score by 52.22% from
the Poisson working distribution. The paired 5-minute interval
for the gain is [0.798593, 0.878425] on these dates.
Randomized PIT decile L1 discrepancy falls from 0.5548 to 0.0938
(average of daily discrepancies); the NB2 interval is wider
(8.11 vs 3.64 counts) and has conservative overcoverage. Coverage
alone is not a proper scoring rule; the joint log likelihood is.
Relative residual second-moment Frobenius error remains about
0.809 for cross NB2, versus 0.985 for Poisson. The shared Gamma
factor families improve upon Poisson but lose to independent
NB2. The assumption that a single multiplicative shock explains
all conditional residual dependence is too restrictive here.
The small independent-NB2 improvement of cross vs pooled external
is +0.000146 nats/mark; precision should not be exaggerated.

![Predictive distributions and PIT](figures/distribution_and_pit.png)

## 3. Additional midpoint direction diagnostic

Exploratory model extension; fit and scale March 10–11, check March
12–14. 547,080 valid 500 ms decision labels. Directed cross classifier
uses book and historical own-flow features, plus frozen cross
intensity forecasts. Three-class log loss declines from 1.057390
(book) to 1.018417 (directed cross), about 3.69% reduction. The
stronger equal-dimensional pooled external baseline is 1.018716;
difference 0.000300 nats/decision (conditional interval
[0.000168, 0.000433], 2/3 dates). Overall accuracy of the cross
classifier is 46.40%, slightly below pooled external's 46.44%.
Against own-flow baseline, log-loss gain is 0.002948 (3/3).
Log-loss improvement is not expected trading profit.

![Direction forecast results](figures/direction.png)

## 4. Interpretation and limitations

Count predictability, probability calibration and economic edge
are separate research questions. Most measured improvement comes
from replacing a misspecified count distribution, not from adding
high-dimensional directed excitation. The data favor a comparatively
simple independent NB2 predictive law, even though its residual
dependence remains misspecified. Calendar weeks are closely spaced,
only four related instruments from Nasdaq, timing flagged records
remain, and price forecasting does not establish executable edge.
The v0.4 hypothetical quoting policies chose abstention; that
negative result is preserved. Neither April 7–11 nor June 2–6 has
been acquired/seen. Model and evaluation choices should be frozen
before those final holdouts. This is not a peer-reviewed publication,
not production HFT software, and not investment advice.

Mathematical derivations and source references: research/METHODS_V06.md.
Protocol: research/PROTOCOL_V06.md and research/PRICE_DIRECTION_PROTOCOL_V06.md.
