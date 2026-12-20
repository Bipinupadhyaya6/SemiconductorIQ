# Phase 23 · Prediction history

Save your Phase 22 changes and apply this overlay from the project root. Keep your original SECOM_REVIEW_DIR and Windows account. Stop the old process first.

    python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018

Sign in at http://127.0.0.1:8018/console/ and open Overview → Upload CSV. Run docs/synthetic-20.csv from Phase 22 twice. Every successful run gets a new ID even for identical input. Open Batch history, search for your username or a batch ID, and filter by UTC date. Select two runs and compare. Identical inputs with the same models should have matching summary metrics. Open a single run and export CSV. Restart the server to check persistence.

Administrators can access all runs. Data and backend roles see only their own. Frontend users and reports-only deployments have no archive access. Comparison covers missing measurements, selected records and overlap between the models within each batch. Labels are unavailable, so accuracy is unknown. Matching record IDs across batches need not identify the same item.

POST /api/v1/batches scores and stores a new run. GET /api/v1/batches accepts q, day (YYYY-MM-DD UTC) and offset with 20 items per page. GET /api/v1/batches/{id} returns the stored result. These routes require the signed-in session and writes require the Phase 18 request header. The original /api/v1/review/batch remains stateless. Previous runs cannot be recovered from it.

The full server creates predictions.sqlite3 next to accounts.sqlite3 in SECOM_REVIEW_DIR or ~/.semiconductoriq. It retains IDs, UTC timestamps, uploader name and username, aggregate counts, model version and both ranked shortlists. No original filenames, raw readings or labels are archived. Keep database files and exports private and outside Git. There is no automatic expiry. Back up the folder when the server is stopped. Use the same accounts database with the archive because ownership uses usernames.

    python -m unittest backend.test_prediction_history backend.test_review_history backend.test_access -v
    node --test frontend/quality-console/tests/*.mjs
    python infrastructure/phase16/test_packaging.py
