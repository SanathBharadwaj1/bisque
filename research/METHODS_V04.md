# Mathematical and computational methods — v0.4

## 1. Observable information and book integrity

Data: Nasdaq TotalView-ITCH normalized to Databento market-by-order CSV for
AAPL, 2025-02-03–07 and 10–14. An order-ID map stores price, side, displayed
quantity and arrival serial; ordered price maps store total depth. A matched
F/C execution reduces the resting order exactly once through the cancel
record, while the F marker distinguishes an execution decrement from a
cancellation; trade records do not decrement the displayed book. Apply a
completed feed group before publishing its state. No regular-session reset
or unrecoverable feed gap is accepted. Receive timestamps, not exchange
timestamps, anchor the observation clock; group ties preserve feed order.
Integer fixed-point prices avoid accumulation errors in reconstructed depth.

Invariants: an active order has positive size, every decrement references an
existing order with sufficient quantity, level quantity equals the sum of
constituent active orders, and a valid displayed spread is positive. A
second algorithm uses signed per-order/per-price sums at fixed checkpoints,
independent of the C++ map implementation but not an independent feed.
The source files are hash-verified against their supplied manifests.

Provider normalization and flag references:
- https://databento.com/docs/datasets/xnas-itch
- https://databento.com/docs/conventions/common-fields-enums-types

## 2. Conditional count likelihood and stability

For seven marks (bid/ask add, bid/ask cancel, execution of bid/ask,
other), counts Y[t] in 100 ms bins obey a working conditional Poisson model.
Let a[k] = exp(-Delta/tau[k]), tau = (0.02,0.2,2,30) seconds,
and H[k,t] = a[k] H[k,t-1] + (1-a[k]) Y[t-1]. Thus H[k,t]
is measurable before bin t. The predicted bin counts are

    lambda[t] = mu + sum_k A[k] @ H[k,t].

The discrete kernel is normalized to unit mass, so the expected total
offspring matrix is B = sum_k A[k]. To ensure subcriticality, constrain
nonnegative entries with a positive rate-weighted row norm below one:
if w > 0 and B w <= c w with c < 1, diagonal similarity and the
maximum-row-sum norm imply spectral radius rho(B) <= c. See
METHODS_V03.md for the weighted constraint and optimizer details.
The full model has 7 + 4*7*7 = 203 parameters. Each candidate sees the
same bins, including empty bins. The log likelihood is

    sum_t sum_j [Y[t,j] log lambda[t,j] - lambda[t,j] - log(Y[t,j]!) ].

This is a conditional binned count model, not exact continuous-time
Hawkes maximum likelihood; events in a bin do not excite each other
within that bin. All daily histories restart; 60 s burn-in is excluded
from estimation and score, not from history. The single-decay model
selects tau solely on validation dates, then all models fit the five
pretest days. The held-out event-weighted log score is the total log
likelihood divided by the number of scored marks; differences are
computed against identical timestamps/marks. A one-second Pearson
residual uses the sum of binwise predicted and observed counts; serial
correlation and standard deviation check calibration, not just ranking.

## 3. Queue shadow: identifiable conservative proxy

At each 500 ms boundary, consider a one-share resting bid/ask at the
currently displayed best. When activation occurs after scenario latency,
require the same price to remain best and record the last insertion serial.
Let Q_ahead be total displayed quantity at that price with serial at or
before entry. A decrement of an order in that initial set reduces Q_ahead;
new orders do not join it. A visible execution against a later resting
order with Q_ahead=0 gives the proxy fill. A later-order execution while
Q_ahead>0 is inconsistent with this FIFO assumption and is censored.
Price disappearance, invalid books and stale activation are likewise
not counted as fills. TTL is 250 ms after activation plus cancellation
latency; quotes cannot overlap the next decision.

The actual market did not contain these orders. Their presence could
change later liquidity, fills and prices; hidden priority and exchange
matching exceptions are unobserved. This is an order-ID-based shadow
diagnostic, not an exact counterfactual or executable strategy.

## 4. Empirical dynamic programming

At each step q is signed share inventory, z is a discretized book/flow
state, and action a specifies bid/ask inclusion. Observable shadow
outcomes (b,s) are binary for each side, selected by action. Let
q'=q+b-s, m be midpoint and h half-spread (nominal cent units).
A cash ledger with trades at m-h and m+h yields the marked gain

    r = q' (m_next-m) + (b+s)(h-fee) - gamma q'^2.

This follows by expanding cash_next + q' m_next - (cash + q m).
At the step ending the 60-second episode, add liquidation cost
-|q'|(h_next+fee). Inventory is constrained to [-4,4]; actions that
could exceed that bound are excluded. Each episode starts flat.

Estimate P(z',b,s | z) from pretest transitions and blend with 25
pooled pseudo-observations; similarly estimate probability-weighted
conditional moments of midpoint move and half-spread. Use joint moments,
not an independence assumption between fill and markout. The recursion
over remaining steps n is

    V_n(q,z) = max_a E[r + V_(n-1)(q',z') | z,a],

with terminal liquidation treated in the last step. A Markov state and
stationary transition assumption are approximations. To isolate incremental
signal content, compare pooled, book-only, raw signed visible executions
and Hawkes-predicted execution imbalance; the primary model does not
beat abstention. Raw-flow quantile boundaries coincide at zero; the
post-primary diagnostic uses fixed sign bins and requires exactly one
quote per step. That result is exploratory, not another untouched test.

## 5. Interpretation

Prediction is neither the same as calibrated probability nor monetizable
edge. Skill in forecasting event counts does not establish that selected
quotes profit after adverse selection, fees, inventory risk and liquidation.
The analysis has five unseen days, not millions of independent test
replicates. Five-episode block resampling within dates is descriptive
conditional uncertainty, not an unconditional confidence interval over
future market regimes. Larger independent dates and instruments,
timestamp-quality sensitivity, alternative proper scoring/count
distributions and more realistic matching models are follow-up work.
