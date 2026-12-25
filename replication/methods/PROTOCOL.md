# Two-week out-of-sample protocol • draft for review

**Status on December 26, 2026.** The published study reserved April 7–11 and June 2–6, 2025. This supplemental plan was developed after studying March. No April or June results were available to this analysis. Confirm prior access and document any exploration before calling these holdouts. If either week informed choices, label that week exploratory and designate a different unseen period in a new version. A local checksum alone cannot establish timing or independence.

## Before viewing any new scores

1. Get a methods critique, resolve issues and describe any amendments. Freeze the final source revision, protocol, input hashes, coefficient values and environment. Send the final checksum manifest to an independent reader for a dated receipt or timestamp a registration. Record who has seen which inputs. Disclose any AI assistance and human checks.
2. Use licensed, single-symbol XNAS.ITCH MBO for AAPL, MSFT, NVDA and QQQ on every target date. Check metadata, member digests, market hours, 100 ms event totals, alignment and top of book at 09:35 New York via the separate signed-depth calculation. Preserve all irregularity counters. A missing session or failed check blocks a complete result. Document anomalies and any runtime repair without silently replacing a date.
3. Keep the March 3–5 mean models and March 10–11 dispersion and logistic estimates. No estimation, date substitution or new thresholds after inspection. Evaluate all ten dates in one invocation. Even if April looks disappointing, report June unchanged.

## Endpoints

**Primary question for this extension.** Does independent per-side NB2 lower joint negative log likelihood versus Poisson at fixed directed conditional means? Score every half-second interval, including zeros, following a 240-bin session warm-up. Add the eight log probabilities at each time. Divide the negative sum by total visible execution marks. Report loss and the candidate's gain in nats per mark, pooled and by week. For descriptive replication require a positive gain in both weeks. A split result is mixed. This is an explicit sign criterion with only two weeks of evidence.

**Stronger comparison.** Compare the same directed NB2 with a fixed geometric distribution on nonnegative counts (NB2 shape 1). This isolates the incremental value of estimating dispersion. Report the result separately, even if it reverses the conclusion drawn from Poisson.

**Original research question.** Compare the directed mean against pooled outside activity under Poisson, the original primary test. Repeat with separately calibrated NB2 shapes frozen for each specification. Include own-instrument and seasonal forecasts. Report all twelve model losses per symbol and date via the saved likelihoods and mark counts. Repeat the gain calculation excluding each target from scoring with all inputs retained. This checks concentration of the score. Removing an input would require a different model.

**Exploratory application.** Repeat the Apple-only binary test from DESIGN.md. Freeze both baseline coefficients, the calibration frequency and 20% cutoff. Report Brier, binary log loss, rates, errors and illustrative costs by date, by week and overall. State a split if logistic and NB2 trade places across weeks. A late choice of an alert threshold could bias its measured costs.

## Dependence and disclosure

Report the event-weighted estimate, equal-day mean and day wins. For count contrasts, resample synchronized 5-minute blocks within each observed session, 4,000 paired draws, seed 20261218. Keep the short final block. Include 1- and 15-minute sensitivity and the two individual weeks. These intervals condition on a specific calendar. Neighboring observations, instruments and days can share shocks. Never claim millions of independent observations, causal transmission, portfolio returns or reliable performance in other regimes.

Missing licensed March files affect reproduction of existing results. The future-week test addresses generalization separately. Release code, methodology and only permitted aggregates. Keep the input archives and granular outputs local.
