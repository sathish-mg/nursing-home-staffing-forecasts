# Project record: protocol, decisions and results log

The working record kept during the project (7 to 8 December 2026), lightly edited to remove local machine details. The paper is in `paper/`; dates and amendments here are the evidence for the protocol it describes. References to `README.md` in code and in `LOCK.md` mean this file. `results/` holds the clean replication (the paper's main result); `results/first_run_leaky/` holds the first, locked run.


Started 7 Dec 2026. Goal: an open forecasting benchmark and paper on CMS Payroll Based Journal (PBJ) daily
nurse staffing and census data, with Amazon Chronos-3 as the baseline to beat. 

## Decisions (7 Dec 2026)

- If the week-2 gate fails (nothing gets within reach of Chronos-3 on validation data), stop and report.
- The paper includes how staffing moves after a change of owner, written with empathy and facts.

## Facts checked (7 Dec 2026)

- Chronos-3 model card: training cutoff 2025-01-15; fine-tuning "coming soon". Chronos-2 can be fine-tuned
  and its paper says static covariates are not supported.
- data.cms.gov refuses requests from this network (India): HTTP 403 "Access Denied" on the catalog, the
  dataset page and the data API. PBJ dataset id on the data API: `7e0d53ba-8f02-4c66-98a5-14a1c997c50d`.
- No paper forecasting staffing or census on PBJ was found in two web searches (not a direct search of
  arXiv, Hugging Face or SSRN).

## Data (downloaded 7 Dec 2026)

All files come from the catalog at https://data.cms.gov/data.json, fetched on a US machine. `data/raw/manifest.tsv` lists
every file: source URL, raw size, row count and sha256. PBJ daily nurse staffing covers 38 quarters, 2017Q1 to 2026Q2,
with 12,135 to 15,058 facilities a quarter (2020Q1 is the low: CMS did not require submission that quarter).
The facility information pages under data.cms.gov/provider-data refuse scripted requests even from the US, so bed counts
and ownership type come from the SNF cost reports, Long-Term Care Facility Characteristics and SNF Enrollments instead.

## Protocol, fixed before any model was run (7 Dec 2026)

**Cleaning.** A day with zero total nurse hours, or a census of zero or less, is treated as missing. Days absent from the files are missing.

**Splits by target date.** Train: to 31 Dec 2023. Validation: 2024. Test: 2025Q1 to 2026Q2. Chronos-3's stated training cutoff
is 15 Jan 2025, and CMS published every quarter from 2024Q4 onward after that date. The test set is read once, after the lock.

**Tasks.**
- Daily: forecast each of the next 28 days from the first of each month, for census and for total nurse hours.
- Quarterly: from each quarter end, forecast the next 1 to 4 quarters of mean daily census, nurse hours per resident day
  (quarter hours / quarter resident days) and contract share of nurse hours.

**Eligibility.** Daily: at least 365 observed days in the 730 before the origin and at least 80% of the horizon observed.
Quarterly: at least 8 observed quarters before the origin (a quarter is observed when 60 or more of its days are).

**Metric.** Primary: scaled quantile loss over quantiles 0.1 to 0.9 (pinball loss divided by the in-sample error of a naive
forecast: 7-day seasonal naive over the last 365 days for daily tasks, previous-quarter naive for quarterly tasks), averaged
over facility-origin-horizon items. Secondary: MASE of the median, weighted quantile loss, 80% interval coverage.
Intervals: bootstrap over facilities.

**Amendment, 7 Dec 2026 (after the naive baseline only, before any model comparison).** For contract share the primary
metric is weighted quantile loss (total pinball loss / total absolute actual value), not scaled quantile loss. Reason: many
facilities use almost no contract staff, so their scale is near zero; under the naive forecast the top 1% of items carry 49.5%
of the scaled loss (4.6% to 8.2% for the other four task-targets).

**Gate (validation data only).** The reference is the best Chronos-3 size on each of the five task-targets, run with the
library defaults and with any variant that helps it (covariates, context length). Candidates are models this project can
train: pooled boosted trees and fine-tuned Chronos-2. PASS: a candidate beats the reference on at least one task-target with
the 95% interval of the loss ratio below 1. NEAR: the best candidate is within 5%; report to the author for a decision.
FAIL: otherwise; stop and report. The gate uses a fixed random sample of 2,000 facilities (seed 0).

## Gate result (7 Dec 2026): PASS

Validation data, 2,000-facility sample, all Chronos-3 sizes (tiny to large) and variants run. Full table: `results/scores_val.md`.
Ratio of the candidate's loss to the reference's (95% interval, bootstrap over facilities); below 1 favours the candidate.

| Task-target | Candidate | vs best single Chronos-3 setup | vs best Chronos-3 variant at each horizon |
|---|---|---|---|
| Quarterly census | trees + attributes, trained from 2021Q2 | 0.958 (0.943, 0.974) | 0.979 (0.966, 0.992) |
| Quarterly hours per resident day | trees + attributes | 0.952 (0.939, 0.965) | 0.969 (0.958, 0.980) |
| Quarterly contract share (WQL) | trees | 0.948 (0.930, 0.966) | 0.971 (0.954, 0.988) |
| Daily nurse hours | trees, 40% of training rows | 0.988 (0.985, 0.991) | n/a |
| Daily census | trees | 1.020 (1.017, 1.022): Chronos-3 wins | n/a |

Notes: the per-horizon reference is chosen with hindsight on the same validation data, which favours Chronos-3. Larger Chronos-3
sizes did not help on quarterly tasks (tiny and mini were best); large was best only on daily nurse hours. Calendar covariates
gave Chronos-3 no gain. Fine-tuned Chronos-2 small was worse than zero-shot Chronos-3 on every task. The trees' 80% intervals
cover 76% to 79%. Margins are 1% to 5%: statistically clear, practically small. Step 5 aims to widen them.

## Step 5 progress (7 Dec 2026): stacking widens the margin

Stacked model = the same trees plus Chronos-3's own quantile forecasts as features (tiny on the quarterly series, mini on the
daily series aggregated to the quarter). Validation, same 2,000-facility sample:

