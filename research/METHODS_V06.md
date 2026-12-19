# v0.6 mathematical specification

## Conditional means and stability

For eight marks (visible executions against each side of four Nasdaq
instruments) in half-second bins, the archived v0.5 model uses four
exponential lags H[k,t] = exp(-Delta/tau[k]) H[k,t-1] +
(1-exp(-Delta/tau[k]))Y[t-1]. A seasonal baseline plus nonnegative
coefficients gives lambda[t] = mu[g(t)] + sum_k A[k] H[k,t].
The baseline has 13 half-hour regimes. The four decays are 0.5, 2,
10, 60 s; all features strictly lagged. The mean model was fitted
March 3–5 and is hash-verified unchanged before March 10–14 evaluation.
Use a positive training-rate vector r and the restriction
(sum_k A[k]) r <= 0.98 r. Diagonal similarity with diag(r) makes
the row sums <= 0.98, hence spectral radius <= 0.98. This is a
discrete conditional count process inspired by multivariate Hawkes
models, not exact continuous-time likelihood inference.

## Exact Gamma-Poisson mixture

Given an observable-history conditional mean vector lambda, for group
G of marks let a latent multiplier L ~ Gamma(shape=a, rate=a) and
Y_i | L ~ independent Poisson(L lambda_i). The mean of L is one.
If N=sum_i Y_i, M=sum_i lambda_i, integrate out the latent variable:

  p(Y_G | lambda_G, a)
    = Gamma(a+N)/Gamma(a) * a^a/(a+M)^(a+N)
      * product_i(lambda_i^Y_i / Y_i!).

In particular E[Y_i | history] = lambda_i,
Var[Y_i | history] = lambda_i + lambda_i^2/a, and
Cov(Y_i,Y_j | history) = lambda_i lambda_j/a for distinct marks
in the same group, zero for different groups under this model.
The independent singleton model has NB2 marginal counts and factorized
joint predictive likelihood; paired-side and market-wide groups are
negative multinomials. As a approaches infinity the model tends to
independent Poisson. Fit only log-shape by bounded scalar likelihood
optimization on March 10–11. The log-Gamma formula is implemented
stably with log1p; dummy constants independent of shape are omitted only
during calibration, included in held-out scoring. Synthetic recovery
and exact special-case likelihood tests check the formulas.

Randomized probability integral transform for discrete Y:
U = F(Y-1) + V * p(Y), V ~ Uniform(0,1). Uniformity is a necessary
marginal calibration diagnostic, not proof of joint correctness.
The same fixed-seed V across model families makes diagnostics paired.
The 90% central interval is [F^-1(.05), F^-1(.95)], inclusive; count
discreteness can produce overcoverage. Compare coverage with width,
tail rates and PIT decile distance, rather than calling larger
intervals inherently better. Residual second moment discrepancy
compares E[(Y-lambda)(Y-lambda)^T] on each day against the
model-implied conditional covariance averaged over that day; relative
Frobenius error is descriptive and sensitive to large observations.

## Dependence-preserving paired comparisons

Each score difference is computed from the identical observations and
summed across all eight marks at each timestamp. For N visible
execution marks over the scored bins, the event-weighted gain is
sum_t (log p_A(Y_t)-log p_B(Y_t))/N. Empty bins contribute negative
intensity or predictive zero-count score. Resample contiguous
nonoverlapping 5-minute time blocks with replacement **within each
date**, jointly over the four instruments, always pairing models.
The resampled statistic is the score sum over the resampled execution
count. Include partial final blocks. Report 1/5/15-minute sensitivity
for the frozen primary mean contrast, conditional intervals and equal
date means. These intervals condition on the observed dates; five
dates are not sufficient evidence of broad regime generalization.

## Timing ablation and price direction

Timing ablation postpones only external-mark histories by fixed 5,
30, 120 s, holding own histories and coefficients unchanged.
Unchanged calendar and price series prevent interpreting the
experiment as causal identification. In the exploratory direction
test, labels are the sign of the next 500 ms midpoint change;
book fields and strictly trailing counts/means are evaluated at
the preceding decision boundary. Per-symbol ridge softmax classifier
has reference logit zero, with mean and SD scaling fitted on March
10–11. Compare book-only, own flow, added pooled intensity, added
directed intensity; equal feature cardinality for last two. No raw
future interval counts are used. Relative log loss and accuracy do
not establish a tradable strategy, as quote fill/adverse selection
and price friction matter.

## References
- Bacry, Mastromatteo, Muzy (2015), Hawkes processes in finance,
  https://arxiv.org/abs/1502.04592
- Bacry & Muzy (2013), Hawkes model for price and trades high-frequency
  dynamics, https://arxiv.org/abs/1301.1135
- Gneiting & Raftery (2007), Strictly proper scoring rules, prediction,
  and estimation, https://doi.org/10.1198/016214506000001437
- Politis & Romano (1994), The stationary bootstrap,
  https://doi.org/10.1080/01621459.1994.10476870. General dependent
  resampling context; our fixed blocks are not their stationary bootstrap.
- Databento XNAS.ITCH and MBO normalization:
  https://databento.com/docs/datasets/xnas-itch
  https://databento.com/docs/schemas/mbo
