# Phase 17 · Persistent review history

This update is for the existing SemiconductorIQ Phase 15 or 16 checkout. It includes the animated console, shared review endpoints and Docker packaging changes. Apply on a clean branch so you can compare any team changes. No model training or new test-period scoring is required.

## Run locally

Start in the project root with the working model export, queue, monitoring report and Phase 6 cases in place. The Python standard library supplies SQLite.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m unittest backend.test_review_history -v
python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8017
```

Open [the console](http://127.0.0.1:8017/console/). The optional Vite proxy also targets port 8017. Run the quality_console entry point, which includes the investigation API and the new history routes.

## Try one review

1. Open Review queue and select secom-001304. Choose Review & history.
2. Enter your name and a note, check Mark reviewed and choose Save review.
3. Reload in another browser pointed at the same server. Filter by Reviewed. Open the same record to see the name, timestamp and note.
4. Restart the server and reopen the record. Save a second note with Mark reviewed cleared to return it to Pending. Both revisions remain.
5. To test conflict handling, open the same editor in two tabs. Save in one, then try saving in the other. Copy any unsaved text before refreshing. The second tab must load the newer revision first.

## Data and limits

- The full API stores records in ~/.semiconductoriq/reviews.sqlite3. On Windows this is under the current user's profile. Set SECOM_REVIEW_DIR to choose a different writable folder outside the repo. Stop the server before copying a local database for backup.
- All clients of the same server see the shared data on refresh. A teammate running another server has a separate database. Old browser marks are kept in their original browser storage and are not imported automatically.
- The reviewer types their name. There is no identity verification or authorization yet. Keep the app local and avoid sensitive notes. Revisions are append-only through this API. Access to the underlying database is not controlled by the app.
- Review status is separate from inspection outcomes. The CSV includes server_reviewed in full mode. Notes are excluded. A change in the saved ranked queues starts a new review history. Source labels and model outputs are never updated.
- GET /api/v1/reviews returns the current batch ID, allowed IDs and latest reviews. GET /api/v1/reviews/{record_id} lists revisions newest first. PUT on the same path accepts batch, revision, reviewer, reviewed and note. Use revision 0 for the first write. Unknown records return 404, invalid data returns 422 and stale writes return 409.
- Docker full mode uses a separate named volume at /review-store. Rebuild with `python infrastructure/phase16/run.py up` and open port 8016. Stopping the service retains the volume. Removing the volume erases its history. Do not use volume deletion commands to restart.
- Reports-only mode keeps the original browser-local controls without shared notes. To try Phase 17 without Docker, use port 8017 above.

## Team handoff

Review the changes with `git status --short` and `git diff --stat`. Include the files from this update only. Exclude databases, model files, raw data, secrets and local snapshots. Run `python infrastructure/phase16/test_packaging.py` and `node --test frontend/quality-console/tests/console.test.mjs` from the repository root.
