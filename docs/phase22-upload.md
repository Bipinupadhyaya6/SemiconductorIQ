# Phase 22 · Batch prediction

Apply over a saved copy of Phase 21. Stop the existing server, extract at the project root and restart from Git Bash.

    source .venv/Scripts/activate
    python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018

Sign in at http://127.0.0.1:8018/console/ with admin, backend or data access. The full server needs the existing model bundle. Read-only accounts and reports-only mode do not offer uploads. On Overview the second button now opens Upload CSV. Historical CSV export remains on Review queue.

## Check the workflow

1. Choose docs/synthetic-20.csv. This artificial file tests the interface only. Expect 20 rows, 590 sensors and 20 missing cells.
2. Run prediction. Expect two selections per model. Shared ranks can vary. Open Combined and export the shortlist. A blank rank means outside that queue.
3. Clear the file. A file with an extra label column should be rejected before scoring.

## Format and scope

Use UTF-8 comma-delimited numeric data, one row per line with a header and 10–500 rows up to 12 MiB. The template contains the header only. Every sensor_000 through sensor_589 must appear once. Column order is flexible. Exclude labels and times. Values must match the original SECOM sensor definitions and units. Schema checks cannot verify physical meaning. Blank, null, NA and NaN mean missing. Each row requires at least one observed eligible measurement. The server checks eligibility. Optional record_id must be unique from secom-000001 through secom-999999. Without it, row numbers are generated from one in file order. Ties use ascending ID.

Parsing occurs in the browser. Run prediction sends the ordered readings and IDs to the authenticated batch API. The file and scores are not added to historical review history or training. Each model selects floor(rows/10). Export includes the union only. Scores use different scales. No automatic pass or fail decisions. Changing pages, theme or refreshing can clear results. Export first. Do not use a reserved evaluation set for demonstrations.

    node --test frontend/quality-console/tests/upload.test.mjs