| Task-target | Stacked vs best Chronos-3 variant at each horizon | Stacked loss | Best single Chronos-3 setup |
|---|---|---|---|
| Quarterly census | 0.953 (0.942, 0.962) | 0.758 | 0.813 |
| Quarterly hours per resident day | 0.943 (0.932, 0.953) | 0.751 | 0.812 |
| Quarterly contract share (WQL) | 0.940 (0.918, 0.962) | 0.347 | 0.377 |

It is ahead of Chronos-3 at every horizon, 1 to 4 quarters.

**Further step-5 results (7 to 8 Dec 2026, validation, same sample).**

| Question | Result |
|---|---|
| Stacking on daily total hours (Chronos-3 mini forecasts as features) | 0.983 (0.980, 0.985) vs Chronos-3 large; was 0.988 with larger trees alone |
| Stacking on daily census | 1.010 (1.008, 1.013) vs Chronos-3 base: Chronos-3 still wins by 1% (trees alone lost by 2%) |
| Chronos-3 embeddings (tiny, quarterly and daily views, 32 components each) on top of the stacked model | census 0.946 vs 0.953; hours per resident day 0.945 vs 0.943; contract share 0.943 vs 0.940. No consistent gain: left out of the model, reported as an ablation |
| Embeddings without the forecasts | 0.967 / 0.968 / 0.970: about the same as trees with attributes; the forecasts carry more than the embeddings |
| Calibration with a free offset per quantile | Coverage 0.81, but shifts the median: hours per resident day worsens from 0.943 to 0.952 |
| Calibration re-centred on the median (spread only) | Census 0.951, coverage 0.813; hours per resident day 0.943, coverage 0.818; contract share 0.941, coverage 0.780 (0.810 without) |

Decision for the model: stacked trees with attributes; spread-only calibration for census and hours per resident day; no
calibration for contract share; no embeddings.

Last pre-lock checks (8 Dec 2026): spread-only calibration on the daily tasks gives coverage 0.81 and 0.80 with the loss
unchanged (census 1.009 vs Chronos-3 base, total hours 0.982 vs Chronos-3 large). Three other tree settings (slower
learning rate with 1,200 rounds; 31 leaves; 255 leaves) moved the loss by 0.2% or less either way: defaults kept.
TimesFM 3 (331M parameters, zero-shot) is behind Chronos-3 on all five task-targets: 1.024 and 1.033 on the daily tasks,
1.16, 1.08 and 1.32 on the quarterly ones.

