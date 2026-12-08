---
title: "CareAhead: Forecasting Occupancy and Staffing for 15,000 US Nursing Homes from Public Payroll Data"
author: "Sathish Kumar Palanisamy"
affiliation: "MindGryd Software Private Limited · sathish@mindgryd.com"
date: "December 2026"
---

## Abstract

Every US nursing home that takes Medicare or Medicaid reports its residents and its paid nurse hours for every day of the
year to the Centers for Medicare & Medicaid Services (CMS), which publishes the files. We turn nine and a half years of
these Payroll Based Journal (PBJ) files (2017Q1 to 2026Q2; 16,173 facilities; 50.5 million facility-days) into an open
forecasting benchmark, CareAhead, with daily and quarterly tasks, a protocol fixed in advance and a test period after the
training cutoff of Amazon's Chronos-3. We compare Chronos-3 at five sizes, TimesFM 3, Chronos-2 (zero-shot and
fine-tuned) and classical methods with pooled gradient-boosted quantile trees that learn across all facilities from each
facility's own history, its other series and public cost-report attributes, with and without Chronos-3's forecasts as
inputs. Evaluated across all eligible facilities on 2025Q1 to 2026Q2, the stacked model has 6.0% lower scaled quantile
loss than the best Chronos-3 configuration we ran for residents, 5.9% for nurse hours per resident day and 9.9% for the
contract-staff share of hours, one to four quarters ahead, with 95% intervals that exclude zero; the trees alone get most
of the way (4.6%, 5.0% and 8.9%). Chronos-3 keeps the lead on daily census. A pre-release review found that our first,
locked test run let Chronos-3 see later windows of the same facility through the library's default cross-series
learning; we report that run, explain the problem, and make a clean replication with unchanged models and settings the
main result. The models' probabilities give a 22% lower Brier score for a large fall in residents a year ahead, although
Chronos-3 ranks facilities better. Used descriptively as a counterfactual, the forecasts show that three quarters after a
recorded change of owner facilities hold 6.6% more residents than expected while nurse hours grow more slowly, so hours
per resident day fall by 1.4%. We release the panel, code, forecasts and prospective forecasts for 2026Q3 to 2027Q2,
fingerprinted before CMS published those quarters.

## 1. Introduction

About 15,000 US nursing homes file payroll-based records of every nurse hour they pay for, by role and by employed or
contract staff, together with a daily resident count. Operators plan shifts and agency use against these numbers;
buyers, lenders and real-estate investors read them in due diligence; regulators set and audit staffing standards
against them (a federal minimum-staffing rule issued in 2024 [19] was vacated in court in 2025 and repealed [20]). The
files are public, daily and long, yet to our knowledge there is no open forecasting benchmark built on them.
Health-services research on PBJ data is descriptive or causal [10, 6, 15]; prediction work on nursing homes targets
financial distress [8] and closures [11]; and the closest staffing-forecasting study uses one year of assessments from
three facilities [5].

At the same time, pretrained time-series models have become the default baseline in forecasting. Chronos [1], TimesFM
[3] and their successors forecast a new series without training on it, and Chronos-2 [2] and Chronos-3 [12] report
strong results across public benchmarks. A practitioner with PBJ data now faces a concrete question: is a pretrained
model enough, and if not, what does learning across facilities, with public information about each one, add?

Contributions:

1. **A benchmark.** CareAhead: a cleaned daily panel of all PBJ files, facility attributes from Medicare cost reports, a
   daily task (28 days of census and nurse hours) and a quarterly task (1 to 4 quarters of census, nurse hours per
   resident day and contract share of hours), a scaled quantile-loss metric, and a test period (2025Q1 to 2026Q2) that
   starts after Chronos-3's stated training cutoff.
2. **A careful comparison.** Chronos-3 at five sizes and its variants, Chronos-2 zero-shot and fine-tuned, TimesFM 3,
   ETS, Theta and naive forecasts, against the best Chronos-3 configuration chosen on validation data for each target
   and horizon.
3. **A pooled model.** Quantile gradient boosting trained across all facilities, with and without Chronos-3's own
   forecasts as inputs. Combining a pretrained forecaster with other inputs is established practice [7]; our claim is the
   measured gain on this data, not the technique.
4. **A documented failure mode.** Chronos-3's default cross-series learning, combined with batches that hold several
   windows of one series, leaks future values into backtest forecasts. We measure the effect (Section 4) because it
   applies to any rolling-origin evaluation of the model.
5. **Two uses and a prospective test.** Early warning of large falls, a descriptive study of staffing after a change of
   owner, and forecasts for 2026Q3 to 2027Q2 fingerprinted on 8 December 2026, before CMS published those quarters.

