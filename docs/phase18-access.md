# Phase 18 · Local team access

Apply this overlay to the functioning Phase 17 project. Save or commit your changes before extracting. It replaces the supplied console, review and packaging files. Keep the same OS user and SECOM_REVIEW_DIR as before. Stop earlier API processes first. Only the consolidated quality console and updated Docker entry points apply this authentication. Older standalone servers can expose data independently.

## Git Bash

From the project root after extracting, run

```bash
source .venv/Scripts/activate
python -m backend.access create bipin --display "Bipin Upadhyaya" --role admin
python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018
```

Enter a unique password of 15 to 256 characters twice. No default password is provided. If Git Bash cannot hide typing, use the VS Code PowerShell terminal with .venv/Scripts/python.exe instead of python.

Open http://127.0.0.1:8018/console/ and sign in. Click the initials in the header, then Team accounts. Create separate usernames. These assignments are suggestions.

| Account | Role | Access |
|---|---|---|
| Bipin | admin | All console functions and team management |
| Dinesh | backend | Dashboard, investigations, history, scoring, review writes and API docs |
| Amit | data | Dashboard, investigations, history, scoring and review writes |
| Gourav | frontend | Dashboard, investigations and shared history |

All users can see saved notes. Keep personal or sensitive information out of notes. Reviews record the signed-in display name and username. Previous names remain as recorded and cannot be independently verified. Scores support human review only.

## Verify

1. In a private browser window, open /api/v1/team/status before login. Expect 401.
2. Sign in as Bipin. Open secom-001304 and confirm the previous revision is visible. Verify the reviewer name is fixed. Saving a note adds a revision.
3. Create a frontend account. Use a separate private session to sign in and open View history. No save form should appear.
4. Disable this account from the administrator session. Refresh the private session and confirm login is required. Sign out via the initials menu.
5. If needed, install the test dependency with python -m pip install "httpx>=0.27,<1". Run the following from the root.

```bash
python -m unittest backend.test_access backend.test_review_history -v
node --test frontend/quality-console/tests/console.test.mjs
python infrastructure/phase16/test_packaging.py
```

## Local operation

Accounts and sessions live in accounts.sqlite3 next to reviews.sqlite3 under ~/.semiconductoriq or SECOM_REVIEW_DIR. Keep both databases private, outside Git. Back them up with the server stopped. The local OS account controlling these files can reset passwords. Run python -m backend.access reset bipin to change a password and invalidate that user's sessions. Disabling a user also invalidates sessions. Sessions expire after eight hours. Ten failed attempts per IP within five minutes temporarily block login, including other local users on the same IP.

Use only on a trusted local machine. Keep the loopback binding. Cookies are shared across ports on the same hostname. Close untrusted local services. Use separate browser profiles for different accounts. There is no public deployment configuration. Older clients must sign in, retain cookies, send X-SIQ-Request with value 1 on writes, and omit the reviewer field. Swagger's default write requests lack this header. Use the console for changes.

## Optional Docker path

Rebuild using your existing Phase 16 full or reports workflow. The container uses its own review-data volume. Create its first administrator once after startup from the repository root.

```bash
docker compose -p semiconductoriq-phase16 -f infrastructure/phase16/compose.yaml exec console python -m backend.access create bipin --role admin --display "Bipin Upadhyaya"
python infrastructure/phase16/run.py verify
```

Use port 8016 for this workflow. The readiness probe checks the public shell, health and anonymous rejection. Run verify separately with the administrator credentials. Reports mode retains browser-local review markers only. Docker execution and Windows browser rendering require verification locally.
