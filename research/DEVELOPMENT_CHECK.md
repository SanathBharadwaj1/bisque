# Does the distribution result carry over to another pair of dates?

This is a retrospective sensitivity check, added in v0.7.1 after reviewing the original validation results. It uses the development week already available across all four instruments. No additional market data was purchased.

## Design

1. Keep all four originally fitted conditional mean models unchanged. Their training window is March 3–5, 2025.
2. Fit a separate NB2 shape for each execution side and symbol on those same three dates. This differs from the original March 10–11 calibration, which followed training. The two studies should be reported separately.
3. On March 6 and 7, fix the parameters and score each distribution on the same counts. Keep empty bins and skip the first 120 seconds. Check that all Poisson sums agree with the original development table. Compare the NB2 log likelihood from SciPy against the analytic Gamma–Poisson result.
4. Divide the total negative log likelihood of the joint count vector by the total number of visible execution marks. Lower is better. The reduction is one minus the ratio of aggregate losses.

## Results with the directed mean

| Target | Execution marks | Poisson loss | NB2 loss | Reduction |
|---|---:|---:|---:|---:|
| AAPL | 240,618 | 1.883866 | 0.995237 | 47.17% |
| MSFT | 118,690 | 2.565237 | 1.200153 | 53.21% |
| NVDA | 1,003,408 | 1.328266 | 0.473520 | 64.35% |
| QQQ | 279,229 | 1.839107 | 0.955838 | 48.03% |
| **All four** | **1,641,945** | **1.585975** | **0.684523** | **56.84%** |

NB2 lowered loss in all eight instrument-day comparisons. The pooled reduction was 55.73% on March 6 and 57.86% on March 7. Under NB2, giving every external stream a separate weight improved on the pooled external mean by only 0.000391 nats per mark.

These dates had already informed the development analysis. This check supports the direction of the distribution result and does not count as a new blind test. It cannot replace the missing validation files or establish economic value. Two separately evaluated weeks would be a stronger test of generalization.

## Reproduction

From the repository root, use the [32 archived score rows](../results/v07/development_nb2.csv) to recompute the table and reconcile the earlier Poisson likelihoods.

~~~sh
python -m bisque.development_check
~~~

To recompute the score rows and recalibrate the shape parameters, first replay the March 3–7 development data using the [local workflow](LOCAL_DATA_WORKFLOW.md). Then run

~~~sh
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python -m bisque.development_check --data data/local/development
~~~

The second command writes `reproduced/development_nb2.csv`. See the [calculation](../bisque/development_check.py), [original development scores](../results/v05/development_scores.csv) and [primary protocol](PROTOCOL_V06.md).
