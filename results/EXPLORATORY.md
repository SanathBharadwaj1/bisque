# Exploratory exact policy evaluation and total-variation robustness

**Post-primary-run diagnostic.** Not a prespecified hypothesis test. No new data were used to fit policies.
Values below are computed exactly under the known synthetic generator, not estimated from realized paths. The oracle uses unavailable generator parameters and is only an upper bound.
The robust policies are trained only on baseline data; the total-variation radius is varied without selecting a winner on the test set.

| Regime | Policy | Exact expected utility | Oracle gap |
|---|---|---:|---:|
| baseline | abstain | 0.0000 | 20.3135 |
| baseline | inventory_skew | 20.0887 | 0.2248 |
| baseline | pooled_dp | 20.2990 | 0.0146 |
| baseline | conditional_dp | 20.0173 | 0.2962 |
| baseline | tv_robust_0.02 | 20.0840 | 0.2295 |
| baseline | tv_robust_0.05 | 19.8720 | 0.4415 |
| baseline | tv_robust_0.10 | 15.5327 | 4.7808 |
| adverse_selection | abstain | 0.0000 | 11.1149 |
| adverse_selection | inventory_skew | 7.4429 | 3.6720 |
| adverse_selection | pooled_dp | 5.8760 | 5.2389 |
| adverse_selection | conditional_dp | 8.1166 | 2.9983 |
| adverse_selection | tv_robust_0.02 | 7.5198 | 3.5951 |
| adverse_selection | tv_robust_0.05 | 7.4124 | 3.7025 |
| adverse_selection | tv_robust_0.10 | 6.9275 | 4.1874 |
| low_liquidity | abstain | 0.0000 | 7.3230 |
| low_liquidity | inventory_skew | 6.0986 | 1.2244 |
| low_liquidity | pooled_dp | 6.1668 | 1.1562 |
| low_liquidity | conditional_dp | 4.9826 | 2.3404 |
| low_liquidity | tv_robust_0.02 | 6.1076 | 1.2154 |
| low_liquidity | tv_robust_0.05 | 6.0992 | 1.2238 |
| low_liquidity | tv_robust_0.10 | 4.8807 | 2.4423 |
| persistent_flow | abstain | 0.0000 | 6.0481 |
| persistent_flow | inventory_skew | -1.7017 | 7.7498 |
| persistent_flow | pooled_dp | -5.9229 | 11.9709 |
| persistent_flow | conditional_dp | -1.8526 | 7.9007 |
| persistent_flow | tv_robust_0.02 | -1.3634 | 7.4115 |
| persistent_flow | tv_robust_0.05 | -1.1928 | 7.2409 |
| persistent_flow | tv_robust_0.10 | 0.8935 | 5.1546 |
| reversed_flow | abstain | 0.0000 | 35.0111 |
| reversed_flow | inventory_skew | 32.4358 | 2.5753 |
| reversed_flow | pooled_dp | 33.3281 | 1.6830 |
| reversed_flow | conditional_dp | 31.1102 | 3.9009 |
| reversed_flow | tv_robust_0.02 | 32.4379 | 2.5731 |
| reversed_flow | tv_robust_0.05 | 32.4122 | 2.5989 |
| reversed_flow | tv_robust_0.10 | 26.2192 | 8.7918 |

A TV ball is not evidence of real market robustness. It is a deliberately pessimistic local ambiguity model; too large a radius can make abstention optimal.
