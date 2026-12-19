# SemiconductorIQ — Proposed API Contract

**Status:** Draft v1 for discussion. These routes are not implemented yet.

Base path for domain endpoints: `/api/v1`. The health check is independent.

## Endpoints

| Method | Path | Purpose | Owner |
|---|---|---|---|
| GET | `/health` | Service liveness | Dinesh |
| GET | `/api/v1/quality/summary` | Counts of available labeled records | Dinesh + Amit |
| POST | `/api/v1/predict` | Model-based quality prediction | Dinesh + Bipin |
| POST | `/api/v1/investigations` | Evidence-based AI report (later) | Dinesh |

### GET /health

Expected 200 response when backend is running:

```json
{"status":"ok"}
```

This endpoint does not imply that a trained model or dataset is available.

### GET /api/v1/quality/summary

Proposed fields: `total_records`, `passed_records`, `failed_records` (nonnegative integers). Counts refer to the selected validated dataset, not predicted results.

### POST /api/v1/predict

Request schema:
- `record_id`: optional string for tracing.
- `features`: array of exactly 591 finite numbers or nulls, in original sensor order `sensor_000` through `sensor_590`. Nulls are handled by the fitted preprocessing pipeline. Target labels must not be included.

Proposed response example (illustrative):

```json
{
  "record_id": "secom-example",
  "predicted_label": 1,
  "failure_score": 0.81,
  "model_version": "baseline-v1"
}
```

The response is fictional and not an actual model result. If used, `failure_score` must be defined in model metadata and is not necessarily a calibrated probability. Return null if no compatible score is available. The binary label mapping is 0 = pass, 1 = fail.

### Errors

- 422: invalid feature length or invalid values.
- 503: dataset or trained model is not available for the requested operation.
- Log diagnostic details securely; return a readable, non-sensitive error response.

## Integration rules

- Frontend can develop against documented mock responses, clearly marked as mock, until APIs exist.
- Backend must validate incoming values and use the exact trained feature order.
- Preserve versioned preprocessing and model artifacts together.
- Any schema or API change needs agreement from data, ML, backend and frontend module owners.
- Investigations must cite evidence and label uncertainty; physical root causes cannot be guaranteed from anonymized features.
