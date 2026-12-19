# Bisque v0.3 — Forecasting marked order flow with stable Hawkes count models

## Abstract
On 1,747,025 LOBSTER depth-five message records across five equities on one historical trading day, we fit and evaluate causal multivariate order-flow count forecasts. The fixed protocol uses 10 ms bins, chronological common-clock partitions, and 449,250 held-out events. The full model improves conditional log score against three competing intensity models. Known-parameter recovery and continuous-time compensator diagnostics validate the numerical methods. A post-primary multiscale extension reduces residual serial dependence but remains imperfectly calibrated. No economic performance or across-day inference is established.

## 1. Inputs and experimental controls
- 11,700,000 total bins, 458,429 occupied, 233,960 with multiple events; 120,293 adjacent equal-time events.
- AAPL, AMZN, GOOG, INTC, MSFT, 2012-06-21, 09:30–16:00 Eastern. Five depth-five files, one per asset; extra depth variants are not independent observations.
- Training before 13:24, validation 13:24–14:42, test 14:42–16:00; only observed prior bins enter sequential predictions. Decay chosen using validation only.
- All empty-bin penalties included; no arbitrary tie breaking, no same-bin future exposure. Source filenames and SHA-256 recorded in historical/metadata.json.

## 2. Locked primary result

Test log score in nats per event, **higher (less negative) is better**.

| Stock | Test events | Poisson | Shared activity | Diagonal Hawkes | Full Hawkes | Full spectral radius |
|---|---:|---:|---:|---:|---:|---:|
| AAPL | 78,144 | -5.0925 | -4.3059 | -4.4100 | -4.2256 | 0.4446 |
| AMZN | 35,386 | -5.7154 | -4.9900 | -5.1220 | -4.9218 | 0.4436 |
| GOOG | 25,951 | -6.1875 | -5.5124 | -5.6466 | -5.4420 | 0.4504 |
| INTC | 148,905 | -5.2900 | -4.2816 | -4.3610 | -4.2172 | 0.4796 |
| MSFT | 160,864 | -5.3472 | -4.4178 | -4.5273 | -4.3514 | 0.4473 |
| **Event-weighted** | **449,250** | **-5.3615** | **-4.4615** | **-4.5633** | **-4.3930** | — |

Paired held-out improvements, joint 60-second block-bootstrap interval (conditional on this day):

| Baseline | Full minus baseline (nats/event) | 95% descriptive interval |
|---|---:|---:|
| poisson | +0.96850 | [+0.89102, +1.04281] |
| activity | +0.06853 | [+0.05724, +0.08061] |
| diagonal | +0.17032 | [+0.15074, +0.19176] |

![Primary comparison](figures/primary_contrasts.png)

