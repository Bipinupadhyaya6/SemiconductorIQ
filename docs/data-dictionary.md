# SemiconductorIQ — Data Dictionary

**Status:** Proposed v1 schema; confirm together before implementing ingestion and model training.

## Dataset source

UCI SECOM: https://archive.ics.uci.edu/dataset/179/secom

Citation: McCann, M. & Johnston, A. (2008), SECOM, UCI Machine Learning Repository. DOI: https://doi.org/10.24432/C54305. License: CC BY 4.0.

The published dataset contains 1,567 records and 591 real-valued features. It provides a measurement file and a separate file with class labels and timestamps. Missing feature values are present. The original labels are -1 (pass) and +1 (fail). Feature meanings and physical units are not identified.

## Proposed normalized schema

| Field | Type | Description |
|---|---|---|
| `record_id` | string | Stable generated identifier based on raw row index, e.g. `secom-000001` |
| `timestamp` | datetime or null | Original test time parsed consistently; record parsing failures; do not invent timezone |
| `sensor_000` … `sensor_590` | float or null | 591 anonymous source features in original zero-based column order |
| `quality_label` | integer | 0 = passed, 1 = failed; derived from original source labels |

### Example (abbreviated; illustrative only)

```csv
record_id,timestamp,sensor_000,sensor_001,...,sensor_590,quality_label
secom-000001,2008-01-01T08:00:00,1.25,2.10,...,0.43,0
```

The example numbers and timestamp are synthetic format examples, not actual SECOM records. Real CSVs must include all 591 sensor columns, with no ellipsis column.

## Validation and preprocessing rules

- Join features and labels by original row position before sorting, filtering or deleting rows. Verify both input files contain the same number of records.
- Preserve raw files and keep a dataset manifest documenting source, date and hashes.
- Validate exactly 591 feature columns, nonduplicate generated IDs and permitted source labels.
- Convert documented missing tokens into null values; report invalid numeric or timestamp values.
- Do not infer feature names, units or physical process parameters from anonymous columns.
- Flag suspected duplicate measurements; do not remove them without checking alignment and label/timestamp context.
- Keep the target label out of model input features.
- Fit missing-value imputation, scaling and feature selection **only on training data**, and reuse the fitted preprocessing pipeline for validation, test and inference.
- Do not oversample before splitting. Document the imbalance handling strategy.

## Outputs (proposed)

- Validated records: `data/processed/secom_validated.csv` (generated locally, not automatically committed).
- Source and schema manifest: `data/processed/secom_manifest.json`.
- Small, authorized sample: `data/sample/` with attribution.

Amit owns the data loading/validation implementation. Bipin owns model-specific preprocessing and split/evaluation decisions. Both must agree on the schema before implementation.
