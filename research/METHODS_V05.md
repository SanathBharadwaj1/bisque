# Cross-instrument multiscale conditional count modeling

## Scope
The four instruments are observed at **one venue**, Nasdaq TotalView-ITCH.
AAPL, MSFT, NVDA and QQQ have separate books and separate order-ID spaces.
The study tests whether past execution-arrival activity in other instruments
improves conditional forecasts after accounting for own activity and time of
day; it does not identify causal information transmission, predict return,
or establish an executable trading edge.

## Replay and time alignment
The new C++ executable reuses the v0.4 normalized order mutation and
completed-event logic. Each daily file is independently streamed and
manifest-verified; split archives are read through a seekable virtual
concatenation without duplicating multi-GB files. UTC session boundaries
are derived from America/New_York using the IANA time-zone database,
so 09:30 is 14:30 UTC in EST and 13:30 UTC in EDT. No record is reordered
between instruments; counts are binned onto common wall-clock boundaries.
The 100 ms source grid aggregates exactly into the 500 ms model grid.
The independent signed-price-level audit checks the 09:35 best prices
and displayed quantities using a separate pandas algorithm.

## Model
Let Y_t be the vector of 8 visible resting-side execution counts (two
per instrument). For a decay tau, a=exp(-Delta/tau), Delta=0.5 seconds:

    H[k,t] = a[k] H[k,t-1] + (1-a[k]) Y[t-1].

The mean for mark i is

    lambda[i,t] = r[i] { beta[i,g(t)] + sum(k,j) theta[k,i,j] H[k,t,j]/r[j] }

where r is estimated mean count on training data, g(t) is the 13-level
half-hour time-of-day regime, beta is positive, and theta nonnegative.
The dynamic models use four predetermined decay scales: 0.5, 2, 10,
60 seconds. Every history starts at zero each session and is strictly
predictable from the previous bin. First 120 seconds are excluded from
fitting and scoring (not history). Empty bins remain part of the likelihood.

The working likelihood is Poisson, with log score

    sum(i,t) [ Y[i,t] log(lambda[i,t]) - lambda[i,t] - log(Y[i,t]!) ].

Minimize negative log likelihood normalized by the target's total counts,
plus 0.001/2 times squared fitted rate-scaled dynamic coefficients,
subject to positive baseline, nonnegative weights and aggregate
row mass <= 0.98. The external-pool fit uses tied normalized coefficients,
so the ridge penalty is on its reduced coefficient vector rather than
the expanded vector. The regularization is a fixed development choice,
not evidence that optimal penalties generalize. Gradients are analytic;
an objective finite-difference test checks them.

Let A[k,i,j]=r[i] theta[k,i,j]/r[j]. The aggregate excitation matrix
B=sum_k A[k] has B r <= .98 r. A positive diagonal similarity transform
therefore bounds the spectral radius by .98. Interpret this as a
subcriticality restriction on the linear count dynamics, not a guarantee
that real event streams obey the model.

## Nested comparisons
- Seasonal Poisson: 104 half-hour means, no event history.
- Own: 104 means, 64 within-instrument excitation coefficients.
- Pooled external: 104 means, 96 dynamic coefficients (each external
  kernel feature is an equal-weight normalized external-mark mean).
- Directed cross: 104 means, 256 dynamic coefficients (360 fitted values).
The directed model is compared against pooled external activity, not
merely a stationary baseline. Estimated cross weights are predictive
associations conditioned on the model; correlated common shocks,
omitted state, nontrading effects and timestamp quality can confound them.

## Partitions and reporting
Fit March 3–5; check March 6–7, within the development block.
The March 10–14 validation, April 7–11 stress and June 2–6 later-date
holdout were not supplied or analyzed. Do not use development results
as the final evidentiary claim. Forecasts are conditional arrival counts,
not directional price forecasts. Per-execution log score is all-bin
log likelihood divided by scored visible execution marks; proper score
differences use identical observations. Pearson residual dispersion
is an additional model-misspecification check. Generalization is evaluated
by dates and instruments rather than treating messages as independent.