## 2. Data

**Source.** CMS Payroll Based Journal daily nurse staffing files [13], 2017Q1 to 2026Q2, one file per quarter (38
files). Each row is a facility-day with paid hours by nurse role, split into employed and contract staff, and the
resident census that CMS derives from resident assessments. Download dates, URLs, byte counts and checksums are in the
release (`data/raw/manifest.tsv`).

**Panel.** 50,519,854 facility-days for 16,173 facilities from 1 January 2017 to 30 June 2026. Between 12,134 and 15,058
facilities report in a quarter; the low is 2020Q1, when CMS waived reporting (Figure 1). 12,553 facilities are present
from the first quarter to the last.

**Variables.** Census, the number of residents on a day (we call its quarterly mean occupancy, as operators do; it is a
count of residents, not a share of beds); total nurse hours (registered nurses including administrative and director roles, licensed
practical nurses including administrative roles, and aides including trainees and medication aides); contract hours for
the same roles.

**Cleaning.** A day with zero total nurse hours, or with a census of zero or less, is treated as missing, as are days
absent from the files (the released panel keeps these rows; the rule is applied when the series are built). Column
names changed across quarters and are mapped to one schema. Known defect: in 2017Q2 the contract-hour columns are
mis-mapped (contract share 6.1% against 2.1% and 2.4% in the adjacent quarters; 1,062 facility-days with contract hours
above total hours). It affects only the earliest context of the contract-share series, equally for every model, and is
left in place so the released panel matches the one used.

**Facility attributes.** From Medicare skilled nursing facility cost reports (fiscal years 2011 to 2024): beds, type of
control, payer mix, occupancy, operating margin, contract-labour cost share, revenue per resident day and a rural flag.
For an origin in year Y the model uses the report for the fiscal year ending in Y-2 (at least 15 months old). Values come
from the October 2026 release of the cost-report files, not from the release available at each origin, so later
corrections to a report are included. 83% of facilities have a 2022 report.

**Ownership changes.** The CMS skilled nursing facility change-of-ownership file lists 5,057 changes with an effective
date inside the panel, at 5,055 facilities. The file keeps one row per facility; a later sale appears to replace the
earlier row, and changes enter the file many months after their effective date (only 47 changes effective in 2026 are
listed, against 508 to 862 a year in 2022 to 2025). We use the latest release for every origin, so the ownership feature
may include changes not yet public at the origin, and the study in Section 6 sees only each facility's most recent sale.

Contract staff supplied about 2% to 3% of nurse hours in 2017 to 2019 (the 2017 point in Figure 1 is raised by the
2017Q2 defect), 10.3% in 2022 and 5.3% in 2026, so the contract-share target moves through a large shock and its
unwinding inside the panel.

![Figure 1. Contract staff share of paid nurse hours by year (left; 2017 is raised by the 2017Q2 defect) and facilities reporting per quarter (right).](figures/fig1_data.png)

## 3. Tasks and protocol

The protocol was written on 7 December 2026 before any model was run; amendments are dated in the project record
(`PROTOCOL.md`) and listed here.

**Splits by target date.** Training targets to 31 December 2023; validation 2024; test 2025Q1 to 2026Q2. Chronos-3's
model card states a training-data cutoff of 15 January 2025 [12], and CMS published every quarter from 2024Q4 onward
after that date, so no test target can have been in its training data. Chronos-3 may have seen earlier PBJ data, which
could favour it on validation, in the training-period forecasts the stacked model learns from, and in the pre-2025 part
of the ownership study; it cannot favour it on the test targets. TimesFM 3's training cutoff was not verified.

**Daily task.** From the first day of each month, forecast each of the next 28 days of census and of total nurse hours.
Eligible: 365 or more observed days in the 730 before the origin and 80% of the horizon observed.

**Quarterly task.** From each quarter end, forecast the next 1 to 4 quarters of mean daily census, nurse hours per
resident day and contract share of nurse hours. Eligible: 8 or more observed quarters before the origin, where a quarter
is observed with 60 or more observed days. CMS publishes a quarter about four months after it ends, so with public data
alone the one-quarter-ahead target has already ended when its origin quarter is published: it is a nowcast.
Forward-looking use starts at two quarters; an operator with its own payroll data can use the one-quarter forecast as
stated.

