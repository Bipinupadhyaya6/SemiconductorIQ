# SemiconductorIQ · Phase 8
## Local model export and FastAPI review scores

Extract the full archive at `D:/SemiconductorIQ/`. It adds one notebook and a new `machine_learning/secom_api/` package. It leaves the existing backend and notebooks intact. Use the original Phase 6 Python environment for export and serving. MLflow tracking can run separately.

### Run in Git Bash

Use either notebook 10 **or** these terminal commands. The notebook uses the same modules.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m pip install -r machine_learning/secom_api/requirements-api.txt
python -m machine_learning.secom_api.export
python -m uvicorn machine_learning.secom_api.api:app --host 127.0.0.1 --port 8001
```

After export succeeds and the server starts, open [Swagger UI](http://127.0.0.1:8001/docs). In a second terminal run the checks.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m machine_learning.secom_api.check
```

Expect two successful GET requests, one successful POST with matching scores and six intentional HTTP 422 responses. The last line should say **API verified**. To try another call, paste the full contents of `machine_learning/secom_api/local/example.json` into the Swagger request body. Stop the server with Ctrl+C.

### Inputs and reproducibility

- Original `data/raw/secom/secom.data` and `secom_labels.data` with unchanged file hashes.
- Phase 5 and 6 reports in `machine_learning/evaluation/`. The original models used Python 3.15.2, NumPy 2.5.5, pandas 3.1.2 and scikit-learn 1.10.0 according to the project records. Use your working kernel. The requirements file adds the API packages only.
- The exporter reads source bytes for integrity and timestamps for partitioning. Only training and validation measurements and labels are parsed. Training stops before 2008-09-26 03:12. Validation ends before 2008-10-05 19:45. The 236 later records are excluded from fitting and scoring.
- The two models share median imputation fitted on 444 eligible training sensors. The classifier adds standardization, 40 selected inputs and four row summaries. The detector uses the 444 imputed values.
- The export checks the selected sensors, validation counts, review overlap and average precision against prior work. It compares all 235 validation score pairs before and after serialization. A mismatch should be investigated before changing the reference reports.
- The generated `local/` files are ignored by Git. Run the exporter yourself. Joblib can execute code during loading. Only load artifacts you generated in a trusted environment. The hash detects accidental corruption and cannot prove authorship. Restart the API after a new export.

### Proposed handoff to the team

The original draft API listed 591 measurements and a binary prediction. The verified files contain **590** sensor columns. Agree on this schema with the team before merging changes to the shared backend or dashboard. Update `docs/api-contract.md` and `docs/data-dictionary.md` to match the measured file layout.

| Route | Behavior |
|---|---|
| GET `/health` | Service liveness only |
| GET `/api/v1/model/status` | Checks bundle readiness, version, input size and sensor order hash |
| POST `/api/v1/predict` | Returns two experimental scores and the missing sensor count |

Supply an optional string `record_id` and an ordered `features` array with exactly 590 numbers or nulls, from `sensor_000` through `sensor_589`. Exclude labels and timestamps. At least one eligible reading is required. Array length alone cannot detect swapped sensors. Data engineering should construct arrays by ordered name and confirm the sensor order hash. Malformed requests return 422 and unavailable bundles return 503.

| Response field | Meaning |
|---|---|
| `failure_score` | Classifier score for the failure class, without a calibration guarantee |
| `anomaly_score` | Negative Isolation Forest score_samples, increasing with unusualness |
| `model_version` | Recipe identifier. See the local manifest for the artifact hash |
| `record_id`, `missing_sensors` | Request identifier and number of missing raw measurements |
| `review_only` | True. No automatic pass/fail decision or ranking cutoff |

The classifier caught 1 of 9 failures in 23 reviews on the original reserved test. Isolation Forest caught 3 of 17 in **validation**. These figures come from different cohorts. Use this local demo to verify integration. A fresh evaluation is needed before operational decisions.

### Optional integration with the shared FastAPI app

First check that the backend has no conflicting routes. With the repository root on the Python path and the same dependencies installed, add the following after creating the shared FastAPI app. Keep its existing health endpoint.

```python
from machine_learning.secom_api.api import router as secom_router
app.include_router(secom_router)
```

The router already includes `/api/v1`. Each teammate needs their own export and matching environment. This standalone demo has no public authentication layer. Keep it on localhost.

### Pull request

Clear notebook outputs, check the branch and preview staged paths. Do not stage the generated local folder, raw data or environments.

```bash
git status --short
git add machine_learning/notebooks/10_secom_model_export.ipynb machine_learning/secom_api/
git diff --cached --name-only
```

After checking the file list, commit and push the feature branch.

```bash
git commit -m "feat(ml): export SECOM review models and add local FastAPI checks"
git push -u origin HEAD
```
