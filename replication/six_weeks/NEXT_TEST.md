# Proposed evaluation on unseen sessions

Draft for methods review, 26 December 2026. No registration or acquisition is implied. March, April and June outputs informed this design. All three months are development evidence.

## Question and calendar

Does a lagged five-minute correction reduce directed NB2 loss relative to the same fixed March model? The primary contrast holds the probability law, dispersion parameters and underlying forecasts constant.

Candidate rule for 2025 historical replication: Monday through Friday beginning on the second Monday in each month from July through December. Candidate weeks start July 14, August 11, September 8, October 13, November 10 and December 8. This gives six separated weeks, 30 dates and 120 instrument-days across AAPL, MSFT, NVDA and QQQ on XNAS.ITCH. Verify the regular-session calendar, license, cost and prior access before adopting these dates. If anyone used a candidate outcome to tune the study, stop and record a new calendar in a separate version before inspecting outcomes. Do not replace individual days after scoring.

## Before looking at outcomes

1. Have a reader critique the design. Finalize and independently timestamp a manifest containing all dates, this protocol, code revision, environment, model hashes, score definitions and exclusion rules. Record access history, amendments, expected cost and permissions. Lock a new-date scoring script and its tests against development fixtures before obtaining the inputs.
2. Preserve March estimates, including the archived directed NB2 shapes. Use the original bid and ask execution definition, 500 ms bins from 09:30 to 16:00 New York, full session history reset, 240 warm-up bins and all 46,560 later bins. Update on completed bins only, including warm-up, with 100 pseudo-fills and a 300 s half-life as defined in [the retrospective check](CALIBRATION.md). No tuning during the run.
3. Run the full calendar once. Require intact source hashes, session and symbol matches, 100 ms count conservation, synchronized grids and successful replay checks. Report any failure, retain all logs and withhold the complete-study verdict until resolved. Preserve a record of every rerun.

## Analysis and interpretation

Primary gain is the sum of adaptive minus fixed log probabilities over the eight streams and all scored bins divided by total scored fills. Positive favors adaptation. Report the pooled result, each week, daily wins and every leave-one-week-out result. Call the pattern consistent only if pooled gain and every omitted-week estimate are positive and at least five weeks improve. Otherwise report mixed or unfavorable evidence. This is a descriptive consistency criterion. Six weeks support limited inference about future market conditions.

Secondary analyses include matched pooled versus directed Poisson under identical updating, adaptive pooled and own versus adaptive directed NB2, equal-symbol and equal-date weights, and the daily-total and timing split. Report observed and predicted empty-bin shares and randomized PIT deciles by week and stream. Use the same seeds as the historical check. Report 60 s and 900 s as sensitivities only. Distinguish an improvement in fit from a change in trading performance. No returns are tested.

## Draft amendment A · after reusing the April and June sessions

Keep the primary question, calendar and descriptive rule unchanged. The 2025 weeks are candidates. Portal estimates of their volume and price were inspected for affordability. No prespecified day should be removed in light of those estimates. Do not pool an incomplete pilot with a later complete test without reporting all information seen in advance.

For directed, pooled and own NB2 models add a secondary two-part forecast. Let p be the fixed NB2 probability of a positive count and q its five-minute adjusted counterpart. Assign probability 1−q to zero. Assign q times the fixed conditional count probability to each positive outcome. Only the probability of activity changes. Report all three models, irrespective of performance. For directed, report gain against fixed and full updating, daily wins and weekly signs. The first gain is exactly the binary component of the existing contrast. The second is the negative of the conditional positive-count component. Count neither as independent confirmation. The component analysis and the choice of five minutes both used prior results. Treat the new model as exploratory until a fresh evaluation, and retain the original primary even if the two-part model wins.