A note for the paper: Chronos-3's forecasts depend slightly on which series share a batch (its cross-series learning), so
runs on every facility differ a little from runs on the 2,000-facility sample. The scoring script keeps the two apart.

**Prior-work search (7 to 8 Dec 2026).** No forecasting benchmark on the PBJ files was found on arXiv, Hugging Face, Kaggle
(raw copy only) or GitHub (one portfolio project: 7-day contract hours, New York). The closest forecasting paper, Jiang, Li
and Kong (Health Care Management Science, 2026), uses one year of assessments from three Indiana facilities. Stacking a
pretrained forecaster into trees is prior art (ChronosX; Chronos with LightGBM residuals), so the method is not claimed as new.
A staggered difference-in-differences study of ownership changes and staffing exists (J Am Med Dir Assoc 2025;26(5):105530:
census +2.36 residents, staffing -0.07 hours per resident day); the ownership section must cite and compare with it.

## Test result, every facility (8 Dec 2026; the one run under `LOCK.md`)

Test targets 2025Q1 to 2026Q2, every facility with enough history (14,601 facilities quarterly, 14,649 daily). Ratio to the
Chronos-3 reference chosen on validation, 95% bootstrap interval over facilities; below 1 = better than Chronos-3.
File: `results/scores_test_all.md`. The local machine lost power at 01:46 UTC during the run; files written before then were
checked (all load) and only the unfinished jobs were rerun with the same commands (`test_resume.sh`, `logs/test_run.log`).

| Task | Final (stacked) | Trees (no pretrained model) | Validation, final | Claim |
|---|---|---|---|---|
| Quarterly census | **0.948 (0.945, 0.950)** | 0.983 (0.980, 0.987) | 0.951 | H1 part 1: holds |
| Quarterly hours per resident day | **0.962 (0.959, 0.965)** | 0.989 (0.986, 0.992) | 0.943 | H1 part 2: holds |
| Quarterly contract share (WQL) | **0.947 (0.941, 0.953)** | 1.000 (0.995, 1.006) | 0.940 | H1 part 3: holds |
| Daily total nurse hours | **0.985 (0.984, 0.986)** | 0.995 (0.994, 0.997) | 0.982 | H2: holds |
| Daily census | 1.023 (1.022, 1.024) | 1.032 (1.031, 1.033) | 1.009 | H3: Chronos-3 ahead, as expected |

**H1, the main claim, holds**: all three quarterly ratios and their intervals are below 1. **H2 holds** as well (result in
13:38 UTC 8 Dec 2026): on daily total nurse hours the final model beats Chronos-3 large, the reference chosen on validation,
by 1.5% with the interval below 1 (coverage 0.814 against 0.827); the gain is small, as on validation. The margin on hours per resident
day is smaller than on validation (3.8% against 5.7%). The trees alone beat Chronos-3 on census and hours per resident day
and tie on contract share, so most of the gain on contract share comes from combining the two. Interval coverage of the
final model is 0.821 (census), 0.821 (hprd), 0.843 (contract share) against a nominal 0.80; Chronos-3 over-covers (0.85 to
0.89). By horizon (final / reference): census 0.970, 0.933, 0.947, 0.944 at h=1 to 4; hours per resident day 0.948, 0.952, 0.968, 0.989, so the gain on hprd shrinks with horizon while the gain on census is larger beyond one quarter.

## Ownership-change analysis: specification (8 Dec 2026, written before any result was computed)

**Question.** After a recorded change of owner, how do census, nurse hours per resident day and contract share of hours move,
relative to what a forecast made just before the change expected?

**Events.** Every row of the CMS SNF Change of Ownership file with an effective date inside the panel, all change types.
An event is dropped if the same facility has another recorded change in the 8 quarters before it.

**Design.** Event quarter e holds the effective date. The forecast origin is e - 1, so horizons 1 to 4 are quarters e to e + 3
(quarter e is partly under the old owner). For each event and horizon: error = actual - median forecast. The same error is
computed for comparison facilities: same state, same origin, no recorded change from 8 quarters before to 4 quarters after the
origin (national if a state has fewer than 5). Effect = event error - mean comparison error. This removes shocks common to a
state and quarter (the pandemic, wage changes) and any bias of the forecasting model.

**Placebo.** The same calculation from origin e - 5, whose four targets all fall before the change. A non-zero placebo means
facilities that are about to change owner were already diverging, and the post-change numbers must be read against it.

