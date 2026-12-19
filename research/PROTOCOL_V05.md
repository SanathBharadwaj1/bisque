# v0.5: synchronized cross-instrument development protocol

Frozen design for March 3–7, 2025, before decoding March records.
These five dates are **development only**. The previously planned,
unseen March 10–14 validation and April 7–11 / June 2–6 final
holdouts must be acquired separately. Do not represent any March 3–7
results as independent final validation.

- Authorized XNAS.ITCH, MBO, AAPL/MSFT/NVDA/QQQ, single-symbol daily
  source members; confirm dataset, schema, encoding, symbol and digest.
  Exclude weekends. Preserve per-instrument books (no merged order ID
  namespace). Use receive-clock UTC and exchange-local regular session
  (09:30–16:00 America/New_York), including daylight-saving offsets.
- Reuse v0.4's conservative completed-event and visible execution
  semantics. Record diagnostic flags, resets, crossed groups, and
  FIFO shadow mismatches; do not silently repair anomalies.
  Emit 100 ms mark counts, on the same absolute grid, and the 500 ms
  shadow grid locally; no raw/derived records in redistributed archive.
- Primary modeling target: counts of visible executions against resting
  bids and asks per instrument (8 marks in fixed AAPL,MSFT,NVDA,QQQ
  order). Positive coefficient means predictive excitation, not causal
  influence or directional return. Use 500 ms bins, fixed half-hour
  time-of-day baselines, geometric kernel decays 0.5, 2, 10, 60 seconds;
  all predictors strictly lagged. Session history restarts, scoring
  excludes first 120 seconds. Fit March 3–5; evaluate March 6–7 as
  a development sanity check (not untouched final holdout).
- Compare seasonal Poisson; 2-mark within-instrument multiscale
  excitation; within-instrument plus pooled external instrument activity
  (separate external rates normalized by training per-mark mean);
  full directed cross-instrument multiscale excitation. Training
  rate-scaled stability cap 0.98; ridge 0.001 on normalized branching
  weights, fixed for all dynamic fits. External activity ties
  coefficients across external marks in normalized units. No test
  parameter selection. Score all bins including empty ones; compare
  per-date, per-instrument log score and calibration. Include explicit
  seasonal baseline rather than rewarding common intraday seasonality.
- Later validation will select model hyperparameters using March 10–14
  only; final protocol and fit must freeze before accessing April/June.
  No simulated profit claims. Fixed-clock co-movement alone is not
  causation; common information, receive timing and correlated assets
  remain confounds. This is a development milestone, not a completed
  paper or an investment recommendation.
