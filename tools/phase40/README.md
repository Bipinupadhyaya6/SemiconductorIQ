# Phase 40 · Comparing review queues

Run from the repository root with Phases 38 and 39 present and their ML dependencies installed.

```bash
python -m unittest tools.phase38.test_benchmark tools.phase39.test_features tools.phase40.test_ranking
python -m tools.phase40.ranking
```

This offline experiment writes only an ignored aggregate results.local.json file. It neither exports fitted weights nor changes the running review queue. The existing reader verifies source hashes and uses timestamps to separate development records. No reserved measurements or outcomes are modeled.

## What the strategies do

All policies use a fixed number of distinct reviews. The three standalone rankings are diagnostic comparisons. Each starts with descending score and ascending source ID for ties.

- Merged reproduces Phase 37. At every rank, consider the classifier then Isolation Forest. Skip duplicates.
- ThreeWay adds DriftScreen third at each rank. At a fixed budget this can displace records selected by Merged.
- RRF10 and RRF60 use reciprocal rank fusion. Sum 1 / (k + rank) across all three models using one-based ranks. Sort descending, breaking ties by source ID. Smaller k gives more weight to the first few positions.

Each training prefix refits all three models and determines its own eligible sensors. The reference implementation permits a variable number of eligible sensors for these folds. Before validation reporting it checks the full-training refit against the original scoring code and verifies the historical review counts.

Selection uses training prefixes of 496, 696 and 896 records with 200 subsequent records per fold. Choose among the four policies by total catches at 23, then 10, then 40 reviews, then summed average precision. Exact ties favor the first listed policy. AP is based on the final ordering including tie breaks. The 235 historical validation records have been examined previously. DriftScreen was chosen for this study after Phase 39, so validation remains exploratory.

Only DriftScreen changes seed in the stability check. J@23 is the average intersection size divided by union size across all ten pairs of 23-record sets. It measures membership overlap, not ordering within a set. A fixed policy that never uses DriftScreen has overlap 1 by construction. The five seeds reuse the same validation records and do not represent independent tests.

## Historical results

python 3.12.16, numpy 2.3.5, pandas 3.1.2, sklearn 1.10.0, joblib 1.5.3, lightgbm 4.7.0

Seed 42 for the primary comparison. The last column follows seed order 42, 7, 19, 73, 101.

| Strategy | Fold catches at 23 | Validation at 10 / 23 / 40 | AP | J@23 | Catches at 40 across seeds |
|---|---|---|---:|---:|---|
| Classifier | 2 / 2 / 3 | 1 / 2 / 3 | 0.1010 | 1.000 | [3, 3, 3, 3, 3] |
| Isolation | 2 / 1 / 0 | 1 / 3 / 4 | 0.0949 | 1.000 | [4, 4, 4, 4, 4] |
| DriftScreen | 1 / 1 / 3 | 0 / 3 / 5 | 0.0992 | 0.616 | [5, 4, 5, 4, 5] |
| Merged | 4 / 2 / 2 | 0 / 2 / 4 | 0.0951 | 1.000 | [4, 4, 4, 4, 4] |
| ThreeWay | 4 / 2 / 4 | 0 / 2 / 5 | 0.0968 | 0.834 | [5, 6, 5, 5, 5] |
| RRF10 | 4 / 2 / 4 | 1 / 1 / 4 | 0.1030 | 0.857 | [4, 4, 3, 4, 3] |
| RRF60 | 3 / 2 / 4 | 1 / 2 / 4 | 0.1062 | 0.841 | [4, 4, 4, 3, 3] |

Training selected ThreeWay. It tied Merged at 23 reviews across all five seeds and missed 15 of 17 failures. At 40 it found five in the primary run, versus four for Merged. Keep production unchanged pending fresh independent evidence.
