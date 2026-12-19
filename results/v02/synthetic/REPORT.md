# Bisque 0.2 — order-flow and execution research

**Data classification: synthetic fixture, NOT historical.**
This is a chronological, within-session validation, not a live trading backtest or cross-day generalization test.

Train / validation / test examples: 42,990 / 14,340 / 14,340.
Primary full-minus-imbalance log-loss difference: -0.031702; 95% session-stratified block bootstrap interval [-0.044637, -0.019532].

| Model | Test examples | Log loss | Brier | Accuracy |
|---|---:|---:|---:|---:|
| prior | 14340 | 1.093049 | 0.662937 | 35.14% |
| imbalance | 14340 | 1.072214 | 0.648344 | 43.48% |
| full | 14340 | 1.040512 | 0.625969 | 46.82% |

## Competing event rates
Higher mean test log likelihood is better under the working intensity model.
| Session | Model | Mean event log likelihood |
|---|---|---:|
| synthetic_43001 | pooled | 2.156515 |
| synthetic_43001 | state_conditioned | 2.191713 |
| synthetic_43002 | pooled | 2.200648 |
| synthetic_43002 | state_conditioned | 2.236761 |
| synthetic_43003 | pooled | 2.171502 |
| synthetic_43003 | state_conditioned | 2.205924 |

## Shadow quote replay
Assumption sensitivity only; not historical executions. Markout is raw signed midpoint-minus-quote basis points for observable filled quotes only.
| Delay (ms) | Credit cancellations ahead | Attempts | Shadow fills | Fill fraction | Mean markout (bp) |
|---:|---|---:|---:|---:|---:|
| 0 | False | 288 | 36 | 12.50% | 0.778 |
| 0 | True | 288 | 56 | 19.44% | 1.027 |
| 5 | False | 288 | 32 | 11.11% | 0.547 |
| 5 | True | 288 | 52 | 18.06% | 1.048 |
| 25 | False | 288 | 39 | 13.54% | 0.602 |
| 25 | True | 288 | 57 | 19.79% | 0.850 |

## Limitations
- A shadow quote does not modify the observed external order flow; the replay is explicitly counterfactual and censored when book visibility fails.
- Windows overlap; contiguous-block inference only partly addresses dependence. With few sessions, intervals must not be construed as evidence of real-world generalization.
- The intensity model is an approximate piecewise-constant competing Poisson model, not a fitted Hawkes process.
- Forecast performance is not economic performance. No portfolio profit is reported.
- Only if actual data is received and verified may the input be described as market-origin data. The bundled synthetic run is implementation evidence only.