**Metric.** Nine quantiles (0.1 to 0.9). Scaled quantile loss (SQL): twice the mean pinball loss [18] divided by the
item's in-sample mean absolute change (7-day seasonal for daily items, quarter-on-quarter for quarterly items), averaged
over items, as in recent pretrained-model evaluations [2, 14]. For contract share the primary metric is weighted quantile
loss (WQL: pinball loss summed over items divided by the sum of absolute targets), because many facilities use almost no
contract staff and their scale is near zero; this amendment was made after the naive baseline alone and before any model
comparison. Quantiles are sorted before scoring. Secondary: MASE of the median, WQL and coverage of the 80% interval.
Results are the ratio of a model's loss to the reference's on the items all compared models share, with a 95% bootstrap
interval over facilities (1,000 resamples). The intervals reflect sampling of facilities within the six test quarters;
variation across quarters (Section 5.3) is larger.

**Reference.** For each task-target, the best Chronos-3 configuration on validation among five sizes (tiny to large)
and variants (calendar covariates for daily series; quarterly targets forecast directly from the quarterly series, or
from the daily series and aggregated). For quarterly targets the configuration is chosen separately at each horizon.
Both choices favour Chronos-3. Quarterly runs used no covariates and no text conditioning.

**Pre-stated claims.** H1: the stacked model has a loss ratio below 1, with the interval below 1, on each of the three
quarterly targets. H2: the same on daily total nurse hours. H3: Chronos-3 is expected to stay ahead on daily census.
These were fixed with the lock on 8 December 2026. Departures from the first protocol: a planned chain-level task was
dropped, and ARIMA and context-length variants were not run.

## 4. Models

- **Naive.** Seasonal naive (daily); last value (quarterly); quantiles from the empirical distribution of past changes.
- **Statistical.** AutoETS and AutoTheta, per series.
- **Pretrained.** Chronos-3 tiny, mini, small, base and large, zero-shot; Chronos-2 zero-shot; TimesFM 3 [4] zero-shot.
- **Pooled trees.** One LightGBM [9] quantile model per quantile, trained across all facilities. The target is the
  change from a recent level divided by the item's scale. Features: lags and rolling statistics of the target and the
  other series, calendar and holiday position, state, the cost-report attributes, occupancy against beds, and time since
  a recorded ownership change (only changes effective 180 or more days before the origin; see Section 2 on the file's
  timing). On validation the attributes lower the loss by 2.7% for census, 0.7% for hours per resident day and not at
  all for contract share; most of the trees' strength comes from learning across facilities from their own series.
- **Stacked model ("ours").** The same trees with Chronos-3's nine quantile forecasts for the same item added as
  features, in the same scaled units (Chronos-3 tiny on the quarterly series, and Chronos-3 mini from the daily series).
  Chronos-3 stays frozen and is run zero-shot over the training period to produce them.
- **Interval calibration.** The most recent fifth of training periods is held out; one additive offset per quantile and
  horizon is learned there and re-centred so the median is unchanged; the model is then refit on all training data.

All tree settings were chosen on validation (light tuning only) and locked before the test. Outputs are not constrained:
12% to 18% of census and hours forecasts, and 60% of contract-share forecasts, have crossing quantiles before sorting,
and the lowest contract-share quantile is below zero for half of the items. Users should sort the quantiles and clip
contract share at zero; the scores are computed after sorting and without clipping.

**The cross-learning problem and the clean replication.** Chronos-3, as released (chronos-forecasting 3.0.0), forecasts
with cross-learning on by default: every series in a batch attends to every other. Our quarterly runs passed one window
per facility and origin, sorted by facility, in batches of 128, so a facility's early windows shared a batch with its
later windows, whose contexts contain the early windows' targets. This leaks future values. On the test period, every
facility, turning cross-learning off raises Chronos-3 tiny's loss from 0.819 to 0.880 for census, from 0.756 to 0.816
for hours per resident day and, in WQL, from 0.368 to 0.426 for contract share. The daily runs (ordered by origin), the
from-daily quarterly runs (one origin per call), Chronos-2 (off by default), TimesFM and the trees are not affected,
apart from batches that straddle two daily origins. The leaky forecasts entered both sides of our first test run: the
Chronos-3 reference at the horizons where a quarterly-series configuration had been chosen, and the stacked model's
inputs. The problem was found by a review before release, after the test had been read. We regenerated every affected
forecast with cross-learning off and repeated, with unchanged code and settings, the reference choice on validation, the
stacked model's fit and the test scoring; the replication was specified in the project record before it was run. With
leak-free candidates, validation chooses the from-daily configurations (Chronos-3 mini, and tiny for hours per resident
day at two to four quarters) at every horizon. The clean replication is the main result below; the first run is
reported in Table 1 for the record.

## 5. Results

