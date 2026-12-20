# Phase 21 · Ask IQ

Apply over Phase 20 after saving local edits. Restart the authenticated backend from the repository root.

    python -m uvicorn backend.quality_console:create_app --factory --host 127.0.0.1 --port 8018

Open http://127.0.0.1:8018/console/ and sign in. Choose Ask IQ at bottom right, or open a flagged sensor or saved case and select Ask IQ.

Try these prompts in order.

- Why is sensor_109 flagged?
- What next?
- Compare model precision and recall
- Explain secom-001304

Click a reply's source to open the corresponding report. Ask IQ uses English keywords, sensor IDs and saved case IDs. It does not diagnose physical causes, access factory streams or change reviews. It uses historical thresholds regardless of replay settings. The conversation stays in page memory for up to 15 exchanges and clears on refresh or sign-out.

## Optional Ollama

The existing Phase 14 service can prioritize the saved checklist for a case. If you already run Ollama locally, check installed names with ollama list. Set the existing SECOM_OLLAMA_MODEL variable in Git Bash to an installed local model before starting the backend.

    export SECOM_OLLAMA_MODEL="your-installed-model-name"

Select the Ollama checkbox in Ask IQ and ask about a saved case. Only the case ID and opt-in flag go to the investigation API. Its local model ranks predefined checks using case observations. The service keeps the saved order on failure. Sensor and comparison replies are calculated directly. Remove the variable with unset SECOM_OLLAMA_MODEL and restart to disable. The reports-only container uses saved evidence.

## Tests

    node --test frontend/quality-console/tests/assistant.test.mjs
    python infrastructure/phase16/test_packaging.py
