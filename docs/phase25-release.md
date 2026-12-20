# Phase 25 · Local release guide

This overlay assumes a working Phase 24 checkout. Save local edits before replacing access.css. The [console README](../frontend/quality-console/README.md) is scoped to the frontend so the team's main README stays intact.

## 1. Verify the assembled app

Use the existing export-compatible Python environment, Node.js with node:test and the trusted model and report files. The test client needs httpx. Run from the repository root.

```bash
source .venv/Scripts/activate
python tools/phase25/check.py
```

If httpx is missing, install it with python -m pip install "httpx>=0.27,<1". Do not upgrade the model environment to fix a missing test dependency. The runner stops on failure. It checks JavaScript syntax, ML, access, history, admin and frontend tests, stages both Docker modes and exercises the authenticated app. The workflow uses temporary databases and the 20-row synthetic upload. It checks stale reviews, restores into a fresh directory, reopens the service in a separate process and checks that pre-backup sessions are invalid. It does not start Docker or open a browser.

## 2. Back up before using a new build

Stop the server and other database writers. Use the same Windows account and SECOM_REVIEW_DIR that started the application. The default directory is ~/.semiconductoriq. Keep private snapshots outside Git. They contain account hashes, notes, audit records and shortlists. Use a restricted encrypted location. The backup is not itself encrypted. Only use your own trusted snapshots.

```bash
STAMP=$(date +%Y%m%d-%H%M%S)
SNAP="$HOME/SIQ-backups/$STAMP"
python tools/phase25/store.py backup "$SNAP"
python tools/phase25/store.py restore "$SNAP" --to "$HOME/SIQ-recovery/$STAMP"
```

Check the printed database names. Accounts are required. The other two databases are included when present. Sessions are excluded. Neither operation overwrites an existing folder. If interrupted use a fresh destination. The utility checks SQLite integrity and compares files with a checksum manifest. The manifest does not authenticate a backup. It excludes models, reports, environment files, browser storage and Docker volumes.

For a recovery drill, launch the recovered store on loopback with the original server stopped. The variable below applies to one command only.

```bash
SECOM_REVIEW_DIR="$(cygpath -w "$HOME/SIQ-recovery/$STAMP")" python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018
```

Sign in again, compare batch history and review revisions, then stop with Ctrl+C. A normal launch uses the original store. A real rollback may restore older roles and passwords. Review access before resuming use.

## 3. Browser gate

With Playwright installed in a compatible test environment containing the existing app dependencies, run the following. Chromium installation requires a download.

```bash
python -m pip install playwright
python -m playwright install chromium
python tools/phase25/browser.py
```

The script creates a temporary admin and ephemeral local server. It checks 360, 768 and 1440 px widths, login, analytics, CSV export, upload, history, admin and logout. Also inspect print preview, keyboard focus, text wrapping, theme switching, chat and replay manually. Verify the read-only account cannot score or save. Check the browser console for errors. Do not report a browser pass until the checks run.

## 4. Optional local Docker rehearsal

Requires Docker Desktop with Linux containers. The up command rebuilds and recreates the existing phase16 console container. Stop other instances first. Its named volume is separate from the Windows store. Back up an existing volume before changing it.

```bash
docker info
docker compose -p semiconductoriq-phase16 -f infrastructure/phase16/compose.yaml -f infrastructure/phase16/full.yaml config --quiet
python infrastructure/phase16/run.py up
```

For a new volume only, create the first administrator using the [Phase 18 instructions](phase18-access.md). Then run the verification commands.

```bash
python infrastructure/phase16/run.py verify
python infrastructure/phase16/run.py status
```

Open http://127.0.0.1:8016/console/ and check the same workflows. Stop with python infrastructure/phase16/run.py down. If export versions lack matching Linux wheels, reports mode can demonstrate saved data only. Do not count that as full inference verification.

## 5. Release decision

Keep the app on loopback. The tests cover application permissions, not a full security audit. Before a public release, separately review host and origin configuration, HTTPS, secret handling, backup access, retention and infrastructure. Do not expose older standalone services. Never commit real databases, snapshots, credentials or local model files. Inspect git status and the staged diff before opening a pull request.

The assembled test copy passed 22 ML tests, 17 backend tests, 29 JavaScript tests, two packaging tests and the isolated workflow. It used synthetic model fixtures and a minimal shared backend. Docker runtime, Windows, actual exported models, optional Ollama and browser rendering require local verification. No public deployment has been performed.
