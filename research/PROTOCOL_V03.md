# v0.3 — multivariate order-flow intensity research protocol

Locked before fitting any v0.3 historical models. The v0.2 results are already
known and are retained unchanged. This is a new model of *event arrival and
mark counts*, not a price-direction model or an executable trading strategy.

## Questions
1. Does a causal self-exciting count model improve held-out predictive
   likelihood over a stationary marked Poisson process and a dynamic
   common-activity model?
2. Does cross-excitation add predictive value beyond independent
   self-excitation and common activity?
3. Are fitted parameters stable, identifiable enough to recover on known
   synthetic processes, and free from obvious residual misspecification?

## Data, timing and predeclared design
- Same five full-session depth-5 LOBSTER archives as v0.2: one day,
  2012-06-21, AAPL, AMZN, GOOG, INTC, MSFT. No duplicate depth variants.
- Marks: add bid/ask, cancel bid/ask (types 2/3), visible execute bid/ask,
  other (includes hidden execution). Resting side, not aggressor.
- Fixed 10 ms bins from 09:30 Eastern until 16:00; all event counts,
  including simultaneous timestamps and correctly represented empty bins.
  No within-bin event sees another event from that same bin.
- Chronological common-clock 60% train (09:30–13:24), 20% validation
  (13:24–14:42), 20% test (14:42–16:00). Fit separate models per symbol.
  Test forecasts are one-bin-ahead and may condition on observed prior
  test-bin counts. Never refit or tune on test data.
- Exact conditional Poisson *discrete-time* likelihood, not the exact
  likelihood of coarsened continuous-time Hawkes observations.
- Geometric kernels, fixed validation decay grid (20, 100, 500, 2000 ms).
  Each model chooses its decay by validation log likelihood, refits on
  train+validation, and is scored on test.
- Models: constant independent marked Poisson, shared dynamic activity
  (univariate self-exciting total count allocated with training mark
  proportions), independent diagonal self-excitation, and full seven-mark
  mutual excitation. Shared activity is a genuine dynamic baseline.
- Nonnegative excitation, positive base intensity. Full/diagonal row-sum
  cap 0.995 provides a sufficient stability constraint; scalar activity
  cap 0.995. Report actual spectral radius and constraint activity. This
  constraint limits model flexibility; no causal mechanism is inferred.
- Primary contrast: full vs diagonal, paired held-out log score per event.
  Secondary: full vs common activity and stationary Poisson.
  Report both event-weighted and per-symbol effects, and mark-count
  calibration, observed/predicted count ratios, one-second residual
  autocorrelation. Resample aligned 60-second blocks jointly across
  symbols (1000 draws), preserving some common-day dependence; interval is
  conditional on this day and not a population-level confidence interval.
- Secondary fixed sensitivity: AAPL 50 ms and 1 ms bins, same time cuts
  and decay grid. Treat as bin-resolution sensitivity, not independent
  evidence. If the 1 ms computation is impractical, disclose omission.
- Synthetic continuous-time check: exact exponential likelihood and
  integrated compensator on independently generated 3-mark branching
  processes with known positive excitation and decay. Fit at known decay
  to isolate recovery of baseline and excitation; check held-out score
  and parameter error. Separately simulate discretized count process
  with its known conditional distribution and recover parameters.
  Report seeds, truth, estimates and errors, no guarantee across all models.
- No raw data or event-level historical predictions included in release.
- No claim of alpha, live fills, stationarity over actual markets, or
  cross-day generalization. A single-day likelihood gain can be caused
  by volatility/activity regime changes rather than structural excitation.
