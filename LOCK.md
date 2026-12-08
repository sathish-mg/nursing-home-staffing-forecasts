# Lock: tasks, metric, models and reference, fixed before the test split is read

Locked 8 Dec 2026 (India time; 7 Dec 2026 about 20:10 UTC). Until this file existed, `src/common.py` refused to build test
items, and no script had read a target dated 2025-01-01 or later for scoring or model fitting.
Authority: the plan the author approved on 7 Dec 2026 (step 6), and the author's instruction of 8 Dec 2026 to continue pending work.

## Fixed

**Data, cleaning, splits, tasks, eligibility, metrics, intervals:** as in `README.md`, "Protocol", including the contract-share
amendment. Test targets: 2025Q1 to 2026Q2. The planned chain-level task is dropped (never built).

**Model "final" (stacked).** LightGBM quantile trees, default settings in `src/run_gbm.py` (learning rate 0.05, 127 leaves,
600 rounds), trained on targets to 31 Dec 2024, never refit during the test period.
- Quarterly: cost-report attributes and ownership-change timing (`ATTR=1`); Chronos-3 tiny (quarterly series) and Chronos-3
  mini (daily series aggregated to the quarter) forecasts as features. Census trains on origins from 2021Q2; the other two on
  all origins. Spread-only interval calibration for census and hours per resident day; none for contract share.
- Daily: Chronos-3 mini forecasts as features; 15% of training items; spread-only calibration.

**Model "trees" (no pretrained model).** The same, without the Chronos-3 features. Its validation run in this exact
configuration is in progress at lock time; the configuration does not change whatever it shows.

**Not in the model:** Chronos-3 embeddings (no consistent gain), other tree settings (three tried, within 0.2%).

**Reference, chosen on validation data and not re-chosen** (`results/reference_val.json`, `results/c3_by_horizon.json`):
daily census: Chronos-3 base. Daily total hours: Chronos-3 large. Quarterly targets: the best Chronos-3 variant at each
horizon (the stricter of the two references used at the gate).

## Test procedure

1. Every facility: the two models above, the reference configurations, Chronos-3 tiny and mini, and the naive forecast.
   Scored with `ALL=1 python src/score.py test`. This is the headline table.
2. The fixed 2,000-facility sample: all five Chronos-3 sizes and variants, Chronos-2, TimesFM 3, ETS, Theta, naive, and
   the two models (their every-facility forecasts restricted to the sample). Scored with `python src/score.py test`.
   TimesFM 3's training cutoff has not been verified; it may have seen part of the test period.
3. One run. No setting is changed after any test number is seen. Anything run afterwards is labelled post hoc.

## Claims fixed in advance

- H1: on each of the three quarterly targets, "final" has a loss ratio below 1 against the reference, with the 95% interval
  below 1. This is the paper's main claim; it stands only if all three hold.
- H2: the same on daily total nurse hours.
- H3: on daily census Chronos-3 is expected to stay ahead; reported as found.
- Secondary: "trees" against the reference; coverage of 80% intervals; results by horizon; Chronos-3 by size.
- Whatever the outcome, every row is reported.

## Validation numbers the test is compared with (2,000-facility sample, `results/scores_val.md`)

| Task-target | "final" vs reference | Validation run name |
|---|---|---|
| Quarterly census | 0.951 (0.941, 0.961) | gbm-stack-cal2 |
| Quarterly hours per resident day | 0.943 (0.933, 0.953) | gbm-stack-cal2 |
| Quarterly contract share (WQL) | 0.940 (0.918, 0.962) | gbm-stack |
| Daily total nurse hours | 0.982 (0.979, 0.985) | gbm-stack-cal2 |
| Daily census | 1.009 (1.007, 1.011) | gbm-stack-cal2 |

## Checksums at lock time (sha256)

    344b5a2720cea8608e72a9972249ae830b040bcf0458d59515772c8de9dfc345  src/common.py
    ff2041fa53e553b3d9e7a8612289f3c935dfdedde99f968a074544880194c6ba  src/run_gbm.py
    d1c0162ea4ed4d032a2d0e0e51e5978a173e2990ba23ad5263074e7a1d7facc6  src/run_zeroshot.py
    b9212bd46f84b837b34aa73e8966c962c76d4a6e56168faa43a54e4840b503a6  src/score.py
    327d1b0c8a0290582acece7b5dee72c1cfdafb1a2e7838f0714c23a57f928910  src/attributes.py
    d57eb32201a56875f5d874f5d6adc9e57827743efa9ddfd10926c99cb8210b19  src/build_panel.py
    6895e948681462f96d3c871cdbeea49e67ee6eae452bbe7bf19c06ad80fa883c  src/run_stats.py
    318f855590a76c6d14d1be9b02618299768ba0360dc2d926e7a5d55b351b22d0  src/run_timesfm.py
    86f8082e1d564419fbbce146f6506ee231597580e6ff5ada8b6933b1604618ca  results/scores_val.json
    735f8d8c752a95b1d7c754afd8483f1d6acc3aed32c472e33d1c8479c7d61970  results/reference_val.json
    174e20a91f34654960e5d6160e94e4361c111cc30f944f22c9faeb893169f009  results/c3_by_horizon.json

## Changes after the lock

