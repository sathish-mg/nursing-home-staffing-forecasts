---
# Hugging Face dataset card metadata (ignored by GitHub)
license: cc-by-4.0
pretty_name: US nursing-home staffing forecasts, July 2026 to June 2027 (frozen before the data)
tags: [time-series, forecasting, healthcare, nursing-homes, chronos, prospective-evaluation]
size_categories: [100K<n<1M]
configs:
  - config_name: default
    data_files: forecasts.csv.gz
---

# US nursing-home staffing forecasts, July 2026 to June 2027

Forecasts for every eligible US nursing home (14,387), made from public Medicare Payroll Based Journal data up to
30 June 2026, **before Medicare published any later data**. They are fixed: each file carries a SHA-256 fingerprint, and the
fingerprints were recorded on 8 December 2026. As Medicare publishes each quarter, the forecasts are scored in public with
the rule written below, whatever the result.

![Our prediction for July to September 2026](prediction_2026Q3.png)

## What is forecast

For each home and each of the four quarters 2026Q3, 2026Q4, 2027Q1 and 2027Q2:

| `target` | Meaning |
|---|---|
| `avg_daily_residents` | average number of residents per day over the quarter |
| `nurse_hours_per_resident_day` | paid nurse hours (RN, LPN and aide) per resident day |
| `contract_share_of_nurse_hours` | share of those hours worked by contract (agency) staff, 0 to 1 |

Each forecast is a distribution, given as nine quantiles (`q10` … `q90`): there is a 10% chance the real value is below
`q10`, 50% below `q50`, and so on. `q10` to `q90` is the 80% range.

| `model` | What it is |
|---|---|
| `ours` | boosted trees on facility facts (size, payer mix, occupancy, finances, contract-staff use, ownership changes, trends at similar homes), stacked on Chronos-3 forecasts |
| `ours_without_chronos3` | the same model without the Chronos-3 inputs |
| `chronos3_tiny`, `chronos3_mini` | Amazon Chronos-3, zero-shot, on each home's quarterly series |
| `chronos3_mini_from_daily` | Chronos-3 mini on the daily series, summed over the quarter |

The comparison uses the Chronos-3 variant chosen for each horizon on 2024 data, before any test: one quarter ahead,
`chronos3_mini_from_daily`; two quarters ahead, `chronos3_mini_from_daily` (residents), `chronos3_mini` (nurse hours per
resident day) or `chronos3_tiny` (contract share); three and four quarters ahead, `chronos3_tiny`.

## Files

| File | Contents |
|---|---|
| `forecasts.csv.gz` | every forecast, one row per home, target, quarter and model (850,500 rows). Columns: `ccn` (CMS certification number), `target`, `quarter`, `horizon` (1 to 4), `model`, `q10` … `q90` (sorted). |
| `npz/` | the original forecast files and `SHA256SUMS`, the record that is fingerprinted |
| `PREDICTION.md` | what we expect for 2026Q3 and why, written before the data |
| `prediction_2026Q3.png`, `.svg` | the figure above |
| `score_prospective.py` | the scoring script, fixed before the data |

The CSV is a reformatting of the `npz` files (quantiles sorted; 5 significant digits); the `npz` files are the record.

## Verify that nothing changed

```
cd npz && shasum -a 256 -c SHA256SUMS
shasum -a 256 SHA256SUMS
# 18fb9c9aa8e87c024aa58c72e588e9b2a91d2abacbaf3941d1e746bc5e80bacc
```

## How the forecasts will be scored

Every forecast whose quarter has at least 60 observed days, on the homes all models cover. Metric: scaled quantile loss
(for contract share, weighted quantile loss), as a ratio to the Chronos-3 comparison model (the clean selection: Chronos-3 from the daily series at every horizon), with a 95% bootstrap interval
over homes. A **win** is a ratio below 1 with the whole interval below 1. Scores are added to this repository as each quarter
is published: 2026Q3 first (expected around January 2027), then 2026Q4, 2027Q1 and 2027Q2.

## Context

The model and benchmark are described in the paper, *CareAhead: Forecasting Occupancy and Staffing for 15,000 US Nursing Homes from Public Payroll Data* (`paper/paper.pdf` in https://github.com/sathish-mg/nursing-home-staffing-forecasts).

**Note added 8 December 2026 (evening), before any 2026Q3 data.** This set's stacked model was trained on Chronos-3
inputs that leaked later values through the library's default cross-learning (paper, Section 4). At this origin its
inputs are clean, so it is expected to do worse than its test record suggested: roughly a tie with Chronos-3 (see
`PREDICTION_ADDENDUM.md`). A second set from the clean replication's model is in `prospective/2026Q3-clean/`. The files
here are unchanged and both sets will be scored.

## Data source and license

Source data: CMS Payroll Based Journal daily nurse staffing and SNF cost reports (data.cms.gov), US public domain. Forecasts
in this repository: CC BY 4.0. Code: MIT. Forecasts describe staffing levels, not quality of care; a forecast for a home is
not a judgement about it.

## Citation

See `CITATION.cff`.
