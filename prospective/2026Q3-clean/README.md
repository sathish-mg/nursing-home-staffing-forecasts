# US nursing-home staffing forecasts, July 2026 to June 2027: clean set (frozen before the data)

Second prospective set, made on 8 December 2026 (fingerprinted 17:19 UTC), before CMS published any data after 30 June
2026. Same facilities (14,387), targets and horizons as the first set in `../2026Q3/`. The stacked model (`final-all`)
is the clean replication's: the same code and settings, refit on all targets to 2026Q2, with Chronos-3 inputs made
without cross-learning (paper, Section 4). The Chronos-3 and trees files are byte-identical to the first set's; the
three `final-all` files are new, and `quarterly__hprd__chronos-3-tiny-qdaily-all.npz` adds the Chronos-3 configuration
the clean reference uses for hours per resident day at two to four quarters.

| File | What it is |
|---|---|
| `npz/` | the record: quantile forecasts per target and model, with `SHA256SUMS` |
| `forecasts.csv.gz` | the same forecasts as one CSV (format change only); columns as in `../2026Q3/README.md` |

Fingerprint (sha256 of `npz/SHA256SUMS`): `8179b820eb60fa4b46f5b1166784127b7f8c8b1057658853fc734bff8e5f9847`

```
cd npz && shasum -a 256 -c SHA256SUMS
shasum -a 256 SHA256SUMS
```

Expectation, one quarter ahead (2026Q3), in `PREDICTION_ADDENDUM.md`: about 1.5%, 4% and 5% less error than Chronos-3 for
residents, nurse hours per resident day and contract share. Scoring as for the first set, against the clean Chronos-3
reference; results are added to the repository as CMS publishes each quarter, whatever they show.

Forecasts describe staffing levels, not quality of care; a forecast for a home is not a judgement about it. Not for
enforcement, credit or rating decisions about an individual home. License: CC BY 4.0.