### 5.1 Main result: every facility, test period

Table 1 gives the loss ratio to the Chronos-3 reference on every eligible facility: 14,601 facilities and 255,918
forecasts for census and hours per resident day, 13,948 facilities and 243,987 forecasts for contract share; 14,649
facilities and 259,378 forecast windows for daily census (258,949 for daily total hours, where the reference is
Chronos-3 large).

**Table 1. Loss ratio to the Chronos-3 reference (below 1 is better), 95% bootstrap interval, test 2025Q1 to 2026Q2.**

| Task-target | Stacked model | Trees, no Chronos-3 | 80% coverage (stacked; Chronos-3) | Validation (stacked) | First, leaky run (stacked) |
|---|---|---|---|---|---|
| Quarterly census | **0.940** (0.937, 0.943) | 0.954 (0.951, 0.958) | 0.81; 0.86 | 0.943 | 0.948 |
| Quarterly nurse hours per resident day | **0.941** (0.936, 0.945) | 0.950 (0.945, 0.955) | 0.82; 0.87 | 0.937 | 0.962 |
| Quarterly contract share (WQL) | **0.901** (0.894, 0.908) | 0.911 (0.904, 0.919) | 0.85; 0.78 | 0.893 | 0.947 |
| Daily total nurse hours | **0.985** (0.984, 0.986) | 0.995 (0.994, 0.997) | 0.81; 0.83 | 0.982 | 0.985 |
| Daily census | 1.023 (1.022, 1.024) | 1.032 (1.031, 1.033) | 0.81; 0.86 | 1.009 | 1.023 |

H1 holds on all three quarterly targets in both runs, H2 holds by a small margin, and Chronos-3 keeps daily census as
stated (H3). Removing the leak weakened the reference more than the stacked model, so the clean margins are larger. The
trees alone beat the reference on every quarterly target; Chronos-3's forecasts as inputs add about one point more.
Test margins are close to validation. On the median alone (MASE) the stacked model is 4.5%, 5.1% and 3.9% better than the
reference, so the gain is not only in interval width. On census and hours per resident day its 80% intervals are closer
to nominal than Chronos-3's, which over-cover: on census they are 23% narrower on average (10.2 against 13.3 residents)
and still cover 81% of outcomes. On contract share both miss nominal, in opposite directions.

In natural units the median forecast misses census by 3.20 residents on average against 3.37 for Chronos-3 and 3.85 for
the last value; nurse hours per resident day by 11.7 minutes against 12.4 and 13.8; contract share by 2.40 percentage
points against 2.64 and 2.83. The model's average miss is smaller than Chronos-3's at 59.9%, 62.2% and 52.7% of
facilities. Forecast by forecast, its median is closer in 54% of cases for census and hours per resident day; for
contract share the two medians are closer equally often, and the gain is in the intervals.

![Figure 2. Loss ratio to the Chronos-3 reference by horizon, every facility, test period, with 95% intervals. The reference is the best Chronos-3 configuration at each horizon.](figures/fig2_horizon.png)

**By horizon** (Figure 2), the gain grows with the horizon for census (0.979 one quarter ahead to 0.901 four quarters
ahead) and contract share (0.937 to 0.856), and is about 6% from two quarters on for hours per resident day. One quarter
ahead, the trees alone tie Chronos-3 on census (1.006); Chronos-3's inputs matter most there.

### 5.2 All baselines (2,000-facility sample)

Every baseline was run on a fixed random sample of 2,000 facilities (1,815 with test targets). Table 2 gives the same
ratio (clean runs).

**Table 2. Loss ratio to the Chronos-3 reference, 2,000-facility sample, test period.**

| Model | Q census | Q hours per resident day | Q contract share (WQL) | Daily census | Daily total hours |
|---|---|---|---|---|---|
| Stacked model | **0.947** | **0.946** | **0.918** | 1.023 | **0.983** |
| Trees, no Chronos-3 | 0.962 | 0.954 | 0.929 | 1.032 | 0.995 |
| Chronos-3, best per horizon (reference; from daily series) | 1.000 | 1.000 | 1.000 | | |
| Chronos-3 tiny | 1.066 | 1.048 | 1.082 | 1.007 | 1.022 |
| Chronos-3 mini | 1.076 | 1.049 | 1.133 | 0.999 | 1.014 |
| Chronos-3 small | 1.084 | 1.045 | 1.128 | 1.000 | 1.007 |
| Chronos-3 base | 1.079 | 1.045 | 1.102 | 1.000 (reference) | 0.995 |
| Chronos-3 large | 1.122 | 1.067 | 1.096 | 1.001 | 1.000 (reference) |
| Chronos-2, fine-tuned (Section 5.4) | 1.031 | 1.020 | 1.070 | | |
| TimesFM 3 | 1.114 | 1.035 | 1.081 | 1.024 | 1.033 |
| Chronos-2 | 1.150 | 1.060 | 1.094 | 1.029 | 1.034 |
| ETS | 1.125 | 1.106 | 1.421 | 1.124 | 1.113 |
| Theta | 1.175 | 1.118 | 1.337 | 1.128 | 1.136 |
| Seasonal naive / last value | 1.151 | 1.126 | 1.234 | 1.213 | 1.315 |

