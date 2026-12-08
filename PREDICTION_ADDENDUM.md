# Addendum to PREDICTION.md, 8 December 2026 (evening, before any 2026Q3 data)

`PREDICTION.md` and the first set of prospective forecasts are unchanged: their checksums are in `LOCK.md`. This
addendum is written the same day, before CMS has published any data after 30 June 2026.

## What changed

A pre-release review found that our Chronos-3 runs on quarterly series used the library's default cross-learning, in
batches that mixed several windows of the same facility. Earlier windows could see later values. This affected the
Chronos-3 inputs of the stacked model in training and test, and part of the Chronos-3 reference. Details, measurements
and the clean replication are in the paper (Section 4) and in `PROTOCOL.md`.

## First set (`prospective/2026Q3/`, fingerprint 18fb9c9a…)

Its stacked model learned from leaky Chronos-3 inputs, but at the prospective origin each facility has one window, so
its inputs are clean and weaker than the ones it learned to trust. The closest past case is the last target quarter of
the first test run: one quarter ahead, -1.0%, 1.6% and 1.3% less error than Chronos-3. **Revised expectation, one
quarter ahead (2026Q3): roughly a tie on all three targets, between about -2% and +3%.** The stated chances of a win in
`PREDICTION.md` (80%, 90%, 85%; about 65% for all three) no longer apply; we now give a win on all three below 20%.

## Second set (`prospective/2026Q3-clean/`)

The clean replication's stacked model (same code and settings, Chronos-3 inputs without cross-learning) refit to 2026Q2
and forecast the same facilities and horizons. Fingerprinted 8 December 2026, 17:19 UTC; sha256 of its `SHA256SUMS`:
`8179b820eb60fa4b46f5b1166784127b7f8c8b1057658853fc734bff8e5f9847`.

Expectation one quarter ahead (2026Q3), from the clean quarter-by-quarter record (2024Q3: 1.4%, 5.1%, 4.4%; 2025Q3:
1.9%, 3.8%, 5.4%):

| Target | Expected % less error than Chronos-3 | Range | Chance of a win (ratio and interval below 1) |
|---|---|---|---|
| Average daily residents | 1.5% | -1% to 3% | 50% |
| Nurse hours per resident day | 4% | 2% to 6% | 85% |
| Contract share of nurse hours | 5% | 2% to 8% | 80% |

The census gain one quarter ahead has been large only in January to March quarters; July to September has been 1% to
2%, so census is close to a coin flip.

## How both sets will be scored

When CMS publishes 2026Q3: rebuild the panel restricted to the 16,173 CCNs in `facility_index.csv` (new facilities would
shift the facility index used in the files), delete the cached `data/wide.npz`, copy each set's `npz/` files to
`results/forecasts/prospective/`, verify the checksums, and run `src/score_prospective.py`. The reference is the clean
Chronos-3 selection (`results/c3_by_horizon.json`: from the daily series at every horizon). Both sets are scored, and the
score of the first set under its original reference selection is reported too.
