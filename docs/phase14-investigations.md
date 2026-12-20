# SemiconductorIQ · Phase 14
## Investigate four historical validation failures

This package adds a page and API to the Phase 13 shared backend. It uses the saved Phase 6 model effects, Phase 9 review queues and Phase 11 drift report. No new fitting or scoring is needed. The latest handoff used the original Phase 8 validation split. Amit's CSV can be verified separately with the Phase 13 handoff command.

### 1. Keep Phase 13 in the branch history

Check the Phase 13 branch and staged files. Do not commit local datasets, models, virtual environments or node_modules. After the Phase 13 PR is merged, run the following commands in Git Bash.

```bash
cd /d/SemiconductorIQ
git switch main
git pull --ff-only origin main
git switch -c feature/case-investigations
```

Extract the full Phase 14 ZIP at `D:/SemiconductorIQ/`. The six files add a backend entry point, browser page, evidence logic, checker, tests and this guide. The package leaves the existing files untouched.

### 2. Run without a language model

Stop the old API with Ctrl+C. Use the existing Python environment in terminal 1.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m unittest discover -s machine_learning/secom_api -t . -p 'test_*.py' -v
python -m uvicorn backend.investigate:create_app --factory --host 127.0.0.1 --port 8013
```

Run the checker in terminal 2.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m machine_learning.secom_api.check_investigations
```

The checker expects four cases, eight scores and 48 displayed effects. Its deliberate 404 and 422 responses exercise unknown or malformed IDs and requests containing labels. No external service is needed. A 503 usually indicates missing or inconsistent saved reports. Keep the existing Phase 8 export and Phase 11 reference available to the monitoring route.

Visit [Case investigation](http://127.0.0.1:8013/investigate) directly on port 8013. The separate Phase 13 React page remains available on its existing port when its Vite server runs. Use the case selector and click **Review evidence**. Download JSON or print to PDF. The same API process retains [case review](http://127.0.0.1:8013/review), [monitoring](http://127.0.0.1:8013/monitor) and [Swagger](http://127.0.0.1:8013/docs).

### 3. Optional local AI ranking

The default report uses deterministic rules to interpret existing machine learning outputs. It works on its own. To enable a language model, use an existing local Ollama installation with a locally stored, structured-output capable model. See the [Ollama structured output guide](https://docs.ollama.com/capabilities/structured-outputs). Do not configure an external provider or cloud-backed model.

Use `ollama list` to see your local model names. Stop the API, replace `YOUR_LOCAL_MODEL` below with a listed name and restart it in the activated terminal.

```bash
export SECOM_OLLAMA_MODEL="YOUR_LOCAL_MODEL"
python -m uvicorn backend.investigate:create_app --factory --host 127.0.0.1 --port 8013
```

Reload the case page and select **Use local AI to prioritize checks**. To test one real ranking request, run this command in terminal 2.

```bash
python -m machine_learning.secom_api.check_investigations --ai
```

The request to `127.0.0.1:11434/api/chat` contains derived scores, ranks, feature contributions, relevant drift statistics and allowed checks. It excludes raw sensor vectors and the record ID. The model can only reorder the existing check IDs. Unknown IDs, omissions, duplicates, invalid JSON and timeouts fall back to the rule order. The page distinguishes the three modes. The optional checker requires a real model response and will flag a fallback. To disable the option, unset `SECOM_OLLAMA_MODEL` and restart the API.

### How to read the evidence

- Compare `secom-001304` with `secom-001145`. The classifier effect of `sensor_059` changes direction across the two cases. This is a useful lead for reviewing measurement context.
- Each chart's six visible effects are estimates in that model's score units. The standard error reflects variability across sampled paths. An imputed input needs a check of data availability before interpreting the effect.
- The dashboard flags drift only when a displayed sensor also appears in the period-level drift report. A missing overlap does not rule out other changes.
- These four cases are known failures selected after validation outcomes became available. The two queues required 40 unique reviews and missed 13 of 17 failures. The 36 passes in those queues have no saved case investigation. Do not infer new failure rates or physical root causes from this selected sample.
- An engineer must compare the record with actual equipment, measurement, process and lot information before acting. No endpoint changes equipment settings or assigns responsibility.

### Handoff and Git

Gourav can add a link to the local investigation page. Dinesh can inspect `GET /api/v1/investigations` and `POST /api/v1/investigations`. A request body is `{"record_id":"secom-001304","use_ai":false}`. If a route already exists, the startup check stops before registering it twice. Coordinate with the backend owner before changing paths.

After verification, stage the new files only.

```bash
git add agents/secom_investigation.py backend/investigate.py backend/investigate.html
git add machine_learning/secom_api/{check_investigations.py,test_investigation.py} docs/phase14-investigations.md
git diff --cached --name-only
git commit -m "feat: add evidence-based validation case investigations"
git push -u origin feature/case-investigations
```

Open a PR into main. State whether you tested rules only or also verified a real local model. The Phase 12 workflow discovers the new tests, but it does not install a local language model.
