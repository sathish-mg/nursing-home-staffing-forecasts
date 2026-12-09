# CareAhead: forecasting occupancy and staffing for 15,000 US nursing homes

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24995517.svg)](https://doi.org/10.5281/zenodo.24995517)

An open benchmark built on nine and a half years of public CMS Payroll Based Journal data (2017Q1 to 2026Q2, 16,173
nursing homes, 50.5 million facility-days), a comparison against Amazon's Chronos-3 and other pretrained forecasters, a
pooled model that beats Chronos-3 at quarter horizons, and prospective forecasts for July 2026 to June 2027 fixed before
CMS published the data.

**Paper:** [`paper/paper.pdf`](paper/paper.pdf) · **Data and forecast files:** [Hugging Face](https://huggingface.co/datasets/sathish-mg/nursing-home-staffing-forecasts)
· **Prediction on record:** [`PREDICTION.md`](PREDICTION.md) and [`PREDICTION_ADDENDUM.md`](PREDICTION_ADDENDUM.md)

## Results (test 2025Q1 to 2026Q2, every facility)

Loss ratio to the best Chronos-3 configuration chosen on validation data (below 1 is better), 95% bootstrap interval.

| Target | Our model (stacked) | Trees, no Chronos-3 |
|---|---|---|
| Average daily residents, 1 to 4 quarters ahead | **0.940** (0.937, 0.943) | 0.954 |
| Nurse hours per resident day, 1 to 4 quarters ahead | **0.941** (0.936, 0.945) | 0.950 |
| Contract share of nurse hours, 1 to 4 quarters ahead | **0.901** (0.894, 0.908) | 0.911 |
| Daily total nurse hours, 28 days ahead | **0.985** (0.984, 0.986) | 0.995 |
| Daily census, 28 days ahead | 1.023 (Chronos-3 ahead, as stated in advance) | 1.032 |

Also in the paper:
- How Chronos-3 is asked matters more than its size: forecasting the daily series and aggregating beats forecasting the
  quarterly series by 4% to 13%, and the largest model is never the best.
- A light fine-tune of Chronos-2 does not close the gap.
- The model's probabilities give better-calibrated early warning of a large fall in residents (Brier score 22% lower a
  year ahead), but Chronos-3 ranks homes better.
- Three quarters after a change of owner, homes hold 6.6% more residents than expected while nurse time per resident
  falls 1.4% (descriptive; aggregates only).

### A correction before release: Chronos-3 cross-learning

Chronos-3's library forecasts with cross-series learning on by default. Our first, locked test run passed several
windows of the same facility in one batch, so earlier windows could see later values. A pre-release review found it; the
paper (Section 4) measures it and reports a clean replication, with unchanged code and settings, as the main result.
The first run (stacked model 0.948, 0.962, 0.947) is kept in `results/first_run_leaky/`. If you run Chronos-3 (or
Chronos-2 with `cross_learning=True`) in a rolling-origin backtest, batch by origin or turn cross-learning off.

## Prospective round: forecasts frozen on 8 December 2026

| Set | Model | Fingerprint (sha256 of `SHA256SUMS`) |
|---|---|---|
| [`prospective/2026Q3/`](prospective/2026Q3/) | first run's model (trained on leaky Chronos-3 inputs) | `18fb9c9aa8e87c024aa58c72e588e9b2a91d2abacbaf3941d1e746bc5e80bacc` |
| [`prospective/2026Q3-clean/`](prospective/2026Q3-clean/) | clean replication's model | see its README |

Both cover 14,387 homes for 2026Q3 to 2027Q2 and will be scored with `src/score_prospective.py` as CMS publishes each
quarter, and the result added here, whatever it is.

## Repository

| Path | Contents |
|---|---|
| `paper/` | the paper (PDF and Markdown source), figures, build script |
| `src/` | panel building, models, scoring, analyses (one script per step; each file's docstring says how to run it) |
| `scripts/` | command sequences for the first test run, the prospective round, fine-tuning, and `clean_replication/` |
| `results/` | validation and test scores and analyses, clean replication; `first_run_leaky/` the first run |
| `PROTOCOL.md` | the project record: protocol, decisions and amendments with dates |
| `LOCK.md` | what was locked before the test, with checksums, and every change after it |
| `PREDICTION.md`, `PREDICTION_ADDENDUM.md` | the stated expectations for 2026Q3, written before the data |
| `prospective/` | the frozen forecasts (`npz/` with checksums, `forecasts.csv.gz`) and their cards |
| `data/raw/manifest.tsv` | every source file: URL, size, rows, sha256 |

## Reproduce

1. Download the CMS files listed in `data/raw/manifest.tsv` (`src/box_download.py`). Build the panel and attributes:
   `src/build_panel.py`, `src/attributes.py`, `src/buyer_types.py`.
2. Baselines: `src/run_stats.py`, `src/run_zeroshot.py` (naive, Chronos-2, Chronos-3; pass `--no-cross` for Chronos-3
   on quarterly series), `src/run_timesfm.py` (TimesFM needs its own environment).
3. Our model: `src/run_gbm.py` (settings in `LOCK.md`; the exact commands are in `scripts/cpu_test.sh`). Score:
   `ALL=1 src/score.py test` (every facility) and `src/score.py test` (2,000-facility sample).
4. The clean replication is `scripts/clean_replication/`, run in order: `clean_gpu*.sh`, `clean_cpu_val.sh`,
   `clean_cpu_test.sh`, `clean_analyses.sh`, `clean_prospective.sh`. One RTX 4060 (8 GB) and 32 CPU threads suffice.

Python 3.12; package versions in `requirements.txt`. Quantile outputs are not constrained: sort them, and clip contract
share at zero.

## Intended use

For planning and research. Not for enforcement, credit or rating decisions about an individual home: a typical miss is
about 3 residents a quarter, the forecasts are built on lagged public data, and they describe staffing levels, not
quality of care. The ownership analysis reports aggregates only.

## License and data

Code: MIT (`LICENSE`). Forecasts, scores and derived data: CC BY 4.0 (`LICENSE-DATA.md`); TimesFM 3 forecasts are not
redistributed. Source data: CMS public files, US public domain.

## Citation

See `CITATION.cff`. Sathish Kumar Palanisamy, MindGryd Software Private Limited · sathish@mindgryd.com