**Counterfactual model.** Only forecasts for targets the model was not trained on: Chronos-3 (tiny, quarterly series) for every
period; the stacked model for 2024 and, after the lock, 2025Q1 to 2026Q2. Test-period events are added only after the lock.

**Reporting.** Natural units (residents and % of pre-change census; hours per resident day; percentage points of contract
share), with 95% intervals from a bootstrap over event facilities. Also the share of events whose actual falls outside the 80%
forecast interval, against the comparison facilities. Secondary: by period and by buyer type where the public file records it.
Aggregates only: no facility or owner is named. The analysis describes staffing against expectation; it cannot show resident
outcomes, the reasons for a sale, or what the previous owner would have done.

## Ownership-change analysis: first result (8 Dec 2026, targets to 2024Q4 only; test-period events not yet included)

Counterfactual: Chronos-3 tiny on the quarterly series, every origin, all facilities. 2,864 to 3,427 events per event time.
Effect = event error - same-state comparison error; 95% intervals in brackets. File: `results/ownership_chronos-3-tiny-all.json`.

| Quarter from change | Census, % of pre-change level | Nurse hours per day, % | Hours per resident day | Contract share, points |
|---|---|---|---|---|
| -4 | -0.2 (-0.4, +0.1) | +0.3 (0.0, +0.7) | +0.011 (0.000, +0.022) | +0.1 (-0.1, +0.3) |
| -1 | -0.3 (-0.8, +0.2) | -0.5 (-1.1, 0.0) | -0.023 (-0.038, -0.007) | +0.1 (-0.4, +0.4) |
| 0 | +0.2 (-0.1, +0.5) | -0.9 (-1.4, -0.3) | -0.052 (-0.068, -0.037) | -0.4 (-0.7, 0.0) |
| +1 | +2.6 (+2.2, +3.1) | +1.4 (+0.7, +2.1) | -0.070 (-0.089, -0.052) | 0.0 (-0.4, +0.4) |
| +2 | +4.7 (+4.1, +5.4) | +2.9 (+2.2, +3.7) | -0.092 (-0.111, -0.073) | -0.4 (-0.8, +0.1) |
| +3 | +5.8 (+5.2, +6.5) | +3.9 (+3.1, +4.7) | -0.097 (-0.117, -0.079) | -0.5 (-1.0, -0.1) |

Reading: three quarters after a change of owner, facilities hold about 6% more residents than expected and schedule about 4%
more nurse hours, so hours per resident fall by about 0.1 (average level is near 3.8). Hours dip slightly in the quarter
before and the quarter of the change. Same sign in 2019, 2020-21 and 2022-23; 2024 has only first-quarter events at +3
(162) and shows no clear effect. Close to the published difference-in-differences estimate (+2.36 residents, -0.07).
Limits: the file holds one change per facility for all but two, so earlier changes may be missing; total hours use the
product of two median forecasts; nothing here measures resident outcomes.

## Ownership-change analysis: buyer types (specification, 8 Dec 2026, written before any group result was computed)

**Source.** The buyer of each change is the `ASSOCIATE ID - BUYER` in the Change of Ownership file. Its owners are the rows
with that associate ID in the 48 monthly SNF All Owners snapshots (Sep 2022 to Nov 2026, which carry `PRIVATE EQUITY COMPANY`
and `REIT` flags) and in the Change of Ownership Owner Information file. An owner counts if its association date is no later
than one year after the effective date (later owners belong to a later deal).

**Groups** (a buyer can be in more than one): private equity (any counting owner flagged private equity); REIT; investment
firm; created for the acquisition; non-profit (a non-profit owner and no for-profit owner); for-profit (any for-profit owner);
not classified (no counting owner found). Each group runs the same design as above with the Chronos-3 tiny counterfactual on
pre-2025 and test targets. Groups with fewer than 30 events at a horizon are not reported.

**Reading.** The private-equity flag is filed by the owners themselves and is sparse (192 owner rows in the Nov 2026
snapshot), so this group is "buyers with an owner flagged private equity", a lower bound on private-equity involvement, not
all of it. Group differences describe these buyers' facilities, not the effect of an owner type; no group is a random draw.
Aggregates only.

## Ownership-change analysis: with test-period changes and by buyer type (8 Dec 2026, after the lock)

