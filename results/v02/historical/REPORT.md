# Bisque 0.2 — order-flow and execution research

**Data classification: user-supplied LOBSTER-format input; archive metadata and SHA-256 recorded.**
This is a chronological, within-session validation, not a live trading backtest or cross-day generalization test.

Train / validation / test examples: 1,047,864 / 349,305 / 349,306.
Primary full-minus-imbalance log-loss difference: -0.321996; 95% session-stratified block bootstrap interval [-0.331354, -0.312786].

| Model | Test examples | Log loss | Brier | Accuracy |
|---|---:|---:|---:|---:|
| prior | 349306 | 0.869258 | 0.501404 | 66.53% |
| imbalance | 349306 | 0.851209 | 0.491525 | 66.53% |
| full | 349306 | 0.529214 | 0.291593 | 79.04% |

## Competing event rates
Higher mean test log likelihood is better under the working intensity model.
| Session | Model | Mean event log likelihood |
|---|---|---:|
| AAPL_2012-06-21_34200000_57600000_5 | pooled | 0.101668 |
| AAPL_2012-06-21_34200000_57600000_5 | state_conditioned | 0.099660 |
| AMZN_2012-06-21_34200000_57600000_5 | pooled | -0.636906 |
| AMZN_2012-06-21_34200000_57600000_5 | state_conditioned | -0.632754 |
| GOOG_2012-06-21_34200000_57600000_5 | pooled | -1.144354 |
| GOOG_2012-06-21_34200000_57600000_5 | state_conditioned | -1.135395 |
| INTC_2012-06-21_34200000_57600000_5 | pooled | 0.823647 |
| INTC_2012-06-21_34200000_57600000_5 | state_conditioned | 0.861206 |
| MSFT_2012-06-21_34200000_57600000_5 | pooled | 1.002015 |
| MSFT_2012-06-21_34200000_57600000_5 | state_conditioned | 1.042642 |

## Shadow quote replay
Assumption sensitivity only; not historical executions. Markout is raw signed midpoint-minus-quote basis points for observable filled quotes only.
| Delay (ms) | Credit cancellations ahead | Attempts | Shadow fills | Fill fraction | Mean markout (bp) |
|---:|---|---:|---:|---:|---:|
| 0 | False | 6994 | 108 | 1.54% | 0.788 |
| 0 | True | 6994 | 195 | 2.79% | 0.879 |
| 5 | False | 6994 | 47 | 0.67% | 0.747 |
| 5 | True | 6994 | 100 | 1.43% | 0.581 |
| 25 | False | 6994 | 34 | 0.49% | 0.421 |
| 25 | True | 6994 | 64 | 0.92% | 0.559 |

## Limitations
- A shadow quote does not modify the observed external order flow; the replay is explicitly counterfactual and censored when book visibility fails.
- Windows overlap; contiguous-block inference only partly addresses dependence. With few sessions, intervals must not be construed as evidence of real-world generalization.
- The intensity model is an approximate piecewise-constant competing Poisson model, not a fitted Hawkes process.
- Forecast performance is not economic performance. No portfolio profit is reported.
- Only if actual data is received and verified may the input be described as market-origin data. The bundled synthetic run is implementation evidence only.
