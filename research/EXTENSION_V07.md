# Matched marginal experiment | December 19, 2026

The v0.6 outcomes were known when this question was formulated. This is a post hoc
extension on the same dates. It has no fresh holdout and no formal registration.

## What changed

Both NB2 shape flexibility and dependence change in the v0.6 comparison of eight
independent Gamma shocks with four instrument-level shocks. Hold each side's
entire marginal distribution fixed and change only the coupling. Apple is the
only symbol with complete validation inputs available for this reanalysis.
Use the archived own-instrument coefficients, whose external weights must be
exactly zero. The four-instrument directed forecast cannot be built from just Apple.

## Design

- Rebuild AAPL bid and ask execution counts at 500 ms using all five sessions.
  Include zeros. Reset lag filters at each open and exclude the first 240 bins.
  Require original member digests, mark totals and frozen seasonal and own
  log likelihoods to reconcile before treating these data as a replay.
- Fit a single shape r by maximizing the sum of both marginal NB2 log
  probabilities over March 10–11. Keep the archived conditional means fixed.
- Compare two independent Gamma multipliers (I) with a single shared one (S).
  In both arms the two marginal laws have the same r and the same respective
  means. Fit a single weight w on March 10–11 by maximizing the log likelihood
  of (1 − w) I + w S over [0,1]. Use the two endpoints as explicit candidates.
- Report every March 12–14 daily loss, plus event-weighted differences.
  Resample five-minute blocks within dates, 4,000 draws, both sides together.
  Compare to separate per-side NB2 shapes, a Poisson reference and a second
  matched pair that uses the shape optimized for the shared alternative.
- These comparisons examine a particular form of positive dependence. A mixture
  weight is a model parameter. It is not the fraction of real-world trades
  caused by a common shock. The same data informed the decision to run this
  experiment. All uncertainty summaries condition on the selected dates.

## Falsification

A common shock would be a credible simplification here if S beats I at fixed
marginals under both choices of r. If the mixture beats both endpoints, neither
extreme suffices within this family. Compare against per-side NB2 as well.
A later, independent week with no changes to the fitted parameters is needed
before generalizing any of these comparisons.
