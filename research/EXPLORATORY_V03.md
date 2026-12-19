# v0.3 exploratory extension — multiple time scales and stability scaling

This extension is explicitly post-primary: all five original full Hawkes
models chose the shortest candidate decay (20 ms), all hit the row constraint,
and all retained positive one-second residual autocorrelation. We do not
present the reused test period as an independent confirmation.

Before fitting the extension, fix the following comparisons, on the same
five 10 ms sessions and chronological cuts:
- Unscaled primary full model (existing results).
- Rate-weighted full model with the original 20 ms decay (constraint change).
- Full multiscale model with fixed geometric kernels at 2 ms, 50 ms,
  1 s and 30 s (no grid selection). The 2 ms component acts approximately
  as a one-bin lag at 10 ms resolution; it is not a measurement of
  sub-bin triggering.
- Diagonal multiscale model and scalar total-activity multiscale model with
  the same four fixed decays (stronger controls).

For each stock, fit on its first 80% of clock time and score the final 20%.
No test-driven coefficient selection. Let D be the diagonal of positive
pretest mean mark rates. Model B_l=D^{-1} A_l D, and constrain the maximum
row sum of sum_l B_l to 0.995. Similarity preserves eigenvalues of summed
branching mass, but this bound allows asymmetric excitation where event
classes have different typical rates. It is sufficient, not necessary.
Compare held-out score per event and calibration/residual diagnostics;
report row constraint activity, spectral radius, component mass, stronger
baseline comparison, and 60-second block intervals as descriptive only.

A gain from longer kernels could be capturing time-varying exogenous
activity, omitted state, or endogenous clustering. With one date, those
mechanisms cannot be confidently distinguished. Coefficients are
predictive associations, not structural causal effects. All contrasts from
this extension are exploratory because the original test period has been seen.
