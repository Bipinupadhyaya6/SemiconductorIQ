# Phase 20 · Sensor replay and alert center

Apply the overlay to Phase 19 after saving your changes. No new services or dependencies. Use the same Phase 18 accounts and server.

    python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018

Go to http://127.0.0.1:8018/console/ and open Sensor drift → Alert center or use the notification bell. Start scans one flagged sensor every 1.5 seconds in ID order. Pause, step or restart. Navigation and refresh stop playback. Restart keeps acknowledgements.

This is a historical simulation using the flagged subset of the validation report. Each column is a different sensor. No factory connection, streaming measurements, automatic quality decisions or retraining. Lower thresholds cannot discover additional sensors outside that subset. Normal applies only to the simulation. Missing readings use percentage points and median changes use training IQRs. Default limits are 10 pp and 1 IQR. Absolute values above a limit trigger Warning and at least twice a limit triggers Critical. These are illustrative priorities. Unavailable median shifts yield Partial unless missing readings already trigger an alert.

Open alerts and acknowledgement times appear in Scan history. Acknowledging pauses replay. Storage is browser-local, separated by username, report data, model version and thresholds. This is not a shared audit log. Clearing site data removes saved progress. Use the original review queue for team decisions.

Smoke check with the historical report: step to sensor_109. Its roughly -54.25 pp change should be Critical. Acknowledge it, select Acknowledged and refresh. Reopen Alert center, select Acknowledged and check the timestamp. Apply limits of 60 pp and 2 IQR and select All. Sensor 109 should now be Normal. Restore defaults to see its acknowledgement again.

    node --test frontend/quality-console/tests/replay.test.mjs
    python infrastructure/phase16/test_packaging.py
