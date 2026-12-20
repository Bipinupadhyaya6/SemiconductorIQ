# Phase 24 · Admin control center

Save your Phase 23 changes, stop the server and back up your SQLite files before extracting this overlay into the repository root. The default folder is ~/.semiconductoriq unless you set SECOM_REVIEW_DIR. Keep the same OS account and database folder. Startup adds the audit table to accounts.sqlite3. Existing accounts and saved batches are reused.

    source .venv/Scripts/activate
    python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018

Open http://127.0.0.1:8018/console/ and sign in with your administrator account. Click your initials → Admin control center. If validation loading fails after sign-in, use the Admin control center button on the error screen. The page is a snapshot. Refresh updates service checks and statistics. No extra packages are required for the running app.

## Read the dashboard

- Successful archived runs since Phase 23 count toward totals. Repeated uploads count separately. Each run counts each shortlisted record once. Stateless API calls and historical validation are excluded.
- The seven-day chart uses UTC and includes today. Switch between Records and Batches. The session count includes unexpired sessions, even for closed tabs.
- Service health checks /health and /api/v1/model/status. They do not score data or measure model accuracy. Database sizes include SQLite WAL and shared memory files where present. Reports-only mode may have no prediction archive.
- Successful sign-ins, explicit sign-outs, account creation, role changes, account enable/disable and CLI password resets appear from installation onward. Failed attempts, expiry, page visits, individual predictions and review edits are outside this log. No historical events are reconstructed. Local administrators with database access can modify SQLite. Keep the files private. There is no automatic audit expiry.

## Verify with a disposable account

1. Open Team accounts and add a temporary frontend account. Sign in in a separate private browser window. Its profile should have no admin option.
2. As administrator change this account to data and confirm Save role. Refresh the private window. It should require a new sign-in. After signing back in the data role can run predictions and read its own batches.
3. Check Account activity for the role change. Disable the temporary account in Team accounts. Your own role and active status cannot be changed through your own session.
4. Run the Phase 22 synthetic CSV once from an authorized account and refresh the dashboard. Expect one more batch and 20 more records. This adds a real archive entry, so use a test workspace if you want to keep demo data separate.

The admin summary and role update endpoints are /api/v1/admin/summary and /api/v1/admin/role/{username}. Role changes invalidate all sessions for the target user. Grant admin only to trusted operators since they can view every batch and manage accounts.

    python -m unittest backend.test_admin backend.test_prediction_history backend.test_review_history backend.test_access -v
    node --test frontend/quality-console/tests/*.mjs
    python infrastructure/phase16/test_packaging.py
