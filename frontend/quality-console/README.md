# SemiconductorIQ · Quality console

A local workspace for investigating semiconductor manufacturing data. Compare two review queues, inspect sensor drift, document decisions and score a new SECOM-format batch.

**[Release guide](../../docs/phase25-release.md)** · **[API checks](../../machine_learning/secom_api/CI.md)** · **[Historical cases](../../machine_learning/secom_api/EXPLANATIONS.md)**

## What the models found

On 235 historical validation records, 17 failures were known. Each model selected 23 records. Six selections overlapped, including one failure.

| Queue | Reviews | Failures found | Missed | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Histogram gradient boosting | 23 | 2 | 15 | 8.7% | 11.8% |
| Isolation Forest | 23 | 3 | 14 | 13.0% | 17.6% |
| Combined | 40 | 4 | 13 | 10.0% | 23.5% |

The combined list cost 17 extra reviews. The classifier found 1 of 9 failures on the separate 236-record chronological test. The combined result applies only to validation. Use these scores to explore human review workflows. Automated pass/fail decisions would miss too many failures.

## Run locally

Start from the assembled Phase 24 repository with trusted local model artifacts and the existing Python environment used to export them. Run from the repository root in Git Bash.

```bash
source .venv/Scripts/activate
python infrastructure/phase16/run.py check
python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018
```

Open [the console](http://127.0.0.1:8018/console/). For first-time account setup see [Team access](../../docs/phase18-access.md). The server serves the JavaScript modules directly.

## Demo tour

1. Open Analytics. Compare recall, precision and the number of records selected.
2. Open Investigations and choose secom-001304. Inspect both ranks and the estimated contributions. They explain model scores only.
3. Open Sensor drift → Alert center. Replay moves through 44 flagged summaries in sensor order. It does not stream factory readings.
4. Ask IQ about sensor_109. The assistant uses saved evidence. Optional Ollama ranks the case checklist.
5. With a scoring account, upload [the synthetic CSV](../../docs/synthetic-20.csv). Open Batch history to export a shortlist. The synthetic batch exercises the interface and cannot measure model accuracy.

## Project layout

| Directory | Responsibility |
|---|---|
| frontend/quality-console/src | Responsive interface, charts, upload validation and exports |
| backend | Authenticated FastAPI application, history and administration |
| machine_learning/secom_api | Inference, drift checks and saved explanations |
| agents | Evidence-based checks and optional local prioritization |
| tools/phase25 | Local tests, backup and recovery |

The original 590 measurements must retain their names and units. Missing readings are handled by the exported processing pipeline. Accounts, shared reviews and archived shortlists use separate SQLite files. Historical simulation acknowledgements stay in each browser.
