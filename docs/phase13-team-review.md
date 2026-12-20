# SemiconductorIQ · Phase 13
## Local integration check for the four modules

This package adds a FastAPI entry point, a CSV validation tool and a standalone React preview. It does not replace the main backend, frontend, pipeline or trained models. Use a feature branch. Keep the three module owners involved in reviewing the integration before merging.

### 1. Prepare the repository

Check that the Phase 12 workflow passed in GitHub Actions and that `main` includes Phases 8–12. Use Git Bash at the project root.

```bash
cd /d/SemiconductorIQ
git status --short
git switch main
git pull --ff-only origin main
git switch -c feature/team-integration
```

Extract the ZIP into the repository root with its folder paths intact. If an existing file would be replaced, compare the files first. Keep the original Phase 8 Python environment, raw SECOM files, saved Phase 6 explanations, Phase 9 queues, and Phase 11 monitoring reference on this machine. Use a local development configuration for the backend. Importing it also runs its usual startup hooks.

### 2. Dinesh and Bipin · Connect FastAPI

In terminal 1 run the following commands from the repository root.

```bash
source .venv/Scripts/activate
python -m unittest discover -s machine_learning/secom_api -t . -p 'test_*.py' -v
python -m uvicorn backend.secom_team:create_app --factory --host 127.0.0.1 --port 8013
```

Expect 17 Python tests with the original files. The integration entry point assumes `backend.main:app`. It keeps an existing health route and attaches the ML routers in memory. It checks for exact path conflicts. It leaves `backend/main.py` alone. Confirm any application-specific middleware, authentication and catch-all routes with Dinesh. Visit [team status](http://127.0.0.1:8013/api/v1/team/status) and [Swagger](http://127.0.0.1:8013/docs). Confirm that the existing backend endpoints are still present.

For a different backend entry point, replace `backend.main:app` in this example.

```bash
SECOM_BACKEND=backend.main:app python -m uvicorn backend.secom_team:create_app --factory --host 127.0.0.1 --port 8013
```

If the backend is still being developed, use this explicit temporary demo command instead. Stop the previous server before reusing the port.

```bash
SECOM_BACKEND=demo python -m uvicorn backend.secom_team:create_app --factory --host 127.0.0.1 --port 8013
```

The demo app labels itself as such. A demo pass cannot establish shared-backend compatibility. If a backend dependency is missing, compare its requirements with the ML environment before changing packages. The local model bundle expects the original library versions.

### 3. Amit and Bipin · Verify the data handoff

In terminal 2 use the repository root.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m data_engineering.secom_handoff
```

This first run uses the already verified Phase 8 validation split. It sends measurements and IDs to the local batch API, then compares ranks, scores, missing counts, overlap and catches with the local models and validation manifest. Labels remain in the evaluator. The command also checks the monitoring and explanations endpoints. It stores the verified queue results in `machine_learning/secom_api/local/team_review.json` under existing Git ignore rules. No reserved rows are scored.

When Amit supplies the validation-only CSV, repeat the check with its actual path, as shown below.

```bash
python -m data_engineering.secom_handoff --csv data/processed/secom_validation.csv
```

The CSV must contain exactly the 235 original validation IDs, once each, plus the 590 named columns `sensor_000` through `sensor_589`. Use one-based IDs such as `secom-001097` based on original source position. Keep missing readings blank. Preserve the original unscaled values and precision. Optional `timestamp` and `quality_label` columns are ignored. Neither field enters the request. The command orders rows by ID against the original validation window and puts the columns in numeric order. Unknown IDs, duplicates, extra columns and changed readings fail the check. A full, imputed or test-inclusive CSV is unsuitable for this comparison.

### 4. Gourav · Run the React preview

Use the same second terminal after the data check. The independent Vite preview uses Node 20.19+ or 22.12+ and its own dependencies. Use `npm ci` instead of `npm install` on later runs once the lockfile is committed.

```bash
cd /d/SemiconductorIQ/frontend/secom-team
node --version
npm install
npm test
npm run build
npm run dev
```

Open [Team review](http://127.0.0.1:5174). The development server forwards the API and dashboard paths to localhost port 8013. The build alone does not configure a production proxy. The page fetches the latest checked result. Use Refresh results after rerunning the handoff. Switch tabs to compare classifier and Isolation Forest rankings. The case review and monitoring links use the earlier local dashboards.

The reusable component is `frontend/secom-team/src/secom/TeamReview.js`. To move the panel into the team's existing React app later, import it with the client and stylesheet and configure the same API proxy paths from `vite.config.mjs`. This preview leaves the existing React app untouched.

### 5. Acceptance checks and pull request

| Check | Expected |
|---|---|
| Backend | Shared backend with the correct app name and the original backend routes still working |
| Data | Validation CSV for the full pipeline check, or Phase 8 validation split for an initial demo |
| Review workload | 235 records, 23 per model, 6 shared reviews and 40 distinct reviews |
| Known failures | 2 selected by the classifier, 3 by Isolation Forest, 4 unique and 13 missed |
| Browser | Both tabs have 23 rows, links work, and the panel survives a refresh |
| Tests | 17 Python tests and 3 client tests with these files, plus a successful React build |

The four catches required 40 reviews. Keep scores for human review. These historical results do not justify automatic pass/fail actions. A successful local preview does not validate the production system.

After testing, open a new terminal from the repository root. Inspect the staged list for generated or local files before committing.

```bash
git add backend/secom_team.py data_engineering/secom_handoff.py
git add machine_learning/secom_api/test_team.py docs/phase13-team-review.md frontend/secom-team/
git diff --cached --name-only
git commit -m "feat: connect shared backend, SECOM validation and React review"
git push -u origin feature/team-integration
```

Include the successful backend and data-source modes in the pull request. The existing Phase 12 Python workflow discovers the new backend tests automatically. The React tests and build are local checks in this phase.
