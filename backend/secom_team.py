"""Compose the shared FastAPI app with the ML routers without editing backend/main.py."""
import json
from importlib import import_module
import os
from fastapi import FastAPI, HTTPException
from machine_learning.secom_api import api, batch, explanations, monitoring
from machine_learning.secom_api.model import LOCAL, ORDER, VERSION

RESULT = LOCAL / "team_review.json"


def attach(app, source):
    if not isinstance(app, FastAPI):
        raise TypeError("Expected a FastAPI app. Set SECOM_BACKEND to module:attribute.")
    current = set(app.openapi().get("paths", {}))
    current.update(getattr(route, "path", "") for route in app.routes)
    new = set(monitoring.app.openapi()["paths"]) - {"/health"}
    conflicts = (new | {"/monitor", "/review", "/api/v1/team/status", "/api/v1/team/validation"}) & current
    if conflicts:
        raise RuntimeError("Already registered paths: " + ", ".join(sorted(conflicts)) +
                           ". Resolve duplicate registrations with the backend owner.")
    if "/health" not in current:
        app.add_api_route("/health", api.health, methods=["GET"])
    for router in (api.router, batch.router, explanations.router, monitoring.router):
        app.include_router(router)
    app.add_api_route("/review", explanations.viewer, methods=["GET"], include_in_schema=False)
    app.add_api_route("/monitor", monitoring.dashboard, methods=["GET"], include_in_schema=False,
                      response_class=monitoring.HTMLResponse)

    @app.get("/api/v1/team/status", tags=["Team integration"])
    def status():
        return {"backend": source, "shared": source != "demo", "model_version": VERSION,
                "sensor_order_sha256": ORDER, "review_only": True}

    @app.get("/api/v1/team/validation", tags=["Team integration"])
    def validation():
        """Latest locally verified validation run. Never returns raw sensors or row labels."""
        _, meta = api.models()
        try:
            saved = json.loads(RESULT.read_text(encoding="utf-8"))
            queues = batch.BatchResult.model_validate(saved["queues"])
            if (saved["bundle_sha256"] != meta["bundle_sha256"] or queues.model_version != VERSION
                    or saved["sensor_order_sha256"] != ORDER or queues.records != 235
                    or saved["source"] not in ("validation CSV", "Phase 8 validation split")
                    or queues.unique_reviews != meta["validation"]["unique_reviews"]):
                raise ValueError("Stale verification")
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise HTTPException(503, "Run python -m data_engineering.secom_handoff against this server.") from exc
        return {"scope": "historical_validation", "source": saved["source"],
                "queues": queues, "metrics": meta["validation"]}

    app.openapi_schema = None
    return app


def create_app():
    target = os.getenv("SECOM_BACKEND", "backend.main:app")
    if target == "demo":
        return attach(FastAPI(title="SECOM integration demo"), "demo")
    module, sep, name = target.partition(":")
    if not sep or not module or not name:
        raise ValueError("SECOM_BACKEND should be module:attribute")
    return attach(getattr(import_module(module), name), target)
