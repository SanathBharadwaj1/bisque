# Bisque 0.2 — empirical microstructure methods

## Scope and data

The primary experiment uses five user-supplied LOBSTER depth-5 samples for
AAPL, AMZN, GOOG, INTC and MSFT on 2012-06-21, 09:30–16:00 US Eastern. Each
row pairs an event with its **post-event** displayed book state. The feed is
filtered to the requested depth; "20 events" is not 20 trades or a fixed time
interval. Price integers use 10,000 units per dollar. The resting side sign
is +1 for bid, −1 for ask; execution aggression has the opposite sign.
The archive file names, accompanying format documentation, row counts,
timestamps and SHA-256 hashes are recorded. They match the documented LOBSTER
file format; publisher-side hashes were not independently available. The
additional depth variants are deliberately not treated as independent data.
SPY's deep sample covers a different one-hour interval; it is excluded.
The input contains no type-7 halt messages in the five evaluated archives.

Only aggregate outputs are included. Obtain and use the datasets under the
publisher's terms rather than redistributing the order book or event records.

## Causal features and labels

Let bid and ask be b_t and a_t, and displayed top quantities B_t,A_t.

- Midpoint m_t=(a_t+b_t)/2.
- Queue imbalance I_t=(B_t−A_t)/(B_t+A_t).
- Weighted midpoint w_t=(a_t B_t+b_t A_t)/(B_t+A_t).
  The feature is 10^4(w_t−m_t)/m_t, in basis points. This simple proxy is
  not Stoikov's fully calibrated microprice estimator.
- Multi-level imbalance: total displayed bid minus ask shares divided by
  their sum; log displayed depth and relative spread are also included.
- Cont–Kukanov–Stoikov order-flow imbalance:
  e_t = 1[b_t ≥ b_{t−1}] B_t − 1[b_t ≤ b_{t−1}] B_{t−1}
        − 1[a_t ≤ a_{t−1}] A_t + 1[a_t ≥ a_{t−1}] A_{t−1}.
  Normalize e_t and its trailing 10/50-event sums by present top-quote depth.
- Signed visible executions over 10 events, normalized by top depth.
- Lagged midpoint returns over 10/50 events, in present spread units.
- Log(1 + preceding 10-event elapsed milliseconds).

The target y_t=sign(m_{t+20}−m_t)+1 takes values 0,1,2 (down, flat, up).
Decision t can see the current event but never t+1. The split excludes any
50-event lookback or 20-event forward label that intersects an invalid book
state. Features at the beginning of a split may use earlier observed data,
while prior split labels cannot overlap the later split. Forecasting at an
observed post-event snapshot is not a promise of reacting before that event.

## Multinomial estimation

Fit a three-class softmax, p_k(x)=exp(c_k+x'β_k)/sum_j exp(c_j+x'β_j).
Minimize the mean negative log likelihood plus (λ/2)||β||²_F; intercepts
are unpenalized. For augmented design X and one-hot Y, the data gradient
is X'(P−Y)/n; add λβ to non-intercept terms. L-BFGS solves the smooth
regularized objective; tests compare analytic and finite-difference gradients.
Standardization is fitted only on the fit subset. Choose λ by validation
log loss using {0.001, 0.01, 0.1, 1}, then refit the chosen model and its
scaler on training+validation. The test set is never used to choose λ.
Report multiclass Brier, accuracy, ordinal probability MSE and log loss.

Primary: fit pooled models across assets with each asset split at its own
60% and 80% event counts. Because the clocks differ this is a within-session
event-time comparison, not a common real-time deployable model evaluation.
The prior and two-feature imbalance benchmark are deliberately minimal.
After observing the primary result, run **exploratory** stronger controls:
stock-local priors and models, a pooled contemporaneous book-state-only model
(no flow or return history), and a common-clock INTC transfer holdout
trained and tuned on four other instruments. These stress tests are not an
independent preregistered replication. The symbol was selected for size and
different price/tick characteristics, not as a separate hidden dataset.

## Inference

The paired loss difference per event is d_t=−log p_full(y_t)+log p_base(y_t).
Resample nonoverlapping blocks of 200 consecutive usable examples separately
within each session; aggregate by the number of observations in resampled
blocks. Report the 2.5/97.5 percentiles over 1,000 draws. This preserves some
local dependence, but only one calendar day is present; simultaneous and
longer-range cross-asset dependence is not captured. Intervals quantify
conditional variability, not population-level economic certainty.

## Competing intensities

Using the preceding state (imbalance bins below −0.25, middle, above +0.25),
classify the next event as bid/ask add, cancel, visible execution, or other.
For exposure E_s in seconds and marked counts N_{s,k}, use
λ̂_{s,k}=(N_{s,k}+τ λ̂_{pool,k})/(E_s+τ) with τ=0.5 seconds.
For an interval of length Δt with mark k, the working log likelihood is
log λ_{s,k}−Δt sum_j λ_{s,j}. Tied timestamps remain in file order and can
yield zero time exposure; this is a diagnostic approximation rather than a
continuous-time point process fit that explains simultaneous arrivals.
The likelihood is not a trading objective. Compare state-conditioned and
pooled estimates on the last 20% separately for each instrument.

## Shadow replay

A shadow quote at the observed best bid/ask is activated after a specified
latency, using the last observed book state at activation. Place it behind
all displayed shares at that price. Cancel credit mode subtracts cancellations
from ahead quantity, while the conservative mode grants none. A visible
execution strictly larger than accumulated remaining ahead quantity fills a
one-share shadow order. At equal quantity, only the ahead queue was consumed.
The model excludes hidden executions from simulated fills. It censors
unobservable price levels, stale activation, crossed books and the session end.
Hold for 100 ms, including an additional latency for the cancel to take effect.
Use independent hypothetical orders, not an inventory or cash ledger;
cohorts may overlap. Fill fractions count **all** attempts, including censored
ones. Observable filled-order markout = side*(mid_{fill+20}−quote)/quote*10^4.
This is neither net P&L nor a bound on actual execution probabilities:
queue position, market impact, cancel attribution, opportunity cost, fees,
rebates and inventory control are not identifiable from this shadow method.

## References

- LOBSTER, [data samples](https://php.lobsterdata.com/info/DataSamples.php) and
  [output schema](https://php.lobsterdata.com/info/DataStructure.php).
- Cont, Kukanov and Stoikov, *The Price Impact of Order Book Events*,
  Journal of Financial Econometrics (2014),
  [doi:10.1093/jjfinec/nbt003](https://doi.org/10.1093/jjfinec/nbt003).
- Stoikov, *The Micro-Price: A High-Frequency Estimator of Future Prices*,
  [SSRN working paper](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2970694).
- See METHODS.md and PROTOCOL.md for the separate synthetic stochastic
  control and distributionally robust dynamic programming study in v0.1.
