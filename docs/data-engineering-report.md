# SECOM Data Engineering Report

## 1. Project
SemiconductorIQ – AI-Driven Predictive Quality Intelligence Platform.

## 2. Dataset
Dataset: SECOM Semiconductor Manufacturing Dataset.

## 3. Dataset Structure

| Attribute | Value |
|---|---:|
| Training records | 1,096 |
| Validation records | 235 |
| Sensor features | 590 |
| Missing training values | 31,831 |
| Sensors with missing values | 442 |
| Completely empty sensors | 0 |

## 4. Target Distribution (Training Data)

| Class | Records |
|---|---:|
| Pass (0) | 1,018 |
| Fail (1) | 78 |

The target classes are imbalanced.

## 5. Data Quality Observations

- The dataset contains missing sensor readings.
- No sensor column is completely empty in the training data.
- The target distribution is imbalanced.
- Missing values are reported but not imputed during ingestion.

## 6. Data Engineering Responsibilities

- Dataset ingestion.
- Source file integrity verification.
- Dataset structure validation.
- Missing-value reporting.
- Label validation.
- JSON data quality report generation.

## 7. Output

Generated report: `data/processed/secom_quality_report.json`

## 8. Handoff Note

The existing machine-learning pipeline handles its own preprocessing and model-related operations. This report documents the ingested data and its quality without changing the model pipeline.