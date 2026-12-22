# Phase 39 · SECOM feature experiments

Keep the production review policy unchanged. The feature set chosen on training folds failed to improve historical validation. The drift screen merits further study with new labels.

Run in the Phase 38 ML environment from the repository root. The first two commands cover tests and the primary experiment. The last command is a separate exploratory rerun.

```bash
python -m unittest tools.phase38.test_benchmark tools.phase39.test_features
python -m tools.phase39.features
python -m tools.phase39.sensitivity
```

The scripts use Phase 38 metrics, chronological folds and selection logic. They write only ignored aggregate JSON reports in this folder. No model files, service changes or deployment are involved.

## Protocol

The existing SECOM reader checks both full source hashes and uses timestamps to identify the development windows. Reserved measurements and outcomes are excluded from modeling and evaluation. The 235 previously examined validation rows are historical evidence. They cannot provide an independent test of new decisions.

Keep the Phase 38 weighted LightGBM settings fixed. Use expanding training prefixes of 496, 696 and 896 rows followed by 200 rows each. Fit all transformations on the prefix alone. Choose by total failures found at 23 reviews per fold, then mean average precision (AP), then name. Refit on all 1,096 training records. Rank descending with ascending source ID for ties.

- Raw uses nonconstant sensors with at most 50% missing training values.
- Missing adds missing-value indicators for all sensors with varying availability and the row missing fraction.
- Products adds 28 pairwise products from the eight highest mutual-information sensors. Use training quartile bins and a separate missing category for selection. Clip standardized readings to ±5 before multiplication. Preserve missing values.
- DriftScreen compares the first and second halves of training. Exclude a sensor for an absolute median shift over one earlier interquartile range or an absolute missing-rate change of at least 10 percentage points. Skip the median test when its scale is unavailable.
- Combined adds both indicators and products to Raw. It does not exclude shifted sensors.

The diagnostic forward comparison uses all eligible raw sensors after prediction. Its counts can differ from the dashboard, which uses a different sensor population. These are statistical changes with no assigned manufacturing cause.

## Recorded run

Python 3.12.16, NumPy 2.3.5, pandas 3.1.2, scikit-learn 1.10.0, LightGBM 4.7.0, seed 42.

| Inputs | Columns | Fold hits at 23 | Mean fold AP | Validation hits at 10 / 23 / 40 | AP | PR-AUC |
|---|---:|---|---:|---|---:|---:|
| Raw | 444 | 0/2/3 | .2043 | 0 / 2 / 4 | .0792 | .0722 |
| Missing | 887 | 0/2/3 | .2390 | 0 / 1 / 2 | .0738 | .0675 |
| Products | 472 | 1/1/3 | .1987 | 1 / 1 / 3 | .0828 | .0740 |
| DriftScreen | 426 | 1/1/3 | .1914 | 0 / 3 / 5 | .0992 | .0902 |
| Combined | 915 | 0/1/3 | .2324 | 0 / 1 / 3 | .0723 | .0657 |

Four strategies tied at five total catches. Missing won the AP tie-break. Only sensor_059 appeared in the top eight of every training prefix. Pairwise Jaccard overlap ranged from 6.7% to 33.3%. The later validation window showed 4 median flags and 24 missing-rate flags among 444 eligible sensors.

Changing feature counts can change which columns LightGBM samples. The optional post-hoc check compares Raw and DriftScreen across five seeds on the same historical records. These repeats measure sensitivity to model randomness and provide no additional independent batches.

| Seed | Raw at 23 | DriftScreen at 23 | Raw at 40 | DriftScreen at 40 |
|---|---:|---:|---:|---:|
| 7 | 0 | 4 | 2 | 4 |
| 19 | 1 | 2 | 4 | 5 |
| 42 | 2 | 3 | 4 | 5 |
| 73 | 0 | 2 | 3 | 4 |
| 101 | 0 | 2 | 3 | 5 |

Both strategies found zero at 10 across all five seeds. At 23, DriftScreen exceeded Raw in all five runs but exceeded the historical Isolation Forest count of three only once. Avoid selecting the best seed from this comparison.
