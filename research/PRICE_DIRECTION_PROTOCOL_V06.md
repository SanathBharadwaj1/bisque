# Separate price-direction diagnostic (validation week only)

Specified after replay began but before inspecting validation forecasting
or direction scores. This is an additional exploratory research
question, not the locked primary contrast or a strategy-backtest.
Use only 500 ms decision-grid timestamps with valid books; require
continuity and all endpoint book states valid, otherwise fail closed.
Predict sign of next midpoint change (down, flat, up), without trading
cost or execution claim. Drop first ten grid rows to permit 5 s history.
Fit per-symbol three-class ridge softmax on March 10–11, check March
12–14. Standardization fitted exclusively on calibration data.
Four models: book, own, pooled external, directed cross. Book features:
order imbalance, log spread and displayed depth, microprice adjustment,
past 0.5/1/5 s midpoint returns. Own additionally includes 1/5 s
lagged visible execution-count imbalance/total and frozen within-symbol
mean intensity imbalance/total. Pooled and directed both add two features
from the corresponding frozen v0.5 mean model (log ask-to-bid intensity
ratio and log total intensity). All predictors observable strictly before
the next interval; no price labels in intensity model fitting. Ridge
0.001, optimizer analytic gradient. No date or feature selection on
March 12–14. Report paired log loss, multiclass Brier score, accuracy,
class balance and synchronized 5-minute conditional block interval.
Do not claim causal effect or tradable edge, even if log loss improves.
