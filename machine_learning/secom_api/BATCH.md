# SemiconductorIQ · Phase 9
## Batch review for the SECOM demo

The Phase 8 endpoint scores one row. This extension orders a batch twice, once by classifier score and once by anomaly score. It adds four files and reuses the Phase 8 environment and local models. No training or package installation is needed if the Phase 8 check already passes.

### Local run

Start on a branch containing the Phase 8 export code. Extract the ZIP into the project root. Stop the previous API on port 8001 with Ctrl+C. MLflow can remain on port 5000.

**Terminal 1** · Git Bash

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m unittest machine_learning.secom_api.test_batch -v
python -m uvicorn machine_learning.secom_api.batch:app --host 127.0.0.1 --port 8001
```

**Terminal 2** · Git Bash

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m machine_learning.secom_api.check
python -m machine_learning.secom_api.check_batch
```

The second check compares selected IDs, ranks and both scores with local model outputs. It also compares counts against the Phase 8 manifest, forces a score tie and deliberately sends four invalid batches. It reads source files using the original integrity and time checks. Only validation records are submitted for scoring. Failure labels stay in the evaluation process.

Open [Swagger](http://127.0.0.1:8001/docs) and expand **POST /api/v1/review/batch**. The check creates two files in the existing ignored `machine_learning/secom_api/local/` directory.

- `batch_example.json` contains ten validation records for trying the endpoint. This small batch has one slot per model.
- `batch_queues.json` contains the full validation response. Use this locally to preview the review lists. Keep both generated files out of Git.

### Reading the full validation result

| Measure | Expected from earlier validation |
|---|---:|
| Records / known failures | 235 / 17 |
| Review slots per model | 23 |
| Classifier catches | 2 |
| Isolation Forest catches | 3 |
| Failures selected by both | 1 |
| Distinct failures across both lists | 4 |
| Failures missed by both | 13 |

The two models can select the same passing records too. `shared_reviews` counts all overlaps, while `shared failures` counts only the overlap among known failures. The combined workload is 46 minus shared reviews. When capacity is 23, use one queue at a time. The union needs a separate budget. These figures describe earlier validation and cannot establish future performance.

### Interface for the team

- **Amit** · Send a JSON object with a `records` list of 10–500 items for this local demo. Each record requires a unique `record_id` such as `secom-001097` based on the one-based original row, plus `features` with 590 ordered measurements from `sensor_000` through `sensor_589`. Use null for missing values and keep labels out. Preserve original IDs when rows are shuffled. Confirm sensor order using `GET /api/v1/model/status`.
- **Bipin** · Run both checks. The budget is floor(batch size / 10) per model. Scores sort descending, ties by ascending source ID. This endpoint makes no automatic quality decision. Avoid scoring the historical test period again.
- **Gourav** · Show `classifier` and `isolation_forest` as separate tabs. Each entry includes `record_id`, `rank`, `failure_score`, `anomaly_score`, `missing_sensors` and `in_both`. Show `reviews_per_model`, `shared_reviews` and `unique_reviews` above the tabs. Do not show a score as a calibrated failure probability.
- **Dinesh** · To connect the shared backend later, keep its health route and add the following router once after creating the FastAPI app. The Phase 8 scoring router is separate. Both already include the `/api/v1` prefix. Confirm there are no duplicate routes. The standalone demo already includes both.

```python
from machine_learning.secom_api.batch import router as batch_router
app.include_router(batch_router)
```

For local integration on another port, run `python -m machine_learning.secom_api.check_batch --port 8000` when both routers are available there. This package leaves the shared backend unchanged.

### Troubleshooting

- A 404 on the new route usually means the Phase 8 server is still running. Restart with `batch:app`.
- A 503 means the local bundle is unavailable. Check the original environment and export files. Only load locally trusted model files.
- A 422 during an ordinary request calls for checking the batch size, unique IDs, features and absence of labels. Four intentional 422 responses at the end of the check are expected.

### Commit after checks pass

```bash
git add machine_learning/secom_api/{batch.py,check_batch.py,test_batch.py,BATCH.md}
git diff --cached --name-only
git commit -m "feat(ml): add separate batch review queues and validation checks"
git push -u origin HEAD
```
