# Running the retrospective calibration experiment

The [July–December evaluation](six_weeks/README.md) now reports all 30 dates from the proposed calendar. The earlier work below informed the design.

The [calculation plan](CALIBRATION_PLAN.md) follows inspection of the original results. Use these sessions for development only. The [original design](NEXT_TEST.md) records the proposed test.

## Public weighting check

Run with Python 3.10+ and the existing likelihood table. Equal-fill loss is the negative sum of log probabilities divided by the total number of fills. For an equal-date or equal-security comparison, compute the same ratio separately in each group, then average those ratios. Each date is also omitted in turn while retaining all predictors.

~~~sh
python3 replication/calibration_report.py
~~~

## Local analysis with licensed inputs

Prepare [replay files](README.md#reproduce-from-licensed-data) and install the scientific Python dependencies. Each directory must supply SYMBOL_YYYYMMDD files ending in .counts.csv, .grid.csv and .diag.json. Use March 3–5 for training and April 7–11 plus June 2–6 for scoring, all in 2025. Use a new output directory under the ignored data/local path. Keep all inputs, fitted parameters and generated tables private.

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 replication/calibrate.py MARCH_GRID_DIR LATER_GRID_DIR data/local/adaptive
python3 replication/calibration_report.py data/local/adaptive
python3 replication/checks/rescore_calibration.py LATER_GRID_DIR data/local/adaptive
~~~

The first command compares the original forecasts with a lagged activity adjustment. The pooled lag averages six normalized external streams. A pooled coefficient w corresponds to six weights w/6. The new fit uses the matrix λPᵀP for expansion P so the external contribution to the squared norm is w²/6. Only the Poisson comparison uses the refitted control.

The second command checks score keys, denominators, historical scores, decomposition identities and histogram totals. The randomized probability integral transform for a discrete outcome y is P(Y < y) + U P(Y = y). The models share uniform draws with seed 20261226 plus the integer date. The report gives the sum of absolute deviations of the ten decile shares from 0.1. A marginal histogram alone cannot establish conditional calibration.

The last command reconstructs the forecasts from count grids and saved parameters. It uses a separate streaming loop and log-probability recurrences to check the likelihoods. It shares the same inputs and fitted parameters, so the test covers scoring only.
