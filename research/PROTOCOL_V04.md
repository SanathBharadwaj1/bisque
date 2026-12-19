# v0.4 — modern external market-order-book replication and decision research

Prespecified before opening the 2025 holdout archive data members. The user
provided two Databento XNAS.ITCH AAPL MBO batches, dates 2025-02-03 through
02-07 and 02-10 through 02-14. The public LOBSTER 2012 experiments motivated
this study but are NOT combined with the modern full-depth records. Weekend
files are excluded by date; no symbol/day duplication.

## Frozen partitions
- 03–05 February: fit models and empirical decision kernel.
- 06–07 February: validation; only allowed to select decay / policy model
  where specified. No test-driven adjustment.
- 10–14 February: locked later-day holdout. No refitting inside test.
- Full-session replay from the first midnight/premarket clear through
  close; use 09:30–16:00 New York for count forecasting. February EST
  corresponds to 14:30–21:00 UTC. Decision grids 09:35–15:55, 500 ms.
  Receive-clock bins ordered by feed sequence. A boundary observes only
  completed records strictly before it. Ties follow original record order.
- Require MBO full-order semantics and a completed-event boundary. For
  Nasdaq a visible execution normalizes to T/F/C (or F/C); only C reduces
  the displayed book and counts as execution, with F identifying it.
  A standalone T is other; C/A replacement counts cancel and add.
  Book clear initializes replay, not a mark. Any unknown order mutation,
  unmatched F/C, unrecoverable data gap or regular-session reset fails
  integrity checks. Track clamped receive times and bad clock flags;
  fail for serious corruption and report all adjustments.

## Forecasting primary
Seven marks as in v0.3, full depth; 100 ms fixed bins for modern data
(counts retained at 10 ms for future sensitivity). The full conditional
Poisson geometric Hawkes count likelihood includes empty bins.
Fixed models: stationary Poisson; single-kernel mutual excitation with
decay selected by Feb 6–7 from (0.1, 0.5, 2, 30) seconds; multiscale
shared-activity and diagonal; full multiscale (0.02, 0.2, 2, 30 s fixed).
Rate-weighted sufficient stability restriction as in v0.3. Refit all
model parameters on 03–07 after selecting single decay, then freeze.
Each new session starts with premarket history deliberately not used
in likelihood (initial regular-session history=zero); discard first 60 s
from fitting/scoring to limit startup artifacts; history carries forward
within regular session. Primary test: full multiscale vs dynamic
multiscale activity; also compare all other models. Report per-day and
event-weighted log-score differences, residual calibration and rho.
Five independent dates, one stock; describe daily variation, do not claim
statistically certain generalization from five days. No within-test tuning.

## Shadow order and decision study
- One-share hypothetical passive quotes at current displayed best bid/ask.
  Separate quote scenarios at activation/cancel latency 0, 5 and 25 ms.
  TTL 250 ms from activation plus cancellation latency. No order spans
  the next 500 ms decision time. Activation requires same best price,
  valid book; put our order after all currently existing orders.
- Maintain exact initial queue-ahead by order IDs and insertion serial.
  Any cancellation or visible execution of an initially ahead order
  reduces ahead by removed size. A visible execution against a later
  same-price order with ahead=0 is treated as a shadow fill. Trade-only
  and hidden records cannot fill. Missing/crossed price level, invalid
  book, clear, stale activation and unresolved conditions censor, not
  filled. A hypothetical quote changes the actual book; this is a
  conservative shadow rule, not a true counterfactual matching engine,
  live orders, or a profit claim. Cannot model routing, odd-lot priority,
  market impact or hidden order priority. No optimistic queue credit.
- Each decision action is no quote, bid, ask, or both; inventory
  bound ±4 shares. Use same independently simulated shadow outcomes
  across policies. Temporal decision grid is disjoint.
- Mark-to-market reward in nominal 1-cent units, net of scenario
  0.05 cent per share fee (=0.05 tick); inventory risk penalty 0.01
  tick*q_next^2 per half-second. Terminal flatten each 60-second
  episode using observed terminal half-spread + fee as assumed
  liquidation cost. No claim actual liquidation at BBO.
- Fit conditional empirical transition/outcome distributions with
  25 pseudo-counts from pooled training distributions. Compare
  abstain, unconditional symmetric quotes, simple inventory skew,
  pooled finite-horizon DP, book-only DP (OBI terciles + spread
  median), book+past-1s visible-execution imbalance DP, and
  book+multiscale-Hawkes visible-execution intensity imbalance DP.
  The latter two use the same state cardinality and pretest quantile
  bins. Primary contrast Hawkes vs book+raw-flow DP, policies fixed
  independent of test. Fit state bins and transition kernel on 03–07;
  no hyperparameter selection on test. Hawkes forecast fitted only
  on pretest; its outputs historically in pretest are in-sample
  fitted features, not an out-of-sample signal estimate.
- Evaluate each daily sequence and paired episodes on 10–14.
  Compare observed hypothetical shadow reward, penalized utility,
  inventory risk, shadow fills and time in market. Test alternative
  fee (0, 0.30 tick) and latency (0, 25 ms) as fixed-policy stress
  tests, not separately fitted policies. Descriptive daily variation
  and paired episode bootstrap stratified by day (conditional only).
  Full count model and DP may improve statistical score without
  improving economic utility. Report negative results.
- If data are corrupted or missing, do not silently repair or cherry-pick;
  disclose and stop or quarantine according to the integrity rules.
- Do not distribute raw data, per-event or per-decision market derivatives.
  Only aggregate metrics, parameter estimates, input hashes, source,
  diagnostic counts and research reports in release.

### Pre-holdout implementation clarifications
- A normalized completed-event batch can span several native sequence
  numbers at the same receive timestamp. All its records are processed
  atomically before any later observation; sequence changes with a pending
  F/C pair are rejected. A regular grid invalid at either endpoint causes
  the decision study to fail closed, rather than selecting favorable episodes.
- The paired episode descriptive bootstrap resamples contiguous groups of
  five one-minute episodes within each day, preserving some serial
  dependence. Test-day counts and per-day differences are the main evidence.