For quarterly targets, the Chronos-3 size rows forecast the quarterly series; the reference forecasts the daily series
and averages over the target quarter.

Three findings stand out. First, **how Chronos-3 is asked matters more than its size**: forecasting the daily series and
aggregating beats forecasting the quarterly series by 4% to 13% at every size, while among the quarterly-series runs the
largest model is never the best (tiny is best or within 0.3% for census and hours per resident day). On daily series the
sizes are within 3% of each other. Second, on quarterly series run the same way, Chronos-3 is not clearly ahead of
TimesFM 3 (better on census, worse on hours per resident day, level on contract share); it is ahead on daily series.
Third, the classical methods trail the reference by 6% to 42%.

On daily total hours the validation-chosen reference (large) is not the best size on test; against Chronos-3 base the
stacked model's margin on the sample is about 1.2% rather than 1.7%. The daily-census gap widened from 0.9% on
validation to 2.3% on test.

### 5.3 Quarter by quarter

The one-quarter-ahead gain varies by quarter (Figure 3). For hours per resident day and contract share it is positive in
every quarter of validation and test (3% to 6%, and 3% to 9%) and smallest in 2026Q2 (3.1% and 2.8%). For census it is
concentrated in January to March quarters (6.0% in 2024Q1, 6.6% in 2025Q1, 3.5% in 2026Q1) and near zero in the others
(-0.3% to 1.9%). Two readings fit: a seasonal effect, when census dips and recovers early in the year and pooled learning
helps; or a gain that fades as the model ages since its training data. The 2026Q1 point favours the first, because the
model trained to 2024 still gains there. This analysis is post hoc; the test used no refit.

![Figure 3. One quarter ahead: % less error than Chronos-3 for each target quarter, with 95% intervals (300 resamples). Grey: 2024, validation, every facility (model trained to 2023). Navy: test, every facility (model trained to 2024). Open circles: January to March quarters.](figures/fig3_by_quarter.png)

### 5.4 Added after the test

The three analyses below were specified in the project record before they were run, after the test had been read; they
are post hoc. Numbers are from the clean replication.

**Fine-tuned Chronos-2.** Chronos-3 cannot be fine-tuned with the released library (chronos-forecasting 3.0.0 raises
"Fine-tuning Chronos-3 is not supported"). We lightly fine-tuned all of Chronos-2 on every facility's quarterly series to
the end of the training period, one model per target, with the learning rate chosen on validation from two values.
Fine-tuning improves Chronos-2 by 2 to 12 points on the sample, enough to pass every quarterly-series Chronos-3 run but
not the reference: ratios 1.031, 1.022 and 1.056 on every facility. A light fine-tune of Chronos-2 does not close the
gap.

**Early warning of a fall.** For each quarterly forecast we read the probability that the target falls more than 10%
below its origin-quarter value from the forecast quantiles (linear interpolation; 0.05 and 0.95 beyond the outer
quantiles). For a fall in residents, the Brier score against Chronos-3 is 0.970 (0.962, 0.978) one quarter ahead and
**0.777 (0.760, 0.792) a year ahead**; for a fall in nurse hours per resident day it is 0.948 to 0.879; validation agrees
(0.785 a year ahead). Most of this is calibration: Chronos-3's wider intervals put too much probability on falls. On
ranking alone, Chronos-3 is ahead for residents at every horizon (AUC 0.765 to 0.680 against 0.722 to 0.656), and the two
are level for hours per resident day. Of the 10% of facilities each model rates most at risk a year ahead, 18.5% of the
stacked model's list lost more than a tenth of their residents, against 15.3% of Chronos-3's (base rate 6.1%); one
quarter ahead Chronos-3's list is better (12.2% against 10.3%). The trees alone do as well as the stacked model. The
comparison excludes facilities that closed or stopped reporting.