**All changes, pre-2025 and test targets** (Chronos-3 tiny counterfactual; `results/ownership_chronos-3-tiny-all_pretest+test.json`).
At quarter +3: census +5.7% (+5.0, +6.3); nurse hours per day +3.6% (+2.8, +4.3); hours per resident day -0.101
(-0.118, -0.084), -1.6%; contract share -0.3 points (-0.7, +0.1). Placebo at -1: census -0.4% (-0.8, +0.1), hprd 0.0%.
In absolute residents the placebo is small but not zero (-0.35 to -0.87 residents at -4 to -1); in percent it is not
distinguishable from zero. Total hours: the mean in hours is pulled by large facilities and is negative at -1 to +1
(-5.1 to -1.4 hours a day) while the percent change is near zero to positive; both are reported.

**Changes in 2025-26 only, two counterfactuals** (378 changes at +3). Our stacked model (`final-all`) and Chronos-3 tiny
agree: census +3.8% (+2.2, +5.4) and +4.5% (+2.8, +6.3); hours per resident day -2.4% (-3.5, -1.4) and -2.3% (-3.5, -1.1);
contract share +1.0 points (+0.2, +1.8) and +1.1 (+0.2, +1.9); nurse hours +1.1% (-0.4, +2.5) and +1.3% (-0.3, +3.1).
So in 2025-26, residents rose after a change but nurse hours did not clearly follow, and contract use rose, unlike earlier
years. Placebo for 2025-26 changes is only estimable for 41 changes (needs an origin five quarters earlier inside the test
forecasts) and is uninformative.

**By buyer type** (specification above; quarter +3; Chronos-3 tiny counterfactual, all periods):

| Buyer | changes | n at +3 | Census | Nurse hours | Hours per resident day | Contract share, points | Placebo -1: census | Placebo -1: hprd |
|---|---|---|---|---|---|---|---|---|
| Private equity flagged | 83 | 60 | +3.1% (+0.2, +6.0) | +0.2% (-3.1, +3.2) | -2.0% (-5.8, +1.7) | -1.60 (-4.46, +1.00) | -1.6% (-5.1, +2.2) | +3.4% (+0.6, +6.4) |
| REIT | 472 | 302 | +1.2% (-0.4, +2.8) | +1.0% (-1.0, +3.1) | -0.2% (-1.7, +1.3) | -1.08 (-2.16, -0.01) | -0.6% (-2.2, +0.9) | +0.7% (-1.0, +2.4) |
| Investment firm | 304 | 193 | +0.7% (-1.0, +2.4) | -0.1% (-2.2, +2.1) | -0.5% (-2.3, +1.6) | -0.72 (-1.84, +0.38) | -3.6% (-5.0, -2.2) | +2.7% (+0.6, +4.8) |
| Created for the acquisition | 1,558 | 1,026 | +6.3% (+5.3, +7.4) | +4.3% (+3.2, +5.4) | -1.5% (-2.3, -0.6) | -0.31 (-1.01, +0.40) | -0.5% (-1.4, +0.3) | +0.2% (-0.5, +1.0) |
| For-profit | 2,690 | 1,794 | +5.1% (+4.4, +5.8) | +2.8% (+1.9, +3.7) | -1.8% (-2.4, -1.2) | -0.70 (-1.21, -0.17) | -0.5% (-1.1, +0.1) | -0.1% (-0.6, +0.5) |
| Non-profit | 128 | 77 | +1.5% (-3.0, +5.9) | +0.3% (-3.8, +4.7) | -0.6% (-3.8, +2.7) | +1.01 (-1.64, +3.87) | +1.7% (-4.1, +8.9) | -1.9% (-6.0, +2.8) |
| All changes | 5,057 | 3,242 | +5.7% (+5.0, +6.3) | +3.6% (+2.8, +4.3) | -1.6% (-2.1, -1.1) | -0.28 (-0.71, +0.12) | -0.4% (-0.8, +0.1) | 0.0% (-0.5, +0.4) |

Reading: the pattern for all changes (more residents, hours rising more slowly) is carried by for-profit buyers and by
entities created for the acquisition, which are most changes. Facilities bought by owners flagged as investment firms were
already losing residents before the sale (-3.6% at -1, with hours per resident up because staff did not fall as fast) and
show no clear shift after; the private-equity flagged group points the same way but is small (60 changes at +3) and its
intervals are wide. Nothing here separates the effect of a buyer type from the kind of facility each type buys. The
private-equity flag is self-reported and sparse, so this is not a study of all private-equity ownership.