All five instruments improve under the full model compared with all three baselines. The dynamic shared-activity control is substantially stronger than stationary Poisson. All full models chose 20 ms (the grid's shortest decay) and all five saturated the conservative unweighted row cap. The raw fitted spectral radii remain below one, but the next section's residuals reveal material misspecification. This is evidence of predictive associations, not structural causation.

## 3. Known-parameter recovery

Three independent continuous branching simulations and three independent conditional-count simulations, at known decay 100 ms. Train after 100 s burn-in through 2400 s, test final 800 s. Recovery error is relative Frobenius norm for the branching matrix.

| Mechanism | Seed | Training events | Test events | Excitation error | Base error | Fitted ρ | Fit minus Poisson |
|---|---:|---:|---:|---:|---:|---:|---:|
| continuous | 31001 | 30,575 | 10,497 | 6.39% | 1.96% | 0.4911 | +0.0862 |
| discrete | 31101 | 30,354 | 11,054 | 5.51% | 2.28% | 0.5003 | +0.0962 |
| continuous | 31002 | 30,566 | 10,677 | 4.58% | 2.61% | 0.4836 | +0.1018 |
| discrete | 31102 | 30,616 | 10,706 | 4.97% | 1.95% | 0.5016 | +0.0964 |
| continuous | 31003 | 29,762 | 10,676 | 4.12% | 1.13% | 0.4788 | +0.1003 |
| discrete | 31103 | 30,142 | 11,132 | 7.60% | 2.03% | 0.4813 | +0.1142 |

![Synthetic recovery](figures/synthetic_recovery.png)

True spectral radius is 0.49556. Continuous fitted rescaled interval KS distances to Exp(1) range from 0.0080 to 0.0141, versus 0.0885–0.1058 for the Poisson fit. Descriptive diagnostic only; known decay and well-specified synthetic truth do not establish historical identifiability. The fitted and true model score differences are near zero; small positive differences can occur on finite test samples.

## 4. Fixed bin-resolution sensitivity (AAPL only)

| Bin width | Test events | Full vs shared activity | Full vs diagonal |
|---:|---:|---:|---:|
| 1 ms | 78,144 | +0.13377 | +0.33812 |
| 10 ms | 78,144 | +0.08030 | +0.18435 |
| 50 ms | 78,144 | +0.06043 | +0.05620 |

![Resolution sensitivity](figures/bin_sensitivity.png)

Compare paired contrasts only within a bin width; raw log scores across different bin widths are not comparable. The same observed events are used each time, not independent replicates.

## 5. Exploratory multiscale extension

After seeing the primary result, we fit four fixed geometric bases (2 ms, 50 ms, 1 s, 30 s) and a pretest-rate-weighted stability constraint. We evaluate against a weighted single kernel, multiscale diagonal, and multiscale shared activity, all on the already-inspected period. This is explicitly post-primary exploratory evidence.

| Model | Event-weighted log score | Test count forecast / observed |
|---|---:|---:|
| full | -4.39297 | 0.845 |
| weighted_single | -4.39536 | 0.898 |
| multiscale_activity | -4.33960 | 0.955 |
| multiscale_diagonal | -4.41221 | 0.929 |
| multiscale_full | -4.24121 | 1.029 |

| Exploratory baseline | Full multiscale improvement | Conditional block interval |
|---|---:|---:|
| weighted_single | +0.15415 | [+0.13043, +0.17753] |
| multiscale_activity | +0.09839 | [+0.08486, +0.11510] |
| multiscale_diagonal | +0.17100 | [+0.14285, +0.20059] |

| Stock | Single scale residual ACF(1) | Multiscale residual ACF(1) | Multiscale residual SD | Multiscale ρ |
|---|---:|---:|---:|---:|
| AAPL | 0.3629 | -0.0331 | 1.761 | 0.8671 |
| AMZN | 0.3362 | 0.0104 | 1.419 | 0.8618 |
| GOOG | 0.2728 | -0.0098 | 1.213 | 0.7782 |
| INTC | 0.3082 | 0.0010 | 2.797 | 0.8109 |
| MSFT | 0.2517 | 0.0046 | 3.375 | 0.8148 |

![Residual diagnostic](figures/residual_autocorrelation.png)

![Excitation matrices](figures/aapl_excitation_multiscale.png)

The more flexible model improves upon the original full model and the stronger multiscale baselines. Aggregate expected count improves from about 84.5% to 102.9% of observed count. Lag-one second-level residual correlation is near zero, but residual dispersions remain substantially above one and per-second means are negative; extreme positive bursts and quieter typical seconds are not adequately captured. Near-zero autocorrelation is not proof of correct model specification. The rate-weighted single-kernel variant alone does not improve aggregate log score over the original full model, an important negative control. The longest decay may capture changing background activity, not genuine long-run self-excitation.

## 6. Conclusions and limits
- The primary and exploratory findings demonstrate within-day count prediction, not directional accuracy, realized profit, or an investable strategy.
- The synthetic result tests fitting and compensator implementation under known truth. Its data-generating assumptions are intentionally simplified.
- Five equities on one calendar date cannot establish robustness across market days or regimes. LOBSTER depth filtering, ties, binning and nonnegative constraints restrict interpretation.
- Next scientific milestone: pre-register a multi-day external holdout using newly obtained sessions, then test state-dependent or inhibitory models and execution-linked stochastic control.

For mathematics, see [METHODS_V03](../../research/METHODS_V03.md); for frozen experiment and explicitly exploratory extension see [protocol](../../research/PROTOCOL_V03.md) and [multiscale protocol](../../research/EXPLORATORY_V03.md).