**Where the gain comes from.** The ratio is below 1 in every group on every quarterly target (at most 0.961): bed-size
bands, for-profit, non-profit and government facilities, rural and urban facilities, and each of the 35 states with at
least 100 facilities (interval below 1 in 31, 30 and 30 states for the three targets, above 1 in none). The gain is
largest after a recorded change of owner (census 0.904 against 0.945 without one), where a facility's own history is the
weakest guide; given the timing of the ownership file (Section 2), part of this may come from changes the model could
not have known about at the time.

## 6. Staffing after a change of owner

A change of owner is a hard time for the people in a nursing home. Residents and families do not choose it, and staff
often learn of it late and then work through new systems, managers and payroll. Earlier studies ask whether staffing
falls after a sale, using difference-in-differences against facilities that did not change hands [6, 15, 16, 17], and
they do not agree on the direction or size. We ask a narrower, descriptive question that a forecasting benchmark can
answer: after a change, do census and nurse hours move away from what a good forecast made just before the change
expected, and by how much more than at comparable facilities that did not change hands?

**Design.** All 5,057 recorded changes with an effective date inside the panel. For a change in quarter e, Chronos-3
(tiny, quarterly series, cross-learning off) forecasts from the end of quarter e-1, before the change, for quarters e to
e+3. The forecast error at the changed facility is compared with the mean error of facilities in the same state,
forecast from the same quarter, with no recorded change from two years before to one year after. The difference is the
effect; percentages are means over changes of the per-facility percentage. A placebo repeats the calculation a year
earlier, when all four target quarters precede the change. Intervals: bootstrap over changed facilities, with the
comparison mean held fixed. Because the file keeps only each facility's latest sale (Section 2), the changes studied are
the most recent ones and the comparison group may contain unrecorded earlier sales. The specification, and later the
buyer-type groups, were written before the corresponding results were computed. This is a description, not a causal
estimate.

![Figure 4. Change against expectation around a change of owner (quarter 0 = the quarter of the change), relative to same-state facilities with no change. Grey: placebo forecasts made a year earlier. 95% intervals.](figures/fig4_ownership.png)

**What happens** (Figure 4). Three quarters after a change (3,242 changes with a measurable third quarter), facilities
hold 6.6% more residents than expected (95% interval 5.9 to 7.3) and schedule 4.4% more nurse hours (3.6 to 5.2). Hours
rise less than residents, so nurse hours per resident day are 0.10 hours (0.08 to 0.12) below expectation, about 6
minutes per resident per day; as a mean of per-facility percentages this is 1.4% (0.8 to 1.9). The placebo is close to
zero for residents in percentage terms (slightly negative in residents, -0.3 to -0.8), and for hours per resident day it
is 0.7% to 1.0% above expectation two to four quarters before the change, so part of the later fall may be a return
from an unusually high level. The direction is the same for changes in 2019, 2020-21, 2022-23 and 2025-26; for the 162
changes in 2024 both effects are small and not significant. The size is close to a published staggered
difference-in-differences estimate (+2.4 residents, -0.07 hours per resident day) [6]. For changes in 2025-26 the
stacked model, used as the counterfactual instead of Chronos-3, gives the same answer: residents +4.7% and hours per
resident day -2.8%, and contract share of hours up by about one percentage point.

**Who buys.** The pattern is carried by for-profit buyers (residents +5.7%, hours per resident day -1.6%) and by
companies created for the purchase (+7.1%, -1.2%), which are most changes. For buyers that report themselves to CMS as
investment firms or real-estate investment trusts the changes are small and not significant; facilities bought by
investment firms were already losing residents before the sale (census 3.6% below expectation in the quarter before).
Facilities bought by owners flagged as private-equity companies gain residents (+5.1%, interval 1.6 to 8.8) with no
clear change in hours per resident day; the group is small (60 changes with a measurable third quarter) and the flag is
self-reported, so we make no claim about private-equity ownership in general. Buyer flags come from ownership snapshots
from 2022 on.

**What this does not show.** Fewer hours per resident is not by itself worse care; acuity, skill mix and agency use
matter and are not measured here. The analysis cannot see resident outcomes, why a home was sold, or what the previous
owner would have done. No facility or owner is named; all results are aggregates. What the numbers do show is concrete:
in the year after a change, nurse hours grow more slowly than residents, and a forecast made before the sale gives the
baseline against which to look.

## 7. Prospective round

On 8 December 2026, before CMS published any data after 30 June 2026, the locked models were refit on all targets to
2026Q2 and forecast every eligible facility (14,387) for 2026Q3 to 2027Q2. The forecast files were fingerprinted (SHA-256
of the checksum list: 18fb9c9aa8e87c024aa58c72e588e9b2a91d2abacbaf3941d1e746bc5e80bacc) and released, with an expected
result of about 7%, 6% and 10% less error than Chronos-3 one quarter ahead.

