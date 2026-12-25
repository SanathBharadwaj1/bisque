# Can a better count distribution identify bursts before they happen?

This is an exploratory reanalysis of a known sample. The README already groups Apple bins at ten executions after the fact. Here the forecast must assign a probability to that event before the bin. These choices were written down before computing the new comparison, after seeing the original count study. This local file is not an external registration.

* Use AAPL regular sessions, March 10–14, 2025. Use both sides of the book, retaining empty bins. For each 500 ms bin after 120 seconds, forecast at least ten Nasdaq visible execution marks in total. Treat each interval equally. No decisions use the current bin.
* Use the archived own-instrument lagged mean, fit March 3–5. Compare Poisson, independent side-specific NB2, an empirical frequency, and logistic regression with intercept and one predictor, log of total expected count. Fit the last two benchmarks on March 10–11 only, also the dates used to calibrate the archived NB2 shapes. Freeze all parameters for March 12–14.
* Primary comparison here is NB2 versus logistic Brier score, lower is better. Show Poisson for comparison. Report daily and overall Brier, mean forecast, base rate and binary log loss. No model is selected using the evaluation days.
* For an illustrative alert decision, assign a false alarm cost of 1 and a miss cost of 4. Correct decisions cost zero. Alert at probability at least 0.20. Compare costs per 1,000 bins, including never alert. This is an assumed preference, with no connection to fill probabilities or money.
* No inference about other dates from treating intervals as independent. Report a defeat as a defeat. Future evaluation uses a separate frozen protocol.
