# Phase 38 · SECOM offline ranking benchmark

**Decision — retain the current review system.** No candidate improved on both reference models at 23 reviews. No release, model export or automatic decisions.

Run from the repository root in an ML environment with the Phase 36 source reader, the two original files under data/raw/secom, and XGBoost and LightGBM installed.

```bash
python -m unittest tools.phase38.test_benchmark
python -m tools.phase38.benchmark
```

The benchmark writes only ignored results.local.json beside this file. It refits references in memory. Check reference_counts_match and compare software versions before interpreting a rerun. Matching counts do not guarantee identical scores.

## Design

- [UCI SECOM](https://doi.org/10.24432/C54305), McCann and Johnston, CC BY 4.0. The existing reader verifies whole-file hashes and uses timestamps for splitting. No reserved feature vectors or outcomes enter fitting, scoring or selection.
- Train on chronological prefixes of 496, 696 and 896 rows. Evaluate each on the next 200 training records. Keep equal timestamps together. The three windows contain 7, 6 and 6 failures.
- For each prefix, exclude constant sensors and sensors with over 50% missing values using that prefix alone. Use native missing-value handling. Compare plain trees with positive weight sqrt(negatives/positives) and equal average ranks of the two tree models within each batch. Break final score ties by source ID.
- Select among six challengers by total failures caught at 23 reviews per window, then mean average precision (AP), then name. Refit on all 1,096 training records. The 235 historical validation rows have been reviewed in prior phases. All comparisons are exploratory. A new performance claim requires fresh later labels.
- PR-AUC uses trapezoidal integration. AP uses recall increments. At 23 reviews, random selection expects 1.66 failures out of 17. One additional catch changes recall by 5.88 percentage points.

## Recorded offline run

python 3.12.16, numpy 2.3.5, pandas 3.1.2, sklearn 1.10.0, joblib 1.5.3, lightgbm 4.7.0, xgboost 3.4.1

Selected on training folds — XGB_plain

| Model | Fold hits at 23 | Found at 10 / 23 / 40 | Precision at 23 | Recall at 23 | AP | PR-AUC |
|---|---|---|---|---|---|---|
| RefitClassifier | Reference | 1 / 2 / 3 | 8.7% | 11.8% | 0.1010 | 0.0904 |
| RefitIsolation | Reference | 1 / 3 / 4 | 13.0% | 17.6% | 0.0949 | 0.0839 |
| XGB_plain | 1 / 2 / 3 | 0 / 1 / 3 | 4.3% | 5.9% | 0.0831 | 0.0754 |
| LGB_plain | 0 / 2 / 3 | 0 / 2 / 2 | 8.7% | 11.8% | 0.0782 | 0.0709 |
| Blend_plain | 0 / 2 / 3 | 0 / 2 / 2 | 8.7% | 11.8% | 0.0826 | 0.0739 |
| XGB_weighted | 0 / 1 / 3 | 0 / 1 / 3 | 4.3% | 5.9% | 0.0775 | 0.0707 |
| LGB_weighted | 0 / 2 / 3 | 0 / 2 / 4 | 8.7% | 11.8% | 0.0792 | 0.0722 |
| Blend_weighted | 0 / 1 / 3 | 0 / 1 / 3 | 4.3% | 5.9% | 0.0794 | 0.0723 |

The matched run reproduced 2 classifier and 3 isolation catches with one shared failure in 40 distinct reviews. A separate run with scikit-learn 1.8.0, pandas 2.2.3 and XGBoost 3.5.0 produced 3 classifier catches. Keep environments separate and do not pool these results.
