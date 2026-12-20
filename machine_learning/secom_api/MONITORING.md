# SemiconductorIQ · Phase 11
## Sensor drift and model score monitoring

This extension adds a historical validation dashboard and an on-demand API for comparing new batches. It uses the Phase 8 local model export and the Phase 10 application. It adds six files and needs no extra packages.

### Setup in Windows Git Bash

Merge the Phase 10 pull request first. Extract this ZIP at `D:/SemiconductorIQ/` on your new branch and stop the previous API server with Ctrl+C. Leave the existing export in `machine_learning/secom_api/local/`.

**Terminal 1**

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m unittest machine_learning.secom_api.test_monitoring -v
python -m machine_learning.secom_api.drift
python -m uvicorn machine_learning.secom_api.monitoring:app --host 127.0.0.1 --port 8001
```

**Terminal 2**

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m machine_learning.secom_api.check_monitoring
```

Open [Monitoring](http://127.0.0.1:8001/monitor), [Case review](http://127.0.0.1:8001/review) or [Swagger](http://127.0.0.1:8001/docs).

### What the checks mean

1. The builder reads the original source hashes and timestamps, then parses only the 1,096 training and 235 validation measurements and labels. It does not fit models or score the 236 reserved rows.
2. The sensor reference uses the training period before imputation. For each sensor, divide the change in its median by the training interquartile range (75th percentile minus 25th percentile). Exclude unavailable or zero denominators and missing medians. Flag absolute changes strictly above 1 IQR.
3. For all 590 sensors, subtract the training missing rate from the current missing rate. Flag absolute changes strictly above 10 percentage points. Negative changes mean fewer missing measurements. The distinct total counts sensors once across the two checks.
4. The historical reference for model scores uses validation data. The dashboard reports the median, 90th percentile and maximum for each model separately. Validation outcomes come from the stored split and are checked against the Phase 8 manifest.
5. The checker independently reproduces the Phase 4B calculations, sends the validation features through the new endpoint and confirms that the same batch produces zero score differences. Two intentional HTTP 422 responses test a short batch and an injected target label.

Your earlier Phase 4B result was 460 measurable sensors, 5 median shifts and 40 changes in missing rates. The five shifted medians were sensor_116, sensor_129, sensor_109, sensor_034 and sensor_036. Start by checking sensor_109 because it appeared in both checks. A change in sensor coverage can change which readings contribute to a median. Review data collection and process records with the team before drawing a causal conclusion.

### API handoff

| Route | Result |
|---|---|
| `GET /api/v1/monitoring/validation` | Historical drift, validation score distributions and labeled validation counts |
| `POST /api/v1/monitoring/batch` | Sensor changes versus training and score changes versus validation for 10–500 supplied records |
| `GET /monitor` | Historical dashboard. The POST route never replaces this view. |

Use the same request schema as Phase 9. Paste `machine_learning/secom_api/local/batch_example.json` into the POST endpoint for a small demo. Ten rows can yield large apparent shifts through sampling alone. Use comparable batches and check trends before acting. A batch requires unique SECOM IDs and 590 ordered measurements per record. Keep labels out. The server returns aggregate results and does not store submitted records. There is no scheduled background collection.

The two checks flag changes for review. They do not demonstrate model deterioration, sensor malfunction or the cause of a failure. To monitor predictive performance prospectively, collect later confirmed outcomes for reviewed and unreviewed rows. Keep the original held-out period out of further model selection.

### Troubleshooting and Git

- If the dashboard returns 404, confirm the running module is `monitoring:app`. If it returns 503, confirm the Phase 8 bundle and matching Python environment are available. Rebuild the monitoring reference after changing the model, then restart the server.
- The generated `local/monitoring_v1.json` contains aggregate statistics and a model digest. It is already covered by the Phase 8 ignore rules. Do not commit it.
- Once the checks pass, inspect the staged paths and create a pull request.

```bash
git add machine_learning/secom_api/{drift.py,monitoring.py,monitor_view.py,check_monitoring.py,test_monitoring.py,MONITORING.md}
git diff --cached --name-only
git commit -m "feat(ml): monitor SECOM sensor drift and score distributions"
git push -u origin HEAD
```
