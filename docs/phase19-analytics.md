# Phase 19 · Analytics

Apply over Phase 18 with local edits committed or backed up first. Start the same backend. No new libraries, account creation or database migrations are needed.

    python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018

Open http://127.0.0.1:8018/console/ and select Analytics. Refresh to retrieve newer decisions. Model details remain available in the footer. The heatmap shows flagged sensor IDs only, sorted numerically. Color intensity scales separately for each measure. It does not represent physical wafer coordinates.

Check the historical batch of 235 records. The classifier found 2 failures and Isolation Forest found 3, each selecting 23 records. One failure overlaps. The union found 4 of 17 in 40 records, giving 23.53% recall and 10% precision. Results are for human review.

Reviewer activity counts the most recent decision per record in this batch. A pending decision is different from an untouched record. Legacy names can be self-entered. Browser-only markers are excluded.

Export CSV includes both sensor measures, all model metrics and latest reviewer counts. Print / PDF uses your browser's Save as PDF option and the active metric and heatmap. Exports contain reviewer names. Keep them within your team. Notes are excluded.

Run from the repository root with Node and Python installed.

    node --test frontend/quality-console/tests/analytics.test.mjs frontend/quality-console/tests/console.test.mjs
    python infrastructure/phase16/test_packaging.py
