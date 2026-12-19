# Bisque — cross-instrument development study
**Version 0.5.0 | 18 December 2026**

## Scope and data integrity

All 20 planned instrument-days for March 3–7, 2025 were streamed from
authorized Nasdaq XNAS.ITCH MBO files. All 20 daily compressed member
SHA-256 checks matched their provider manifests; the original split QQQ
and AAPL ZIPs were read without copying the full archives. The four
symbols share five calendar trading days, not 20 independent market
regimes. The older v0.4 AAPL experiment is separate.

| Instrument | Normalized source records |
|---|---:|
| AAPL | 40,095,168 |
| MSFT | 21,064,915 |
| NVDA | 92,471,973 |
| QQQ | 199,374,346 |
| **New total** | **353,006,402** |

331,573,587 regular-session normalized event marks; 912,000 half-second
decision intervals; 427 internal depth reconciliation checks; 20/20
independent 09:35 book-top checks. No completed regular-session group was
crossed or invalid, and no receive timestamps were clamped. The replay
flagged 123,856 source records with bad clock flags and censored 9,847
shadow quote priority mismatches. These are disclosed quality/assumption
limitations, not live trading failures or proof of perfect latency
information. Source record count includes nontrade mutations and
normalization messages; it must not be described as trade count.

## Model and development check

Eight visible execution-side marks across four instruments; four exponential
decay scales; 500 ms bins; 13 time-of-day baseline regimes; 360 positive
baseline/nonnegative branching coefficients in the full model. Fit March
3–5 only. Score March 6–7 on 1,641,945 visible executions in the scored
bins. Include all empty bins; dates are not fully independent.

| Baseline | Directed cross model gain, nats/execution |
|---|---:|
| Seasonal Poisson | 0.204331 |
| Within-instrument multiscale | 0.012758 |
| Pooled external activity | 0.008627 |

The cross model outperformed the strongest pooled-external benchmark on
all eight date/instrument pairs, with positive pooled gains by instrument:
AAPL 0.001783, MSFT 0.016154, NVDA 0.011345, QQQ 0.001562.
Estimated branching spectral radius 0.900429 and rate-weighted row mass
0.969408, under the fixed 0.98 cap.

![Development results](figures/cross_development.png)

**Calibration limitation:** full-model count ratios span 0.945–1.028 and
500 ms aggregate-mark Pearson residual standard deviations 3.67–16.55.
The working conditional Poisson distribution remains materially
overdispersed. Predictive improvement is not causality, a price-return
signal, or a profitable strategy. No v0.5 control-policy results have
been fitted or evaluated. Retain the v0.4 abstention result separately.

## Status

This is a development milestone. The unseen March 10–14 validation
week is required before finalizing model hyperparameters; April 7–11
and June 2–6 are reserved for later final validation. The next phase
must freeze the fitted model, configuration and evaluation protocol.
Only aggregate scores, diagnostic counts, model parameters, code and
hashes are in this repository. Original data and per-event/time-grid
derived files remain private; applicable data-license terms govern
publication of every artifact.
