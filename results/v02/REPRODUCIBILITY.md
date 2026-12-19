# Execution record
- Primary full historical study: five depth-5 user-provided LOBSTER ZIPs.
- Synthetic fixture: 3 fixed seeds, 24,000 events each.
- Exploratory diagnostics: same input, fixed INTC holdout, common clock splits.
- 75 automated tests passed after final changes (see TESTS.txt).
- No raw or event-level derivative historical data included.
- The halt-interval logic and duplicate-symbol-day protection were strengthened
  after the primary run; the primary input contained no halts or duplicate
  dates/depth variants, so those changes do not affect the reported result.
- Primary and exploratory experiments were executed once against historical
  data; no claim of independent repeated historical reproduction.
- Build runtime: Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0.
- Full synthetic fixture rerun matched every output file byte-for-byte.
