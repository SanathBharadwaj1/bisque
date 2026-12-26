# When do recent fills improve a forecast?

[Two-page research note](../../paper/Bisque-Six-Weeks.pdf) · [Original design and amendment](NEXT_TEST.md) · [Daily likelihoods](evidence/daily.jsonl) · [All contrasts and diagnostics](evidence/summary.json) · [Binary forecast scores](evidence/binary.csv)

**Historical evaluation, December 2026.** The five-minute update reduced loss on 30 of 30 dates. The improvement came from assigning better probabilities to whether any fills occurred. Conditional on activity, the update made the distribution of the number of fills worse on every date. A simple trailing frequency beat the updated activity forecast. That last comparison was added after seeing the primary scores.

## What was fixed, and when

March, April and June 2025 informed the design. The July–December calendar, scoring implementation, primary comparison and descriptive rule were in a private draft before this scoring run. The public baseline is [9c1eb9a](https://github.com/SanathBharadwaj1/bisque/tree/9c1eb9a54e657441b257aafb41141501c91a6028). The [draft manifest](DRAFT-manifest.json) pins baseline dependencies, the private scoring overlay and the original design including amendment A. It records the baseline revision, not a commit of the overlay.

The data had already been acquired and replayed when the final input checksums were recorded. Cost estimates, volumes and quality checks were visible. Independent timestamping and methods review proposed in the draft did not occur. Prior access by others cannot be excluded. This is AI-assisted historical research. There is no claim of preregistration, external validation or an untouched prospective holdout.

The April and June rehearsal reproduced the prior ten-date report byte for byte. The 30-date analysis used the archived estimator unchanged, with no new-date fitting or exclusions. The four-symbol exports had already been replayed, so [an adapter](score_checked.py) verified the draft and cached grids before and after scoring. Two missing metadata fields were supplied from the 100 ms replay definition and vendor byte sizes. Counts and prices were unchanged. The only refit was the matched-penalty pooled Poisson control on March 3–5. The post-score benchmarks are identified separately below.

## Primary result

One observation is the number of executions against displayed orders on one resting side of one security in a 500 ms bin. Each session opens at 09:30 New York time and ends just before 16:00. All eight streams reset each morning. The first 240 bins initialize history. The next 46,560 bins per day include zeros. The four lag scales are 0.5, 2, 10 and 60 seconds. [Underlying count model](../../research/METHODS_V06.md)

For stream count $y_t$ and fixed-coefficient directed forecast $m_t$, set $D=2^{-0.5/300}$. Before observing bin $t$, predict

$$m_t^* = m_t (100 + A_t)/(100 + B_t), \quad A_{t+1}=D A_t+y_t, \quad B_{t+1}=D B_t+m_t.$$

Both accumulators start at zero. The denominator uses the unadjusted mean. Each forecast uses the archived stream-specific NB2 shape $r$, with variance $m+m^2/r$. The score sums marginal log probabilities across **all** bins and streams. Gain divides the difference in summed scores by the number of scored fills. Positive gain favors the update. Relative loss reduction divides gain by the baseline loss per fill.

| Week of 2025 | Scored fills | Gain per fill | Gain omitting week |
|---|---:|---:|---:|
| Jul 14 | 2,655,713 | +0.002412 | +0.001688 |
| Aug 11 | 2,554,495 | +0.002837 | +0.001633 |
| Sep 8 | 2,805,385 | +0.003475 | +0.001518 |
| Oct 13 | 4,259,080 | +0.001067 | +0.001961 |
| Nov 10 | 4,874,455 | +0.000554 | +0.002150 |
| Dec 8 | 3,864,485 | +0.001746 | +0.001787 |
| **All** | **21,013,613** | **+0.001779** | |

Loss fell from **0.741911 to 0.740132 nats per fill** (0.2398%). The protocol required positive pooled and omitted-week gains and five improving weeks. All six improved. Equal-date and equal-symbol gains were +0.002126 and +0.001236. These are descriptive checks. Six selected weeks provide little information about other regimes. Securities share shocks and neighboring intervals are dependent. Treating millions of fills as independent trials would understate uncertainty.

| Scored symbol | Fills | Gain per fill | Dates won | Share of net gain | Gain omitting symbol |
|---|---:|---:|---:|---:|---:|
| AAPL | 3,181,386 | +0.000902 | 19 | 7.67% | +0.001936 |
| MSFT | 1,743,519 | +0.000575 | 18 | 2.68% | +0.001888 |
| NVDA | 10,916,293 | +0.002713 | 30 | 79.20% | +0.000770 |
| QQQ | 5,172,415 | +0.000755 | 22 | 10.44% | +0.002114 |

The symbol omissions are post-score diagnostics. They retain every predictor. Excluding NVDA from scoring leaves 19 winning dates. This does not test retraining a three-symbol model.

## Where the update helps

Write $p=P(Y>0)$ and $f_+(k)=P(Y=k | Y>0)$. For zero the log score is $\log(1-p)$. For a positive count it is $\log p + \log f_+(k)$. The directed activity-only variant updates $p$ and retains the fixed positive-count law. Its gain of +0.006899 equals the binary component of the primary comparison. Updating positive sizes contributes −0.005119. Their sum before rounding gives the primary gain. These components cannot serve as separate replications.

| NB2 model | Fixed loss | 60 seconds | 300 seconds | 900 seconds | Activity only, 300 seconds |
|---|---:|---:|---:|---:|---:|
| Directed | 0.741911 | 0.740636 | 0.740132 | 0.740107 | 0.735013 |
| Pooled external | 0.741541 | 0.740549 | 0.740029 | 0.739996 | 0.735145 |
| Own security | 0.740982 | 0.740750 | 0.740240 | 0.740206 | 0.736183 |

The activity-only variants were exploratory in the draft. Each beat its own fixed and five-minute forecast on all 30 dates. The 60 and 900 second windows are sensitivities. Under full five-minute updating, pooled NB2 narrowly beat directed NB2 on 21 dates. There is no general victory for separate cross-security coefficients. Under Poisson, the five-minute directed model gained 0.000198 nats per fill against the matched pooled control, split into −0.000006 from daily totals and +0.000204 from timing.

**Residual calibration error matters.** Observed zero frequency was 67.69%, versus 60.64% fixed and 61.70% updated. The updated model overpredicted activity for AAPL, MSFT and NVDA and underpredicted it for QQQ. See `secondary → week → 0 or 300 → streams` in the summary for zero shares and ten randomized probability integral transform frequencies per side. A calibrated marginal forecast should approach 10% per decile. The random seed is 20261226 plus the numeric date.

## Additional benchmarks after inspecting the scores

Use the same 300-second decay, warm-up and session resets. Let $S$ be the discounted past number of active bins, $N$ discounted past exposure, and $E$ the discounted sum of past fixed activity probabilities. The trailing estimate is $(S+0.5)/(N+1)$. The odds alternative multiplies current fixed odds by

$$\frac{100+S}{100+N-S}\frac{100+N-E}{100+E}.$$

The first alternative ignores the current model forecast. The second keeps it and corrects recent activity errors. Neither estimates parameters on these dates. In both cases the conditional positive-count distribution stays fixed. The Brier score averages squared probability errors over 11,174,400 stream intervals. Binary loss uses the same denominator. Count loss uses scored fills.

| Activity probability | Binary log loss | Brier score | Implied count loss |
|---|---:|---:|---:|
| Fixed directed | 0.563438 | 0.191397 | 0.741911 |
| Five-minute update, activity only | 0.550465 | 0.185478 | 0.735013 |
| Trailing frequency | 0.518355 | 0.171601 | 0.717937 |
| Adjusted odds | 0.515302 | 0.170129 | 0.716314 |

Trailing frequency beat the original activity update every day. Adjusted odds beat trailing frequency every day. The incremental binary loss reduction against trailing frequency is only 0.59%. The count losses reuse the fixed positive-size distribution, so the trailing row is a simple **activity** benchmark, not a standalone count model. A fresh, independently reviewed test should compare the two probabilities directly, with weeks as the unit of stability and all symbols reported. No returns, latency advantage or queue profits were tested.

## Data and checks

The 120 unique XNAS.ITCH MBO files contained 1,239,422,242 records, 22,260,602 all-hours displayed executions and 21,416,937 regular-session executions. Removing 403,324 warm-up executions leaves the scoring sample. A fill counts once regardless of shares. One incoming order can generate multiple fills. Timing uses vendor receipt timestamps.

All raw tape hashes were checked again before scoring. The original replay matched a separate counter on 56,160,000 side-specific 100 ms cells and a separate reconstruction of the 09:35 best prices and sizes on every symbol-day. Each regular-session minute contained a record, which does not exclude shorter gaps. No receipt-time clamps or invalid or crossed regular-session books were reported. All 480,591 timestamp flags fell outside regular hours, with none on fills. The optional shadow queue produced 255,600 priority mismatches across simulated quotes and latency settings. Those limit simulation claims and are outside the observed count target.

A NumPy implementation reconstructed the history and likelihoods without importing the estimator or SciPy. It matched 3,720 daily symbol-level totals (maximum absolute difference below 0.00000001 nats). The source feed, shapes and fitted parameters are shared. This checks implementation agreement. Outside replication remains outstanding.

## Reproduce

From the repository root, no market data required for the first command.

~~~sh
python3 replication/six_weeks/verify.py
python3 -m unittest discover -s replication/six_weeks -v
~~~

The standard-library verifier checks all dates and variants, weighting, the activity identity, omission and weekly statistics, and diagnostic ranges. It cannot reconstruct forecasts from aggregates. Tests require project dependencies and a C++20 compiler.

For a licensed offline rerun, use the environment pinned in DRAFT-manifest.json, plus pandas 2.2.3, zstandard 0.25.0, IANA time zones and zstd. Use absolute private paths outside the clone. Prepare March 3–5 training grids as in [the development run](../CALIBRATION.md). Each weekly directory under RAW is named by Monday, e.g. 20250714. Include unmodified manifest.json, condition.json, metadata.json and 20 xnas-itch-YYYYMMDD.mbo.SYMBOL.csv.zst daily files, four symbols with mapped names and formatted prices and timestamps. Use full UTC dates from Monday to Saturday exclusive. Use fresh output paths and retain logs of unsuccessful runs.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
S=replication/six_weeks
python3 "$S/replay_split.py" "$RAW" "$MARCH" "$REPLAY"
python3 "$S/score_checked.py" "$MARCH" "$REPLAY/grid" "$REPLAY/lock.json" "$RUN"
python3 "$S/recount.py" "$REPLAY/grid" "$RUN"
python3 "$S/export.py" "$RUN" "$PUBLIC_CHECK"
python3 "$S/benchmarks.py" "$REPLAY/grid" "$PUBLIC_CHECK/binary.csv"
diff -ru "$S/evidence" "$PUBLIC_CHECK"
~~~

The new split-export helper was separately exercised on July 14 AAPL. Its two CSVs and diagnostic JSON matched the scoring inputs byte for byte after fixing symlink handling. The original 120-file replay used a separate batch runner. The extra minute-coverage audit is specific to that original run. Different exports, environments and numerical libraries can change bytes. Investigate any differences before interpreting a rerun. The source manifest checks local integrity and cannot prove the chronology of data access. Never publish raw files or fine grids.
