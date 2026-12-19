# Bisque 0.1 — fixed experimental protocol

## Research question
Does conditioning a finite-horizon inventory-aware quoting policy on the previous
aggressor direction improve risk-adjusted performance versus an otherwise identical
policy calibrated without that signal?

This is a controlled synthetic-market experiment, NOT evidence of executable
profitability. Real exchange sample files are not bundled and no historical
calibration has been performed. This design deliberately prioritizes testable
model mechanics over a visually impressive but unvalidated trading app.

## Primary comparison, fixed before first experiment
- Primary metric: terminal net liquidation P&L minus sum of running quadratic inventory penalties.
- Primary contrast: conditional DP minus pooled DP in the baseline synthetic regime.
- Fixed seed ranges: training paths seeds 11000–11199; evaluation 21000–21499
  (500 separate 80-round paths in each regime). All policies use the identical tape
  within a path. Stress regimes reuse the same seeds, but not the baseline tape.
- Fit joint categorical probabilities using additive smoothing 0.05. No test
  path may enter fitting, and parameters are not re-tuned after results.
- Paired nonparametric bootstrap at whole-path level, 2,000 resamples with seed 81000.
  Report 95% percentile intervals; these measure Monte Carlo uncertainty within
  the simulator, not market uncertainty or research selection bias.
- Secondary: net terminal P&L, utility, fill count, max inventory, average fill
  immediate markout, 5th percentile P&L, probability of negative P&L.
- Policies: abstain, fixed one/two tick quotes, heuristic inventory skew,
  pooled finite-horizon DP, conditional finite-horizon DP.
- Stress regimes (fixed ex ante): stronger adverse selection, lower liquidity,
  higher signal persistence, reverse-persistence. Only baseline training is used.
- No claims of superiority outside specified models, regardless of the outcome.

## Hypotheses
H1: lagged trade direction carries information about next midpoint movement.
H2: conditional policy improves baseline expected utility relative to pooled DP.
H3: improvements can deteriorate under distribution shift; examine rather than
assume robustness.

## Version 0.1 execution model
Prices are integer ticks, portfolio quantity integer lots, cash in tick-lot units.
Background liquidity replenishes at 1, 2 and 3 ticks from the exogenous reference
mid; two units each side each level. Agent quotes at most one unit per side.
Price-time priority applies to actual order matching. Each decision round cancels
agent orders then refreshes background and agent quotes. An exogenous one-sided
marketable limit order sweeps through a sampled depth, with quantity 2*depth+1.
There is also a no-aggressor event. The external mark subsequently moves by
-1,0,+1 ticks, correlated with aggressor direction. The previous aggressor sign
is the sole predictive input; no future signals or latent variables are exposed
to the strategy. At each round other background orders are reset. This is not a
real exchange or a full queue-reactive/Hawkes model.

The finite-horizon DP exactly models that simplified execution law, with
estimated transition probabilities. The independent order book simulator verifies
the algebraic fill/reward transition. Every strategy shares execution costs,
inventory limits and liquidation convention. No order is transmitted externally.

## Acceptance gates
1. Match price priority, FIFO, partial execution and cancel behavior with unit tests.
2. Verify ledger cash and inventory identities, price-time conservation, and
   exact equivalence of the closed-form fill transition and order book execution.
3. Validate DP against exhaustive enumeration for a small horizon.
4. Reproduce experiment with fixed seeds and report every prespecified regime.
5. Include methodological weaknesses and negative results without suppressing them.

## Out of scope for 0.1
Latency calibration, variable background queues, endogenous impact, live data,
real market trading, Hawkes calibration, Heston models, multi-venue routing,
and historical counterfactual strategy performance. These are future research
questions, not features we claim to have shipped.
