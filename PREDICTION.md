# Prediction record: July to September 2026 (2026Q3)

Written 8 December 2026, before CMS published any Payroll Based Journal data after 30 June 2026. Figure:
`paper/prediction_2026Q3.png` (source `src/prediction_figure.py`). This file, the figure and the scoring script are
fingerprinted in `LOCK.md`; the forecasts themselves were frozen earlier the same day.

## What was frozen

- Forecasts for every eligible US nursing home (14,387), made from data to 30 June 2026, for 2026Q3, 2026Q4, 2027Q1 and
  2027Q2: average daily residents, nurse hours per resident day, and the share of nurse hours from contract (agency) staff.
- Models: ours ("final": boosted trees on facility facts, stacked on Chronos-3), ours without Chronos-3 ("trees"), and the
  Chronos-3 variants the comparison uses (tiny, mini, mini from daily data). Settings exactly as locked in `LOCK.md`.
- Files: `results/forecasts/prospective/`, with `SHA256SUMS`; sha256 of that file:
  `18fb9c9aa8e87c024aa58c72e588e9b2a91d2abacbaf3941d1e746bc5e80bacc`. Frozen 8 Dec 2026, 04:38 UTC.

## How it will be scored

`src/score_prospective.py`, written today and not to be changed: it checks every file against `SHA256SUMS`, scores every
frozen forecast whose quarter has at least 60 observed days, on the items all models share, with the paper's metric (scaled
quantile loss; weighted quantile loss for contract share). The comparison is against the Chronos-3 variant chosen per horizon
on 2024 data (one quarter ahead: Chronos-3 mini from daily data). The interval is a 95% bootstrap over facilities.
**A win** is a loss ratio below 1 with the whole 95% interval below 1. The 2026Q3 scores (one quarter ahead) come first;
2026Q4 to 2027Q2 follow as CMS publishes them.

## What we expect, and why

| Measure, 2026Q3, one quarter ahead | Expected: less error than Chronos-3 | Plausible range | Chance of a win |
|---|---|---|---|
| Average daily residents | 7% (loss ratio 0.93) | 1% to 10% | 80% |
| Nurse hours per resident day | 6% (0.94) | 2% to 9% | 90% |
| Contract share of hours | 10% (0.90) | 3% to 14% | 85% |
| All three at once | | | about 65% |

Interval coverage: our 80% intervals should hold the real value between 79% and 86% of the time on each measure.

**The evidence** (`results/val_by_quarter.json`, `results/test_by_quarter.json`, from `src/by_quarter.py`, computed after the
test was scored, from saved forecasts; no model was run). One quarter ahead, quarter by quarter:

- In the ten past quarters (2024 on the 2,000-facility validation sample, 2025Q1 to 2026Q2 on every facility), our model had
  less error than Chronos-3 in 9 of 10 quarters on residents, 10 of 10 on nurse hours per resident day and 10 of 10 on
  contract share. Counting only quarters where the whole interval was below 1: 7, 9 and 8 of 10.
- The lead is largest in the first quarter after the model's training data ends and shrinks as the model ages: 2024Q1
  (model trained to 2023) 6.0%, 5.0%, 9.6% less error; 2025Q1 (model trained to 2024) 7.8%, 6.8%, 10.9%. By the sixth
  quarter after training (2026Q2) it was -1.0%, 1.6%, 1.3%.
- The prospective models were refit on data to 30 June 2026, so 2026Q3 is again the first quarter after training. That is
  the main reason the expectation sits near the two first-quarter results rather than near the average of all ten.
- Coverage of our 80% intervals one quarter ahead ranged from 0.79 to 0.86 across the ten quarters.

**What could make us wrong.** Two first-quarter results are a small basis. A change in how homes report, a revision of the
data by CMS, a policy shift or an unusual quarter (a storm season, an outbreak) can affect the two models differently.
Residents is the measure where a loss is most likely: Chronos-3 already led there in the latest test quarter.

The chances are our judgement from this evidence, stated now so they can be checked; they are not the output of a model.
Whatever the result, it is published as scored, next to this file.
