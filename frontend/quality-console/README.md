# SemiconductorIQ · Quality console

This edition opens in a graphite theme with lime accents. The header contains workspace navigation, search, notifications and a theme switch. On small screens use the BP menu for theme and dataset settings. The new mobile list displays record ranks and status together. All visual assets are bundled locally.

The console reads the Phase 14 historical validation API. It adds a new frontend and a small optional FastAPI entry point. Existing dashboards remain in place.

## Run on Windows with Git Bash

Extract the ZIP into the repository root. Confirm that `backend/quality_console.py` sits next to `backend/investigate.py` and that `frontend/quality-console/src/index.html` exists. Use the Python environment in which Phase 14 already runs.

```bash
cd /d/SemiconductorIQ
source .venv/Scripts/activate
python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8015
```

Open [Quality console](http://127.0.0.1:8015/console/). Keep the terminal open. This process includes the API. No other server or npm installation is required for this launch mode. The existing server on 8013 can stay open.

## Quick demo

1. Check the 235 validation records, 40 distinct reviews and 44 flagged sensors.
2. Select **Both models** on the review map to open six records. Search for `1304`.
3. Open `secom-001304` and choose **Investigate**. Check ranks 8 and 12 and compare estimated effects. The optional AI ordering control appears only when the backend reports a configured local model.
4. Open **Sensor drift** and filter by **Median shift**. Export the current list as CSV.
5. Use **Ctrl K** to search for a record, flagged sensor or page. Mark a review complete and refresh to check browser storage.

## React development option

Use Node 22.12+ and the existing API on 8013. In the Python terminal start `python -m uvicorn backend.investigate:create_app --factory --host 127.0.0.1 --port 8013` if needed. In a second terminal run

```bash
cd /d/SemiconductorIQ/frontend/quality-console
npm install
npm test
npm run dev
```

Open [Vite](http://127.0.0.1:5175/). Run `npm run build` for a standalone frontend build. A built site needs the same-origin API routes and docs proxy. The React entry mounts the same dependency-free JS console as the Python launch. It disposes listeners and requests on unmount. The CSS targets the entire page. Use a dedicated route when integrating with another UI.

## API and troubleshooting

The client reads `team/status`, `model/status`, `team/validation`, `monitoring/validation` and `investigations` under `/api/v1/`. It posts a saved case ID and an opt-in flag to `investigations`. It checks versions, sensor order, queue membership and saved ranks. There is no preview fallback in this package.

- Missing module errors usually mean the Phase 14 branch or the correct virtual environment is unavailable.
- If reports are missing, use the existing Phase 13 handoff and Phase 14 setup. Follow the API error message. Keep the model bundle, queues, monitoring reference and explanations from the same run.
- The service only mounts the console's static source directory. Keep secrets, raw records and model artifacts outside it.
- `node --test tests/console.test.mjs` runs the client tests without installing React or starting the API.

## Interpretation

The wafer is a schematic. Its layout has no physical coordinates. Scores are plotted in source ID order, unrelated to elapsed time. Each model selects 23 records. Reviewing the union costs 40 reviews. Four of 17 known failures appear in that union. The 236-record test result on the performance page is a fixed historical Phase 4C summary, separate from validation. No new test records are scored here.

These results support human investigation only. Model effects cannot establish manufacturing causes. The Bipin profile is a display label. Review marks and theme are stored per browser origin, with marks keyed by model version. They do not synchronize with the team, change labels or provide an audit log.

Inter and Space Grotesk are distributed under the SIL Open Font License. See `src/OFL.txt` and `src/SpaceGrotesk-OFL.txt`. The processor artwork is an AI-generated illustration.