That first set's stacked model was trained on the leaky Chronos-3 inputs of Section 4 and applied to clean ones (with one
origin per facility nothing can leak), so it relies on an input that is weaker than the one it learned from. The same
situation arose in the first test run for the last target quarter, whose windows had no later windows to leak from:
there the gain one quarter ahead was -1.0%, 1.6% and 1.3%. A dated addendum, written the same evening and before any
2026Q3 data, revises the expectation for the first set to roughly a tie, and adds a second set from the clean
replication's model (same settings, fingerprinted separately, `prospective/2026Q3-clean/`). For the clean model the
quarter-by-quarter record (Section 5.3) suggests, for a July to September quarter, about 1% to 2% for census, 4% for
hours per resident day and 5% for contract share. Both sets will be scored against the clean reference as CMS publishes
each quarter, and the results added to the release whatever they show. Because the 2025 to 2026 test period is now
public, such prospective rounds are the benchmark's standing test.

## 8. Limitations

One country and one sector. PBJ hours are self-reported paid hours, audited by CMS, not care delivered. Margins over
Chronos-3 are single-digit percentages; they are consistent across states and facility groups but not across quarters
for census (Section 5.3). The reference is chosen on validation data, which favours it. Chronos-3's training-data cutoff
is taken from its model card, and it may have seen pre-2025 PBJ data. The main result is a replication run after the
first test had been read, with unchanged code and settings; the analyses in Sections 5.3 and 5.4 are post hoc. Cost
reports and the ownership file come from 2026 releases, not the releases available at each origin. The ownership file
keeps only the latest change per facility, buyer types rely on owners' own reports, and the ownership study describes
staffing against expectation, not resident outcomes.

## 9. Release and intended use

Code, the panel and its builder, all validation and test forecasts and scores for both runs, the lock file with
checksums, the project record, and both prospective sets with their fingerprints are released: code MIT; forecasts and
derived data CC BY 4.0, except TimesFM 3 forecasts, which are not redistributed (their scores are); source data US
public domain. GitHub: github.com/sathish-mg/nursing-home-staffing-forecasts. Hugging Face:
huggingface.co/datasets/sathish-mg/nursing-home-staffing-forecasts.

The forecasts are for planning and research. They are not for enforcement, credit or rating decisions about an
individual home: a typical miss is about 3 residents a quarter, they are built on lagged public data, and they describe
staffing levels, not quality of care.

## 10. Conclusion

On nine years of public nursing-home payroll data, Chronos-3 is a strong baseline if it is asked the right way, from
the daily series. Pooled trees that learn across all facilities from their own series and a few public facility facts
beat it at quarter horizons, and adding Chronos-3's forecasts as inputs helps a little more. Neither a bigger pretrained
model nor a light fine-tune of an earlier one closes the gap. The forecasts give better-calibrated early warning, though
not better ranking, and a baseline for describing what happens to staffing after a sale. We also show how a default in
a pretrained model's library can leak future values into a backtest. The prospective round will test the claim on
quarters CMS had not yet published.

**Use of AI tools.** The author conceived the study, chose the questions, data and comparisons, made the protocol and
analysis decisions recorded in the project record, reviewed the results and the text, and directed each revision. An AI
coding assistant (Claude, Anthropic) helped write the code, run the experiments and draft the text, and a second AI
model reviewed the paper and code before release and found the batching problem described in Section 4. The author takes
responsibility for the content.

## References

[1] A. F. Ansari, L. Stella, C. Turkmen, X. Zhang, P. Mercado, H. Shen, O. Shchur, S. S. Rangapuram, S. Pineda Arango, S. Kapoor, J. Zschiegner, D. C. Maddix, H. Wang, M. W. Mahoney, K. Torkkola, A. G. Wilson, M. Bohlke-Schneider and Y. Wang. Chronos: Learning the language of time series. *Transactions on Machine Learning Research*, 2024. arXiv:2403.07815.

[2] A. F. Ansari, O. Shchur, J. Küken, A. Auer, B. Han, P. Mercado, S. S. Rangapuram, H. Shen, L. Stella, X. Zhang, M. Goswami, S. Kapoor, D. C. Maddix, P. Guerron, T. Hu, J. Yin, N. Erickson, P. M. Desai, H. Wang, H. Rangwala, G. Karypis, Y. Wang and M. Bohlke-Schneider. Chronos-2: From univariate to universal forecasting. arXiv:2510.15821, 2025.

