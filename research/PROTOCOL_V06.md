# v0.6 chronological replication and distributional research protocol

Locked **before decoding March 10–14, 2025**. The March 3–7 v0.5
development fit is unchanged and already archived. March 10–14
is the designated validation week, not the final two holdouts
(April 7–11 and June 2–6 remain unopened/not acquired).

## A. Frozen-model chronological replication
Replay all 20 instrument-days using the v0.5 C++ rules and 100 ms
counts, derive the same 500 ms eight-mark histories (strictly causal,
120 s burn-in, New York session clock with DST). Verify source metadata,
daily SHA-256, aligned count/grids and independent 09:35 top-of-book.
Evaluate the four frozen v0.5 conditional Poisson means, with no refit,
on all five validation dates. Primary contrast: directed cross versus
pooled external; also own, seasonal. Report event-weighted differences,
equal-date mean, per-date/per-instrument scores, daily sign counts, and
a descriptive conditional 95% block interval based on resampling contiguous
5-minute blocks within date, **jointly across instruments**. Five
calendar dates, not 20 independent days or millions of independent events;
no unconditional population p-value. Sensitivity: 1 and 15 minute blocks.
Compare cross against fixed delayed-external-history variants (5, 30,
120 seconds; own live lags unchanged; all causal; no refitting), an
informative timing ablation, not a causal identification procedure.

## B. Predeclared distributional extension
All means fixed to the same archived models. Fit only dispersion
parameters on March 10–11 (calibration), for each of the four mean
models. Evaluate March 12–14 without refitting. Compare independent
Poisson, independent NB2 (per-mark Gamma multiplier), bivariate
negative multinomial (two marks per instrument share Gamma multiplier),
and market-wide negative multinomial (8 marks share one Gamma
multiplier). Independently across groups conditional on observed history.
Gamma prior shape=rate=r, so E[G]=1, Var(G)=1/r.
Fit log(r) in [-8,16] by one-dimensional likelihood optimization
for each group. No tuning on March 12–14. Compare joint proper
log likelihood per visible execution, 90% marginal central predictive
interval coverage and mean interval width, randomized PIT calibration
(seed fixed), tail exceedances and group covariance diagnostics.
NB2/negative multinomial distributions are predictive distributions,
not generative evidence of causal interactions or proven alpha.
Report all models (no cherry-picking); conditional block intervals
for predeclared contrasts; clearly distinguish chronological replication
of frozen means from dispersion calibration/check. No claim that any
new variant is ultimately validated until separate April/June tests.

## C. Gold-standard reproducibility and synthetic verification
Preserve v0.5 manifest and fit hash, validate every distribution formula
against reduced known cases, closed-form conditional moments and
synthetic Gamma-Poisson recovery. Confirm no lookahead and market-axis
block resampling. Report all data-quality flags. Release only aggregates,
source, models, hashes and reports; no raw licensed records, per-event
or per-grid data. Keep results negative if they are negative.
