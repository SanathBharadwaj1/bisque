# Mathematical appendix — predictable marked Hawkes counts

## 1. Model and data convention

For each instrument separately, let X_t be the seven-dimensional vector of
LOBSTER event counts in bin t of width Δ. A row is a depth-filtered
message associated with a post-event order-book snapshot; counts are based
on message type and resting side. Types 2 and 3 are combined; type 5 and
other nonhalt messages are grouped. No halt appears in the five inputs.
Ticks with identical timestamps are intentionally not ordered inside the
bin. Time is rounded to integer nanoseconds and the bin is computed by
integer division. There are 2,340,000 ten-millisecond bins in each session,
including the unoccupied ones. The samples are not an exchange-wide feed.

Conditionally on history through bin t−1, model coordinates as independent
Poisson with means

    λ_{i,t} = μ_i Δ + sum_j sum_l A_{l,ij} h_{l,j,t}
    h_{l,j,t} = (1−q_l) sum_{k≥1} q_l^{k−1} X_{j,t−k},
    q_l = exp(−Δ/τ_l).

The lagged state update is h_{t+1}=q h_t+(1−q)X_t. Its weights sum to one;
each matrix A_l is an integrated offspring/branching mass in this
discrete-time model, not an impulse height. This is a discrete-time
conditional Poisson model with a Hawkes-style geometric kernel, not the
exact likelihood of continuous-time Hawkes observed through bins.
Within-bin clustering is not modeled. The 2 ms basis at 10 ms resolution
should be interpreted as approximately a one-bin-lag term.

Initial history is zero at 09:30, since prior observations are absent.
At every later prediction bin, observed history is carried forward.
Train 0–14040s, validation 14040–18720s, test 18720–23400s after opening.
Hyperparameters are selected on validation, then the models refit on the
first 18720s. The exploratory multiscale models use a fixed basis and no
decay tuning; they reuse a test period already inspected.

## 2. Exact conditional count likelihood and convexity

For a target mark i, define x_t=[1,h_t], θ=[μ_iΔ, A_i], so λ_t=x_t'θ.
The log likelihood is

    L_i(θ) = sum_t [X_{i,t} log λ_t − λ_t − log(X_{i,t}!)].

For positive intensities the negative log likelihood has

    ∇(−L_i) = sum_t x_t (1−X_{i,t}/λ_t),
    ∇²(−L_i) = sum_t (X_{i,t}/λ_t²) x_t x_t'.

The Hessian is positive semidefinite (for every v, the quadratic form is
a sum of nonnegative squared inner products), so for fixed decay kernels
and nonnegative coefficients, the objective is convex. Strict convexity
is not guaranteed if regressors are collinear. Decay selection itself is
not convex; the main experiment uses a fixed grid.

The implementation solves each target row with constrained SLSQP and
analytic gradients, scales the intercept by the pretest mean count per
bin, and divides the objective by that target's event count. These
transformations improve numerical conditioning without changing the
optimum. The constant model has a closed-form count/exposure MLE.
Iterations, feasibility and solver success are recorded.

Only occupied bins contribute a nonzero log or factorial term. Every
bin contributes the negative intensity term. We compute h at occupied
bins with a compiled linear filter, while summing h across every second.
For a segment of n bins:

    −L_i = n μ_i Δ + A_i' sum_t h_t
           − sum_{t:X_i>0} X_i log λ_i + sum_t log(X_i!).

No event-free exposure is discarded. One dense mark column at a time
avoids constructing a dense grid × mark × decay tensor. Peak memory is
O(T + M d K), with T bins, M occupied bins, d marks and K kernels.
For each fixed decay, recurrence is O(T d), not quadratic in event count.
An independent brute-force test checks both the recurrence and the
likelihood including empty-bin exposure.

## 3. Stability and constraint design

For a stationary multiscale branching representation with finite means,
E[X]=μΔ + A E[X] where A=sum_l A_l, yielding

    E[X]=(I−A)^−1 μΔ

when the spectral radius ρ(A)<1. For nonnegative A, a maximum row sum less
than 1 is a sufficient condition by the induced infinity norm. The
primary model imposes max_i sum_j A_ij≤0.995. Actual fitted eigenvalues
are computed separately. This conservative constraint may bind despite
a low spectral radius; stationarity of the assumed model does not establish
stationarity of the actual market.

For the exploratory extension, set D=diag(r_i), where r_i is the positive
mean pretest count per bin. With B_l=D^−1 A_l D, A and sum_l B_l are similar
and share eigenvalues. Thus constrain sum_{l,j} B_{l,ij}≤0.995, while
fitting transformed history columns h_{l,j}r_i/r_j. Recover physical
A_{l,ij}=B_{l,ij}r_i/r_j. This accommodates event rates of different scales
without relaxing the sufficient spectral stability condition. The
optimizer remains convex, with linear constraints for fixed D.

