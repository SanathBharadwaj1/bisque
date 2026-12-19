# Bisque 0.1 — synthetic experiment results

**Simulation only. No real-market profitability claim.**
500 held-out paths per regime; 80 rounds per path; 6 strategies.

## Primary result
Conditional minus pooled DP mean utility: **-0.524 tick-lot units** (paired bootstrap 95% interval -1.044 to 0.041). The interval is inconclusive at this precision.
Utility is terminal liquidation-adjusted P&L less running quadratic inventory penalties. Do not equate simulated utility gains with live alpha.

## Baseline policy comparison
| Policy | Mean P&L | Mean utility | 5th percentile P&L | Mean fills | Mean max inventory |
|---|---:|---:|---:|---:|---:|
| abstain | 0.000 | 0.000 | 0.000 | 0.00 | 0.00 |
| fixed_1 | 13.570 | -6.418 | -26.581 | 58.73 | 4.00 |
| fixed_2 | 21.173 | 5.179 | -15.864 | 19.56 | 3.81 |
| inventory_skew | 22.643 | 20.379 | 7.145 | 26.58 | 2.17 |
| pooled_dp | 23.992 | 20.374 | 5.379 | 30.20 | 2.63 |
| conditional_dp | 23.591 | 19.850 | 4.600 | 24.91 | 2.57 |

## Distribution shift
| Regime | Conditional − pooled utility | 95% interval |
|---|---:|---:|
| baseline | -0.524 | [-1.044, 0.041] |
| adverse_selection | 1.624 | [0.988, 2.218] |
| low_liquidity | -1.152 | [-1.491, -0.813] |
| persistent_flow | 3.917 | [3.199, 4.627] |
| reversed_flow | -2.413 | [-2.847, -1.984] |

## Forecasting diagnostics
Lower MSE, Brier score and log loss are better. The target is the next integer midpoint move.
| Regime | Model | MSE | Brier | Log loss |
|---|---|---:|---:|---:|
| baseline | pooled | 0.62551 | 0.66417 | 1.09495 |
| baseline | conditional | 0.61257 | 0.65778 | 1.08461 |
| adverse_selection | pooled | 0.79812 | 0.68762 | 1.12910 |
| adverse_selection | conditional | 0.76436 | 0.67085 | 1.10491 |
| low_liquidity | pooled | 0.43642 | 0.63852 | 1.05759 |
| low_liquidity | conditional | 0.43503 | 0.63847 | 1.05563 |
| persistent_flow | pooled | 0.66275 | 0.66926 | 1.10235 |
| persistent_flow | conditional | 0.60559 | 0.64079 | 1.05667 |
| reversed_flow | pooled | 0.62411 | 0.66400 | 1.09470 |
| reversed_flow | conditional | 0.67395 | 0.68893 | 1.13551 |

## Interpretation and limitations
- The generator creates an explicit information channel through the previous aggressor sign. A gain in the baseline only demonstrates that the policy can exploit the information present in this toy model.
- Regime shifts change the signal and execution law while policies remain trained on the original distribution; deterioration is a meaningful negative result.
- Prices and flows are exogenous; queue replenishment is stylized. The model omits strategic interaction, endogenous price impact, latency, hidden liquidity and exchange-specific fees.
- The confidence intervals resample independent complete synthetic paths and quantify simulation-sampling variation conditional on this generator; they are not real-market confidence intervals.
- 30 full path simulations were replayed with the independent price-time order book and matched the analytical execution ledger.
- The raw path-level CSV and fitted transition kernel are included so every reported number can be independently recomputed.
- Historical LOBSTER data was unavailable in the build environment. The paired-file import diagnostics are implemented, but this run is not calibrated to historical observations.