## Plan

| Step | What | Status |
|---|---|---|
| 1 | Download all PBJ daily nurse staffing quarters (2017Q1 on) and facility information; count facilities, days, gaps | done 7 Dec 2026 |
| 2 | Clean panel; fix split: train to 2023, validate 2024, test 2025Q1 on | done 7 Dec 2026 |
| 3 | Baselines: seasonal naive, ETS, Theta; Chronos-3, Chronos-2, TimesFM 3 zero-shot; pooled boosted trees (ARIMA not run) | done on validation, 7 Dec 2026 |
| 4 | Gate on validation data only: stop if no headroom against Chronos-3 | PASS, 7 Dec 2026 |
| 5 | Own model: pooled trees with facility attributes, stacked on frozen Chronos-3 forecasts; calibrated intervals (fine-tuned Chronos-2 small tried at the gate: worse than zero-shot Chronos-3) | done 8 Dec 2026 |
| 6 | Lock tasks, metric and model; run the test set once | locked 8 Dec 2026 (`LOCK.md`); every-facility quarterly and daily census results in, H1 holds; daily total hours and the baseline table wait for the Chronos-3 large runs |
| 7 | Prospective round on the next unpublished CMS quarter | quarterly forecasts from origin 2026Q2 for 2026Q3 to 2027Q2 frozen 8 Dec 2026 04:38 UTC; public posting pending (`src/prospective.py`); checksums in `results/forecasts/prospective/SHA256SUMS` |
| 8 | Ownership-change analysis; paper; dataset and code release | ownership analysis done with test period and buyer types (8 Dec 2026); paper sections 2 to 6 drafted; release not started |

Tasks: daily census and nurse hours 1 to 28 days ahead; facility averages 1 to 4 quarters ahead;
contract-labour share; chain-level totals. Headline tasks are fixed at the gate, before the test set is read.

## Prospective round: forecasts frozen (8 Dec 2026, 04:38 UTC)

Origin 2026Q2 (data to 30 Jun 2026); targets 2026Q3 to 2027Q2, every eligible facility (14,387; 55,004 to 57,548 forecasts
per target). Models: final and trees (locked settings, refit on all targets to 2026Q2), Chronos-3 tiny, mini and mini-qdaily
(the reference by horizon). Files in `results/forecasts/prospective/` with `SHA256SUMS`; log `logs/prospective.log`.
To be posted publicly with checksums before CMS publishes 2026Q3, then scored once per quarter as CMS publishes, never refit.

## Test errors in natural units (post hoc, presentation only; 8 Dec 2026)

Computed after the test was scored, from the saved test forecasts, for the briefing deck; no model was run or changed.
`src/natural_units.py` (every facility) and `src/natural_units_sample.py` (2,000-facility sample), outputs
`results/natural_units_test_all.json` and `_sample.json`. Average absolute miss of the median forecast, every facility,
quarterly, 1 to 4 quarters ahead (our model / Chronos-3 reference / repeat last quarter): census 3.13 / 3.29 / 3.85
residents; hprd 11.5 / 11.9 / 13.8 minutes per resident day; contract share 2.32 / 2.42 / 2.83 points. Share of facilities
where our average miss is smaller than Chronos-3's: 62.5%, 58.0%, 57.3%. (Per single forecast, contract share is closer for
Chronos-3 more often, 52% against 47%, with many near-zero ties; the per-facility comparison is the one in the deck.)
Average width of the 80% interval, ours against Chronos-3: 10.4 vs 12.4 residents, 38 vs 45 minutes, 7.0 vs 8.3 points,
with coverage 0.82 / 0.82 / 0.84 against 0.85 / 0.87 / 0.83. Daily: total nurse hours 16.7 vs 17.0 hours per day; daily
census 2.43 vs 2.37 residents (Chronos-3 ahead).

## Added analyses after the test: specification (8 Dec 2026, written before any of them was run)

The author chose three additions on 8 Dec 2026 to strengthen the paper. All three come after the test split was read, so all
are labelled **post hoc** in the paper. None changes a locked model, the metric, or any reported test number. Each is run once
as specified here; whatever it shows is reported.