- 2026-12-07T20:16:33Z: `src/score.py` only. A task-target whose reference forecasts are not finished is skipped with a note
  instead of stopping the script, so partial tables can be printed while the long reference runs finish. No model, item,
  metric or reference rule changed. New sha256: 7326e059f4f2b936af1a9f03a8286b1b85238103897866904f49924d1bc2ec52
- 2026-12-08T02:25Z: the local machine lost power at 01:46 UTC during the test run. Every test forecast file written
  before then loads; the jobs that had not finished were rerun with the same commands (`test_resume.sh`): TimesFM 3
  quarterly, Chronos-3 base (sample), Chronos-3 large (every facility daily total hours, and sample), ETS/Theta.
  No locked file or setting changed (checksums of common.py, run_gbm.py and score.py rechecked: as above).
- 2026-12-08T02:50Z: added `src/prospective.py` (new file; locked files unchanged and reused as they are) for the
  prospective round: origin 2026Q2, the locked models refit on every target to 2026Q2. `src/ownership.py` and the new
  `src/buyer_types.py` serve the ownership analysis only and do not affect any test score.
- 2026-12-08T04:38Z: prospective forecasts frozen (origin 2026Q2). sha256 of `results/forecasts/prospective/SHA256SUMS`:
  18fb9c9aa8e87c024aa58c72e588e9b2a91d2abacbaf3941d1e746bc5e80bacc
- 2026-12-08T13:38Z: test run complete. Every-facility result (`results/scores_test_all.md`): H1 holds (0.948, 0.962,
  0.947, all intervals below 1); H2 holds (daily total nurse hours 0.985, interval 0.984 to 0.986, against Chronos-3
  large); H3 as stated (daily census 1.023, Chronos-3 ahead). Sample with all baselines: `results/scores_test.md`.
  sha256 scores_test_all.json: bd27d6856144a108bdc20985a956a677867cdb1e8687b905d5d98a53268adeda
  sha256 scores_test.json: 1624ce9f25117f6a1b36a7280765450640f2198377e89c78cc420a41e4c06466
- 2026-12-08T14:18Z: prediction record for 2026Q3 written before any 2026Q3 data was published (`PREDICTION.md`). Post hoc
  quarter-by-quarter analysis of saved val and test forecasts (`src/by_quarter.py`) informs it; no model was run. sha256:
    d83e9d28764b182f270202befd9c39a505b4fddd6be9281305043bdd306d660d  PREDICTION.md
    e19f81b807ec5216df95160cdbd9440371286ca66bd9e53fde8b8e846f9108be  paper/prediction_2026Q3.png
    0e07e36503927aa7ba39d55ffabb12a6effe289617eb73164d4ab451f26e75ce  paper/prediction_2026Q3.svg
    eda54d03cc4ba399274f617a6b1b91cdb1ccbd2fff4384643e91be49ea6bae32  src/score_prospective.py
    07170637642196319d71461f8968c1e3b1b028f173aafb0110bbcc41935e34f9  src/prediction_figure.py
    fcd7d243fc93ee8d68b444b2631f1cf0c2175592b44a1d4d024f4382a424b4e1  results/val_by_quarter.json
    49b2c2e097ff79fc67313fc5d515dfbec34c6fde08fbaf9f8307c4f50d2be7c9  results/test_by_quarter.json
- 2026-12-08T14:44Z: added analyses A, B, C (README, specified before running; post hoc). No locked file or
  score file changed. sha256:
    bd6e5d3880e2b0392a67443015e441b1718febda171e2f7ca8fad85edfcd3157  src/early_warning.py
    813909322b1a7192d9e5790f52f1867bb76f8573268c841ffaacd969d35dd304  src/gain_breakdown.py
    39d8d6ec73817ddc69af74774a6e482bbbe8c78b4cf9a5771f4116170d3dd0ed  src/run_finetune.py
    229243ba302f7d8b5d15c189a8514b0c299a7b5a1ab3e3d2c637b941b99a59ab  src/score_finetune.py
    f58d3ca71374203e224fb7aabd519bc687f06428fb2022b706ce64d0b3c1668e  results/early_warning.json
    b0d29c889601dd033daea38f99eea22f868c95f2e0117c50aa5797ba6fcdb91e  results/gain_breakdown.json
    3424b38685e21c022b8bc2b9c1f4d3aa7e1e176afcbc3d5870ec3b5ac39a6c14  results/finetune_val.json
    28a60c1887081e4d2ed662c816822b499c884a5b8b17d181b2be3236044e52db  results/finetune_test.json

## Amendment, 8 Dec 2026 (evening)

The locked test run used Chronos-3 forecasts made with library-default cross-learning across a batch that mixed a
facility's windows; see the README amendment of the same date. A clean replication with unchanged code and settings
(Chronos-3 direct quarterly runs regenerated with `--no-cross`) is the paper's main result from this date; the locked
scores above stay on record unchanged.

- 2026-12-08T17:19Z: second prospective set from the clean replication's model fingerprinted (sha256 of SHA256SUMS:
  8179b820eb60fa4b46f5b1166784127b7f8c8b1057658853fc734bff8e5f9847). Expectation revised in PREDICTION_ADDENDUM.md
  (sha256 0d56685bf1f0a2608108464b171fab02211355dd522f4bb9ab3cbf619b0327ec), written before any 2026Q3 data. The first set and PREDICTION.md are unchanged.