The single-kernel model estimates 7+7²=56 coefficients per stock
(plus a decay selected by validation); the multiscale full model uses
7+4×7²=203 coefficients. The independent model allows only diagonal
excitation. The dynamic shared-activity baseline first fits total count
C_t=sum_i X_it and distributes expected activity using smoothed training
mark proportions. Its lifted A_l is rank at most one with columns equal
to p times scalar branching mass; ρ(sum A_l) equals the total scalar
mass. It is not subject to the unweighted row bound for every lifted mark.

## 4. Exact continuous-time validation

A separate implementation uses a strictly ordered synthetic point stream:

    λ_i(t) = μ_i + sum_j sum_{s<t: mark=j} A_ij exp(−(t−s)/τ)/τ.

The exact marked-process likelihood on [L,U) is

    log L = sum_{events in [L,U)} log λ_{mark}(t)
            − sum_i ∫_L^U λ_i(t) dt.

For an earlier event s<U the integral of the normalized exponential over
[max(L,s),U) is exp(−max(L−s,0)/τ) − exp(−(U−s)/τ).
This includes pre-L event history. The same convex optimizer can use the
event-time history with exposure U−L (seconds) rather than bin count.
Ties are explicitly rejected in the continuous implementation.
Synthetic data are generated separately by the Poisson cluster
representation: immigration at μ, Poisson offspring with mass A_ij,
exponential delays, recursively until the fixed time horizon. The
discrete counterpart independently simulates the conditional Poisson
count process. Known τ isolates parameter recovery.

The time-rescaling transformation z_n=∫_{t_{n−1}}^{t_n} sum_i λ_i(u)du
should have unit exponential marginals under the correct continuous model.
We calculate the compensator analytically, including history before the
test boundary, and compare descriptive Kolmogorov–Smirnov distances
against Exp(1). This is not a calibrated significance test on real
market data or a substitute for independent days.

## 5. Statistical evaluation

Held-out complete conditional log likelihood includes factorial terms
and all empty bins. Higher is better. Normalize total log likelihood by
the total observed test events to enable matched model contrasts at a
single resolution. Do not compare absolute likelihoods between different
bin widths: the sample spaces differ. Same-resolution paired
score differences are meaningful. To estimate conditional uncertainty,
aggregate contributions by second and resample aligned 60-second blocks
jointly across all five stocks (78 blocks, 1000 draws), preserving within-
minute and contemporaneous cross-symbol dependence. One session does not
permit reliable between-day inference; the percentile interval is
conditional, not proof of generalization.

One-second standardized count residuals are (observed−sum of sequential
conditional means)/sqrt(sum of those means). These are descriptive
martingale-style diagnostics because each bin's prediction updates with
observed earlier counts in the second; they are not stand-alone
one-second-ahead predictive distributions. Report mean, standard
deviation, lag-1 and lag-10 autocorrelations, and count ratios. Small
lag-1 autocorrelation does not imply IID residuals or correct Poisson
variance. In particular the real data remain overdispersed and negatively
biased in typical second-level residuals even with improved aggregate
count calibration.

## 6. Interpretation and limitations

- One 2012 day, five assets, depth-filtered LOBSTER streams. No modern
  regime, cross-date, or live deployment test. Same-day results may
  reflect common market conditions.
- Nonnegative excitation cannot express direct inhibition; slow kernels
  may proxy exogenous intraday activity or omitted order-book state.
  Excitation coefficients are not causal effects.
- Strong dynamic baselines, fixed validation and chronological splits
  are more important than an impressive model name. Multiscale extension
  is exploratory, not independent confirmation.
- A good arrival-count likelihood is not a midprice classifier, trade
  signal, or proof of profitable execution. Linking intensities to a
  causal execution model and risk-adjusted decisions remains future work.
- The 1/10/50 ms experiment is a resolution sensitivity on one asset.
  Coefficients are not directly comparable across resolutions.

## 7. Literature
- Hawkes (1971), *Spectra of some self-exciting and mutually exciting point
  processes*, Biometrika 58(1):83–90.
  https://doi.org/10.1093/biomet/58.1.83
- Bacry, Mastromatteo & Muzy (2015), *Hawkes processes in finance*.
  https://arxiv.org/abs/1502.04592
- *Coarse-Grained Hawkes Processes* (2025), Entropy 27(6):555, discusses
  implications of aggregating continuous Hawkes events.
  https://doi.org/10.3390/e27060555
- LOBSTER, output schema and samples:
  https://php.lobsterdata.com/info/DataStructure.php
  https://php.lobsterdata.com/info/DataSamples.php