**A. Early warning of a fall (finance use).** Can a model's forecast flag homes heading for a large fall?
- Events, per quarterly forecast item (facility i, origin o, horizon h): E1 census at o+h below 90% of census at o;
  E2 hours per resident day at o+h below 90% of its value at o. Items need both values observed.
- Event probability from each model's 9 quantiles: the forecast distribution function at the threshold by linear
  interpolation between quantile levels 0.1 to 0.9; below the 0.1 quantile 0.05, above the 0.9 quantile 0.95.
- Primary: E1 at h=4 (a fall of more than 10% in residents a year ahead), Brier score of "final" against the Chronos-3
  reference (per-horizon variant as in `results/c3_by_horizon.json`), ratio with a 95% bootstrap interval over facilities.
- Secondary: E1 and E2 at every horizon; Brier ratio for "trees" and "naive"; area under the ROC curve; the share of real
  events among the 10% of homes each model rates most at risk (a watch list), at h=4.
- Data: every facility, test split (`-all` forecast files); the same on the validation sample as a check.
- Script `src/early_warning.py`; output `results/early_warning.json` and `.md`.

**B. Fine-tuned Chronos-2 (a stronger baseline).** Chronos-3 cannot be fine-tuned: the library raises "Fine-tuning
Chronos-3 is not supported" (chronos-forecasting 3.0.0, checked 8 Dec 2026). Chronos-2 can.
- One model per quarterly target, fully fine-tuned from amazon/chronos-2 on every facility's quarterly series cut at the
  last training quarter, prediction length 4.
- Selection on validation (targets 2024, the 2,000-facility sample, the same metric as the gate): learning rate
  1e-6 or 1e-5, by 1,000 steps, batch 64; the setting with the lower validation SQL (WQL for contract share) is kept.
- Test: the kept setting refit on series to 2024Q4 (as the locked models were), forecasts for the test items on the
  2,000-facility sample and on every facility, scored with `src/score.py` against the same reference. Model name
  `chronos-2-ft`. Quarterly targets only. Script `src/run_finetune.py`.

**C. Where the gain comes from.** Loss ratio of "final" to the Chronos-3 reference on the test split, every facility,
quarterly targets, by group, 95% bootstrap interval over facilities: bed count (below 60, 60 to 119, 120 and more), type
of control (for-profit cost-report codes 3 to 6, non-profit 1 to 2, government 7 to 13), rural or urban, state (states with
at least 100 facilities), and a recorded change of owner in the 8 quarters before the origin. Attributes from the latest
cost report year not after the origin year. Script `src/gain_breakdown.py`; output `results/gain_breakdown.json` and `.md`.

## Added analyses A and C: results (8 Dec 2026, post hoc, run once as specified above)

**A. Early warning** (`results/early_warning.md`). Test, every facility. Brier score of "final" against the Chronos-3
reference, event "residents fall more than 10%": 0.972 (0.962, 0.981) at one quarter, 0.909, 0.928 and **0.904 (0.894, 0.912)
a year ahead (primary)**. Event "nurse hours per resident day fall more than 10%": 0.943, 0.946, 0.954, 0.947, all intervals
below 1. The validation sample agrees (0.90 to 0.96, all intervals below 1). Watch list a year ahead: of the 10% of homes
each model rates most at risk, 20.9% had a fall in residents of more than 10% with "final", 17.2% with Chronos-3, 9.7% with
the naive forecast (base rate 6.1%); for nurse hours per resident day 35.7% against 32.5% (base rate 8.7%). Ranking (AUC)
is close: for residents Chronos-3 ranks better one and two quarters ahead (0.765 and 0.734 against 0.730 and 0.716), "final"
three and four quarters ahead (0.725 and 0.721 against 0.702 and 0.704); for nurse hours per resident day they are within 0.01.
So the gain is mostly in calibration (how likely), less in ordering (which homes first). "trees" is close to "final" on
Brier a year ahead (0.901) but ranks worse (AUC 0.648).

**C. Where the gain comes from** (`results/gain_breakdown.md`). Test, every facility. The ratio is below 1 in every group
on all three targets. Residents: beds below 60 0.958, 60 to 119 0.948, 120 and more 0.940; for-profit 0.940, non-profit
0.957, government 0.964; rural 0.961, urban 0.940; **owner changed in the 2 years before 0.912 against 0.952 without**.
Nurse hours per resident day: 0.958 to 0.975 across groups; owner change 0.948 against 0.964. Contract share: 0.925 to
0.964. States with 100 or more facilities (35): the point ratio is below 1 in 35, 34 and 35 states for the three targets,
the interval below 1 in 34, 28 and 20; no state has the interval above 1.

