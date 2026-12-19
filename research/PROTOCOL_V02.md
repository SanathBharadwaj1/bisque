# Bisque 0.2: market microstructure validation

Before running the new experiment, lock the following protocol. Version 0.1
remains intact in the top-level results directory.

1. Ingest actual LOBSTER message and post-event orderbook files, paired by
   session. Do not distribute raw licensed inputs. Record SHA-256 provenance,
   event counts, timestamps, price units and invalid rows. Synthetic fixtures
   are separately tagged and must never be presented as market observations.
2. Infer direction of the midpoint change over h=20 subsequent orderbook
   events. Include a flat class; exclude invalid quotes and halts in the
   lookback/forecast window. Features use only records through decision t.
3. Compare a smoothed class-frequency prior, top-of-book imbalance and weighted
   midpoint, and a multifeature ridge-regularized multinomial logistic model.
   Feature sets fixed before test. Training is chronological first 60% of each
   session; validation next 20%; test final 20%. Purge each split's final h
   events, fit scaling on training only, choose L2 strength from [.001,.01,.1,1]
   by validation log loss; then refit using the training+validation examples.
   Close to split boundaries this is an event-index gap, not an independent day.
4. Primary metric: paired difference in test multinomial log loss, full model
   minus imbalance baseline. Lower is better. Test rows sampled at stride 1;
   labels overlap. Resample contiguous 200-example blocks separately within each
   session with replacement, 1,000 replicate draws. Report percentile interval
   and note limited dependence control and same-session evaluation. Secondary
   metrics: Brier, accuracy, and ordinal probabilities. No live P&L claim.
5. Event-rate model estimates competing Poisson cause-specific intensities for
   add/cancel/visible execute by resting side plus other events. State is prior
   best-quote imbalance in three bins. Use exposure time in seconds, not event
   counts alone. Shrink state-specific estimates toward pooled rates with 0.5
   seconds equivalent exposure. Compare conditionally estimated and pooled
   test event log likelihood per usable event. This is a working intensity
   model, not a verified Poisson process.
6. Shadow quote execution sensitivity. Post one hypothetical lot/share at
   observed best bid or ask after 0, 5 or 25 ms delivery delay; leave it active
   for 100 ms plus equal cancel delay. Queue ahead at activation = displayed
   depth. Compare no cancellation credit with optimistic cancellation credit.
   Visible executions alone can fill the shadow order; hidden executions do
   not. Censor locked, crossed, unobservable or outside-depth states. Quotes
   from every 100th test-region event (both sides), no overlapping fills are
   aggregated as portfolio P&L. Report all statuses, per-mode fill rate
   (denominator all attempted quotes), paired discrepancy and filled-order
   markouts after 20 events where observable. These are model-dependent shadow
   fills, NOT rigorous real-world bounds or executable backtests.
7. For the reproducible synthetic fixture experiment use three independent
   seeds (43001,43002,43003), 24,000 messages per session, one common data
   generating mechanism. Fixture price/quantity events are coherent but
   stylized; meaningful as implementation validation, not market evidence.
8. Real-data gate: no historical results until actual market-origin inputs are
   received and source is verified. Multiple ticker files from one date do not
   establish cross-date generalization. Add future date/session holdout before
   making empirical claims of generalization.

**Pre-experiment smoke-test amendment:** a 2,500-event fixture test showed a degenerate all-flat target due to accumulating book depth. Before the full run, fixture arrivals/cancellations were rebalanced and training now rejects missing target classes. Weighted midpoint offset is expressed in basis points to preserve spread information. The primary contrast, data splits, seeds, model selection grid and test procedure remain unchanged.

**Historical input choice before model fitting:** use exactly the five user-provided full-day depth-5 archives (AAPL, AMZN, GOOG, INTC, MSFT on June 21 2012). Depth variants of the same symbol-day are not additional independent data. SPY depth 30/50 is a separate approximately one-hour feed, excluded from the primary pooled experiment. No individual raw market records or per-event derived predictions are included in the public-ready artifact. The synthetic generator was also amended before the full run to keep at least one resting order on both sides; the second smoke test showed all three labels represented.