[3] A. Das, W. Kong, R. Sen and Y. Zhou. A decoder-only foundation model for time-series forecasting. In *Proceedings of the 41st International Conference on Machine Learning*, PMLR 235:10148-10167, 2024.

[4] Google Research. TimesFM 3.0 (model card), 2026. https://huggingface.co/google/timesfm-3.0-pytorch

[5] S. Jiang, M. Li and N. Kong. How much is adequate staffing for a nursing home? Forecasting daily service need of its case mix. *Health Care Management Science*, 29(2):15, 2026. doi:10.1007/s10729-025-09740-8.

[6] R. A. Prusynski, H. Amaravadi, B. K. Frogner and T. M. Mroz. Impacts of skilled nursing facility change of ownership on staffing: a staggered difference-in-difference analysis. *Journal of the American Medical Directors Association*, 26(5):105530, 2025. doi:10.1016/j.jamda.2025.105530.

[7] S. Pineda Arango, P. Mercado, S. Kapoor, A. F. Ansari, L. Stella, H. Shen, H. H. J. Senetaire, A. C. Turkmen, O. Shchur, D. C. Maddix, M. Bohlke-Schneider, B. Wang and S. S. Rangapuram. ChronosX: Adapting pretrained time series models with exogenous variables. In *Proceedings of AISTATS 2025*, PMLR 258:2242-2250, 2025.

[8] J. Lord, A. Landry, G. T. Savage and R. Weech-Maldonado. Predicting nursing home financial distress using the Altman Z-score. *INQUIRY*, 57, 2020. doi:10.1177/0046958020934946.

[9] G. Ke, Q. Meng, T. Finley, T. Wang, W. Chen, W. Ma, Q. Ye and T.-Y. Liu. LightGBM: A highly efficient gradient boosting decision tree. In *Advances in Neural Information Processing Systems 30*, 3146-3154, 2017.

[10] F. Geng, D. G. Stevenson and D. C. Grabowski. Daily nursing home staffing levels highly variable, often below CMS expectations. *Health Affairs*, 38(7):1095-1100, 2019. doi:10.1377/hlthaff.2018.05322.

[11] R. J. Fernandez, Y. Zhang and R. T. Braun. A longitudinal machine-learning approach to predicting nursing home closures in the U.S. *npj Health Systems*, 3:2, 2026. doi:10.1038/s44401-025-00056-x.

[12] Amazon. Chronos-3 (model cards and code), 2026. https://huggingface.co/amazon/chronos-3-base; https://github.com/amazon-science/chronos-forecasting. Announcement: "Introducing Chronos-3: Steering forecasts with natural language", Amazon Science blog, 4 December 2026.

[13] Centers for Medicare & Medicaid Services. Payroll Based Journal Daily Nurse Staffing (dataset). https://data.cms.gov/quality-of-care/payroll-based-journal-daily-nurse-staffing. Quarterly files 2017Q1 to 2026Q2, downloaded 7 December 2026.

[14] O. Shchur, A. F. Ansari, C. Turkmen, L. Stella, N. Erickson, P. Guerron, M. Bohlke-Schneider and Y. Wang. fev-bench: A realistic benchmark for time series forecasting. NeurIPS 2026 Datasets and Benchmarks track. arXiv:2509.26468.

[15] A. Gupta, S. T. Howell, C. Yannelis and A. Gupta. Owner incentives and performance in healthcare: Private equity investment in nursing homes. *The Review of Financial Studies*, 37(4):1029-1077, 2024. doi:10.1093/rfs/hhad082.

[16] A. D. Gandhi, Y. Song and P. Upadrashta. Private equity, consumers, and competition: Evidence from the nursing home industry. *Management Science*, 72(11):9967-9989, 2026. doi:10.1287/mnsc.2023.01486.

[17] R. T. Braun, H.-Y. Jung, L. P. Casalino, Z. Myslinski and M. A. Unruh. Association of private equity investment in US nursing homes with the quality and cost of care for long-stay residents. *JAMA Health Forum*, 2(11):e213817, 2021. doi:10.1001/jamahealthforum.2021.3817.

[18] R. Koenker and G. Bassett. Regression quantiles. *Econometrica*, 46(1):33-50, 1978.

[19] Centers for Medicare & Medicaid Services. Minimum staffing standards for long-term care facilities and Medicaid institutional payment transparency reporting. Final rule. *Federal Register*, 89 FR 40876, 10 May 2024.

[20] Centers for Medicare & Medicaid Services. Repeal of minimum staffing standards for long-term care facilities. Interim final rule. *Federal Register*, 90 FR 55687, 3 December 2025.