**B. Fine-tuned Chronos-2** (`results/finetune_val.json`, `results/finetune_test.md`; logs `logs/ft/`). Validation chose
learning rate 1e-5 for all three targets. Test, ratio to the Chronos-3 reference (95% interval), every facility: residents
1.062 (1.059, 1.066), nurse hours per resident day 1.064 (1.059, 1.068), contract share 1.159 (1.153, 1.165). On the sample,
fine-tuning improves Chronos-2 (1.184 to 1.062, 1.101 to 1.060, 1.185 to 1.158) and passes TimesFM 3, but it stays behind
zero-shot Chronos-3, and further behind the stacked model (0.948, 0.962, 0.947). Fine-tuning a general model on this data
does not close the gap; the facility facts and pooling across homes do. The scorer (`src/score_finetune.py`) reproduces the
locked ratios for the stacked model exactly and writes its own files, so the locked score files were not rewritten.

## Amendment, 8 Dec 2026 (evening): Chronos-3 cross-learning leak and clean replication

Found by the pre-release review. `chronos-forecasting` 3.0.0 runs Chronos-3 with `cross_learning=True` by default, so
every series in a batch of 128 attends to the others. In `run_zeroshot.py` the quarterly direct runs pass contexts sorted
by (facility, origin), so a facility's earlier windows share a batch with its later windows, whose contexts contain the
earlier windows' targets. Measured on test, every facility, Chronos-3 tiny direct: SQL 0.819 with cross-learning against
0.880 without (census), 0.756 against 0.816 (hours per resident day), WQL 0.368 against 0.426 (contract share).
Affected: every Chronos-3 direct quarterly file (train, pretest, val, test), hence the stacked model's Chronos-3 tiny
inputs, the quarterly reference at the horizons where a direct run was chosen, and the analyses built on them
(ownership study, early warning, gain breakdown). Not affected: daily tasks (origin-major order), the from-daily
quarterly variants (one origin per call), Chronos-2 (default off), TimesFM, statistical baselines, the trees, and the
prospective inputs (one origin per facility). The prospective `final` model was trained on leaky inputs and applied to
clean ones.

Clean replication, specified before it was run: in a separate copy of the project (locked results untouched), regenerate
every Chronos-3 direct quarterly file with `--no-cross`, same names; re-choose the reference on validation with
`score.py val` (unchanged code); refit the stacked model with the commands of `cpu_test.sh` (unchanged code and
settings); score the test once with `ALL=1 score.py test` and `score.py test`; rerun the ownership, early-warning,
gain-breakdown, by-horizon, by-quarter and natural-units scripts on the clean files. The clean replication replaces the
locked run as the paper's main result; the locked run is reported as well, with the reason. The frozen prospective
files are not changed; a dated addendum to PREDICTION.md revises the expectation, and a second prospective set from the
clean model may be added, fingerprinted before CMS publishes 2026Q3.

### Clean replication: results (8 Dec 2026, evening)

Run as specified above (`scripts_clean/`), outputs in `results_clean/`. Validation re-chose the reference: Chronos-3 from
the daily series at every horizon (mini; tiny for hours per resident day at h=2 to 4). Test, every facility, loss ratio to
that reference: stacked 0.940 (0.937, 0.943), 0.941 (0.936, 0.945), 0.901 (0.894, 0.908); trees 0.954, 0.950, 0.911;
daily tasks unchanged (0.985, 1.023). Validation, every facility: 0.943, 0.937, 0.893. H1 to H3 hold as in the first run.
Early warning a year ahead (residents): Brier ratio 0.777; Chronos-3 has the higher AUC at every horizon. Ownership,
quarter +3: residents +6.6%, hours +4.4%, hours per resident day -0.10 h (-1.4%). One quarter ahead by quarter: census
gain only in Q1 quarters; hours per resident day and contract share positive in every quarter. The paper reports the
clean replication as the main result and the first run for the record. A second prospective set from the clean model
is in `release/.../2026Q3-clean`; expectations in `PREDICTION_ADDENDUM.md`.
