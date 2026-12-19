# Exploratory diagnostics — stronger baselines and unseen-symbol transfer

These tests were added **after observing the primary pooled results**, so
they are diagnostic evidence, not independent confirmatory inference.

## Stronger benchmarks on the same test examples (349,306)

| Model | Log loss ↓ | Accuracy | Balanced accuracy |
|---|---:|---:|---:|
| Pooled prior | 0.869258 | 66.53% | 33.33% |
| Pooled imbalance | 0.851209 | 66.53% | 33.33% |
| Pooled book state only | 0.538096 | 78.06% | 62.66% |
| Pooled full | 0.529214 | 79.04% | 64.73% |
| Stock-local prior | 0.556233 | 76.81% | 58.96% |
| Stock-local imbalance | 0.516346 | 77.87% | 62.34% |
| Stock-local full | 0.472287 | 79.85% | 66.48% |

The pooled full model **underperforms** the stock-local imbalance benchmark:
paired log-loss difference +0.012867 (conditional block interval
+0.008124 to +0.017587). The locally fitted full model improves on the
locally fitted imbalance model by 8.53% in aggregate log loss. For the
pooled model, adding flow/history to the five contemporaneous book-state
features improves log loss by only 1.65%. This indicates the main primary
improvement is substantially attributable to richer contemporaneous state
and pooled baseline misspecification; it is not evidence of a large
incremental order-flow alpha.

Of 349,306 labels, 232,398 are flat; headline accuracy is not sufficient.
Balanced accuracy is the mean of class-specific recalls. Conditional
up-vs-down direction accuracy, calculated **only on actual moves** and
ignoring the flat probability, is 65.22% for pooled full versus 61.77%
for pooled imbalance. Because whether a move occurs is known only
afterward, this metric is explanatory, not an implementable trading signal.

## Exploratory unseen-symbol INTC transfer

Training: AAPL, AMZN, GOOG, MSFT, 09:30–13:24. Validation: same four stocks,
13:24–14:42. Test: only INTC, 14:42–16:00. Common clock boundaries and purged
labels prevent training/tuning on later observations than the INTC test.
No INTC row enters model fitting, feature scaling or hyperparameter selection.
The primary experiment had already observed INTC, so this is not a pristine
hidden-data test. The 148,885 test labels include 138,843 flat, 5,199 down,
and 4,843 up. All results are from the same 2012-06-21 trading day.

| Model | Log loss ↓ | Overall accuracy | Balanced accuracy | Direction on actual moves |
|---|---:|---:|---:|---:|
| Prior | 0.706822 | 93.26% | 33.33% | 51.77% |
| Imbalance | 0.695047 | 93.26% | 33.33% | 87.75% |
| Book state only | 0.287240 | 93.26% | 33.33% | 87.83% |
| Full | 0.283426 | 93.26% | 33.33% | 88.37% |

The full model transfers probability estimates better than the pooled
imbalance model but all four models classify every point as flat.
The full model only marginally improves on the state-only model.
**This is not evidence of a successful directional trading classifier.**
Future work requires additional independent calendar dates, a stronger
out-of-day benchmark, horizon/latency sensitivity and execution-linked
economic validation.

See baseline_diagnostics.csv, unseen_symbol.csv and metadata.json.
