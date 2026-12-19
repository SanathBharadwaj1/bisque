# Reproducibility record

- Historical primary and exploratory multiscale pipelines each rerun
  independently with the same input hashes and fixed thread settings;
  every generated CSV and metadata file matched byte-for-byte.
- Historical 1 ms and 50 ms AAPL sensitivity experiments executed once.
- Six synthetic recovery simulations completed; continuous time-rescaling
  diagnostics generated. Exact and discretized mechanisms labeled.
- 97 tests pass in the final source tree, including original v0.1/v0.2
  tests and new likelihood, gradient, stability, chronology, recovery,
  brute-force empty-bin accounting, and compensator checks.
- Figure and report generation use only aggregate output tables.
- No raw market or event-level market-derived data in the archive.
- Conditions: one observed trading day, no cross-date replication. Rerunning
  the same bytes verifies computational reproducibility, NOT independent
  statistical replication. Floating-point output may differ across
  platforms, BLAS implementations and SciPy versions.
- Runtime: Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, matplotlib 3.10.8.
