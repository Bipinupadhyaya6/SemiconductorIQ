# SemiconductorIQ · Phase 10
## Saved validation explanations

This optional local viewer connects four saved Phase 6 cases with the Phase 9 review lists. Use it to examine classifier and Isolation Forest decisions side by side. The explanations describe how each model behaved. They cannot establish physical causes or justify corrective actions.

### Start in Git Bash

Extract the entire ZIP at `D:/SemiconductorIQ/` on a branch that already includes Phase 9. Stop the earlier API using Ctrl+C. Use the same Python environment and local files. No installation, training or new test evaluation is required.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m uvicorn machine_learning.secom_api.explanations:app --host 127.0.0.1 --port 8001
```

Run in a second terminal.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m machine_learning.secom_api.check_explanations
```

Open the [review page](http://127.0.0.1:8001/review) and [Swagger docs](http://127.0.0.1:8001/docs). The original scoring and batch endpoints remain available. The demo app is local and leaves the shared backend unchanged.

### A three-minute demo

1. Start with `secom-001304`. Both lists selected it. Compare its ranks of 8 and 12 against the cutoff of 23 in each list.
2. Choose `secom-001145` and `secom-001152`. These records were selected only by Isolation Forest. Observe how `sensor_059` lowered the classifier score on each, despite raising the score for the shared case.
3. Choose `secom-001242`. The classifier ranked it 15th and Isolation Forest ranked it 214th. Compare the top contributing inputs.
4. Open **Estimation uncertainty**. The reported standard errors describe Monte Carlo estimation variability. They do not measure a probability of physical failure.

Each model has a separate score scale. For each model, the training background mean plus the six visible signed contributions and the remaining contribution should recover the saved score within 0.0000001 using full precision. The display rounds values. Standardized and imputed features can have different meanings from physical sensor readings.

### Scope of the results

The 235 validation records contained 17 failures. Each model received 23 reviews. Their queues overlapped on 6 records, so combining them required 40 reviews. The combined lists contained 4 failures and 36 passes. Both missed 13 failures. The four cases were chosen retrospectively using known outcomes. The viewer has no explanations for the 36 passes or 13 misses. Do not use these case examples as a measure of production performance.

### API handoff

| URL | Purpose |
|---|---|
| `GET /api/v1/explanations` | Summary, counts and four case identifiers |
| `GET /api/v1/explanations/secom-001304` | Two saved explanations with ranks, top six signed effects, imputation flags and estimated standard errors |
| `GET /review` | Browser demo served by the standalone app |

**Bipin** can run the check and share its results. **Dinesh** can add the new router to an existing FastAPI app once, without duplicating the earlier scoring routes. Import `router` from `machine_learning.secom_api.explanations` and call `app.include_router(router)`. The router already includes the path prefix. The HTML demo stays in the standalone app.

**Gourav** can use the list endpoint to enable “View explanation” only for available saved cases in the matching validation batch. Never associate a new prediction with an archived explanation simply because its ID happens to match. **Amit** should keep the same one-based source IDs and 590-sensor layout.

### Troubleshooting

- **404** on the viewer usually means the Phase 9 app is still on port 8001. A 404 for a well-formed case ID means no explanation was saved for it.
- **422** means an invalid ID format. The checker intentionally sends one unknown ID and one invalid ID.
- **503** means a report is missing or inconsistent. Check `machine_learning/evaluation/secom_phase6_explanations.json` and `machine_learning/secom_api/local/batch_queues.json`. If the second file is missing, rerun `python -m machine_learning.secom_api.check_batch` against the running server. The export must already be available. Keep local generated files out of Git.

### Commit after verification

```bash
git add machine_learning/secom_api/{explanations.py,check_explanations.py,review.html,EXPLANATIONS.md}
git diff --cached --name-only
git commit -m "feat(ml): expose saved validation explanations and case viewer"
git push -u origin HEAD
```
