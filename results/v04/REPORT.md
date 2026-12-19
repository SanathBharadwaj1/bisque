# Bisque | Full-depth microstructure forecasting and decision research

**Version 0.4.0 — 18 December 2026**

## Abstract

Can a stable, seven-mark, multiscale Hawkes count model forecast the modern
Nasdaq AAPL order stream, and does the signal improve a passive
market-making decision? We reconstruct 37,807,689 normalized MBO records
over ten February 2025 sessions in C++20. We fit and freeze all primary
models and quoting policies on five earlier sessions before opening five
later sessions. Over 14,192,427 scored holdout marks, the full model
improves event-weighted predictive log score by 0.017760 nats/mark over
dynamic shared activity and 0.003839 over independent multiscale
excitation; the gains are positive on each date. However, all fitted
finite-horizon quoting policies starting flat choose abstention, and
unconditional shadow quoting has negative modeled utility. The signal's
predictive value is supported in this dataset, not its profitability or
generalization to other instruments.

## Data and validation

| Partition | Dates | Source records | Regular-session marks | Decision steps |
|---|---|---:|---:|---:|
| Fit and validation | Feb 3–7 | 21,619,244 | 19,809,441 | 228,000 |
| Locked holdout | Feb 10–14 | 16,188,445 | 14,560,451 | 228,000 |
| Combined | | 37,807,689 | 34,369,892 | 456,000 |

Training: Feb 3–5; validation: Feb 6–7; refit on Feb 3–7. All model
and policy hashes were recorded before decoding the later data members.
The archives contain weekend files, explicitly excluded. The normalized
record count is not the number of trades. Forecasts use regular trading
hours and exclude 60 seconds at each open for burn-in; the decision window
is 09:35–15:55 New York time.

Integrity: all ten input member hashes matched the supplied manifests,
44 full internal depth reconciliation checks and 30/30 independent
checkpoint comparisons passed. All 456,000 decision-grid boundaries
were valid, with continuous within-day grid states. No completed
regular-session group had an invalid/crossed displayed book; unknown
order mutations, unmatched visible fill decrements, and unrecoverable
feed gaps are fail-closed. The audit is a separate calculation on the
same data, not corroboration from another feed. Replaying Feb 6
reproduced diagnostics, counts and grid bytes exactly.

**Important quality flags:** 12,905 source records carried a bad clock
flag; no receive-clock timestamp clamps were performed. 2,865 shadow
quote priority mismatches were censored. These counts span all dates and
latency scenarios; the latter are not 2,865 actual exchange errors.
Timestamp-quality sensitivity remains untested, and the flag count is
not a guarantee of reliable sub-millisecond timing.

## Forecasting | frozen primary study

The full four-kernel model (203 parameters) is estimated by constrained
conditional Poisson likelihood at 100 ms resolution. The best single
kernel on validation was 2 seconds; the four multiscale decays were
fixed at 0.02, 0.2, 2 and 30 seconds. The full estimated branching
spectral radius is 0.903612, under the subcriticality restriction.

| Benchmark | Full-model score gain (nats/mark) | Minimum daily gain | Positive days |
|---|---:|---:|---:|
| Stationary Poisson | 0.295242 | 0.265514 | 5/5 |
| Single-scale mutual excitation | 0.056875 | 0.049055 | 5/5 |
| Multiscale shared activity (primary) | 0.017760 | 0.014283 | 5/5 |
| Independent multiscale excitation | 0.003839 | 0.002740 | 5/5 |

![Forecast comparisons](figures/forecast.png)

The independent model provides the most stringent comparison. The
small positive incremental score should not be described as financial
returns. The full model overpredicts aggregate counts by 3.29–5.20%
across test days; one-second Pearson residual SD ranges from 7.77 to
8.72, far above the unit scale of a calibrated working count model.
Its lag-one residual correlation ranges from -0.0354 to 0.0076.
Low serial correlation is not evidence of complete calibration.
The strong contemporary replication supports directional convergence of
the research question, but the older depth-filtered 10 ms v0.3 study
does not share the same observation distribution or scoring resolution.

## Control | frozen primary study

Primary setting: 5 ms activation/cancel latency, 0.05 cent/share fee,
250 ms quote TTL, inventory cap four shares, 0.01 cent-unit inventory
penalty per squared share per half-second; assumed terminal liquidation
at half-spread plus fee. Each of 1,900 held-out one-minute episodes
starts flat. P&L figures are summed nominal cent units, **not actual
trades or dollars earned**.

| Policy | Proxy fills | Total shadow P&L (cent units) | Mean utility / episode |
|---|---:|---:|---:|
| Abstain | 0 | 0 | 0 |
| Symmetric | 4,159 | -3,349.6 | -3.306821 |
| Inventory skew | 3,018 | -2,112.2 | -1.668284 |
| Pooled DP | 0 | 0 | 0 |
| Book DP | 0 | 0 | 0 |
| Raw-flow DP | 0 | 0 | 0 |
| Hawkes DP | 0 | 0 | 0 |

The prespecified incremental utility contrast Hawkes vs raw flow is
exactly zero. The policies remain abstinent under all fixed-policy
latency/fee stress scenarios. Symmetric and inventory-skew policies remain
negative even with zero assumed fees. Zero increments reflect no actions,
not a robust positive strategy. The raw-flow state terciles coincide at
zero (12/18 states occupied in pretest), a limitation of the original
discretization. A more complex optimizer is not warranted by the data
under the specified assumed decision model.

## Exploratory single-side mandate (post-primary; reused dates)

Force exactly one quote each step, 228,000 quotes per policy, same
inventory constraints and base assumptions. Raw flow uses fixed
negative/zero/positive bins. No new independent validation is claimed.

| Policy | Proxy fills | Total shadow P&L (cent units) | Mean utility / episode |
|---|---:|---:|---:|
| Pooled DP | 1,732 | -1,784.7 | -1.179553 |
| Book DP | 1,718 | -1,840.2 | -1.219358 |
| Raw-flow DP | 1,692 | -1,230.4 | -0.912221 |
| Hawkes DP | 1,788 | -1,366.3 | -1.002268 |
| Forced inventory skew | 1,971 | -1,045.1 | -0.914605 |

Hawkes minus raw flow is -0.090047 utility units/episode (conditional
5-episode block interval -0.3610 to +0.2053); Hawkes beats raw flow
on two of five dates. All five forced policies are negative at the
base setting. In every date-side cell of the separate shadow-fill
markout calculation, adverse midpoint movement exceeds captured
half-spread before the scenario fee. Thus forecasts of event activity
are not synonymous with favorable execution conditioning.

![Policy utility](figures/control.png)

## Limitations and next experiment

One symbol, ten closely spaced days, five genuinely held-out dates;
millions of dependent records are not millions of independent
replications. The shadow order never entered the actual queue; liquidity,
hidden orders, order-type-dependent priority, order sizes, actual fees,
latency, market impact and liquidation are simplified. Reported
outcomes are diagnostics under stated assumptions, not a live-execution
or causal simulation. Estimated transition distributions are stationary
and discretized; the forecast feature on pretest is in-sample.
Censored opportunities can produce model-dependent selection.
The mandatory experiment reused the holdout after seeing primary results.

The next useful independent experiment is to preregister new dates and
additional symbols (e.g. MSFT, NVDA, SPY), timestamp-flag sensitivity and
a better calibrated count model. Freeze the new protocol before seeing
those files; retain the current negative economic finding. More data
should buy independent evidence, not an artificially better backtest.
