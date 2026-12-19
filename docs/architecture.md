# SemiconductorIQ — Proposed Architecture

**Status:** Initial design. API, models, pipelines and deployment are not yet implemented.

## MVP system flow

```mermaid
flowchart LR
    A["UCI SECOM files"] --> B["Amit: ingestion & validation"]
    B --> C["Versioned validated records"]
    C --> D["Bipin: EDA, split, train & evaluate"]
    D --> E["Fitted preprocessing + model"]
    C --> F["Dinesh: FastAPI"]
    E --> F
    F --> G["Gourav: React dashboard"]
    F -.-> H["Dinesh: later AI investigation"]
    H -.-> G
```

## Module interfaces

| From | To | Interface |
|---|---|---|
| Data engineering | Machine learning | Validated CSV with shared schema and manifest |
| Machine learning | Backend | Versioned fitted preprocessing/model bundle, feature order and evaluation report |
| Backend | Frontend | JSON over REST; versioned API contract |
| Backend | AI agents (later) | Prediction, model explanations and data-quality evidence |

## MVP workflow

1. Download the authorized SECOM dataset and record source, attribution and raw file hashes.
2. Validate row counts, feature counts, labels and timestamp parsing. Preserve raw values and keep missing measurements as null.
3. Create a reproducible train/validation/test split before fitting any data-dependent transformation. Prefer a chronological split if timestamps and class counts support it; document the strategy.
4. Train a baseline classifier with an integrated preprocessing pipeline; fit only on training data. Evaluate with failure-class precision, recall, F1, balanced accuracy, confusion matrix and PR-AUC. Accuracy alone is insufficient.
5. Save a trusted model artifact, its schema and model metadata. Only load artifacts from verified local project outputs.
6. Serve predictions through an API and display model quality and alerts in the dashboard.
7. Evaluate AI investigation as a subsequent stage using only supplied evidence. No automatic process adjustments.

## Non-goals for MVP

- Live factory integration or actual equipment controls.
- Verified physical root-cause attribution using anonymous sensor variables.
- Production-scale distributed processing before the basic workflow works.
- Automatically executing corrective recommendations.

## Future architecture

Once the MVP passes end-to-end tests, introduce simulated sensor streaming via Kafka, distributed processing with Spark, scheduling with Airflow, experiment tracking, SHAP explanations and LangGraph-based agents. Label any simulated real-time data as simulated.

For shared fields, see [data dictionary](data-dictionary.md). For interfaces, see [API contract](api-contract.md).
