"""Compose the shared FastAPI app with the ML routers without editing backend/main.py."""
from datetime import datetime, timedelta
from functools import lru_cache
import json
from importlib import import_module
import os
from fastapi import FastAPI, HTTPException
from machine_learning.secom_api import api, batch, explanations, monitoring
from machine_learning.secom_api.model import LOCAL, ORDER, VERSION

RESULT = LOCAL / "team_review.json"


def summarize_validation(frame, outcomes, dates):
    """Use observed readings only. Return no individual outcomes or sensor values."""
    import math
    sensors = [f'sensor_{n:03d}' for n in (0, 21, 59, 163, 341, 473, 523, 541)]
    if len(frame) != len(outcomes) or len(frame) != len(dates) or not frame.index.is_unique:
        raise ValueError('Unexpected validation lengths')
    start = datetime(2008, 9, 26)
    days = {(start+timedelta(days=i)).date().isoformat():dict(records=0, failures=0)
            for i in range(10)}
    for day, failed in zip(dates, outcomes):
        if day not in days or failed not in (0,1):
            raise ValueError('Unexpected validation period or outcome')
        days[day]['records'] += 1
        days[day]['failures'] += int(failed)
    selected = frame[sensors]
    present = selected.notna().astype('int64')
    counts = present.T.dot(present)
    corr = selected.corr(method='pearson', min_periods=20)
    cells = []
    for i,left in enumerate(sensors):
        for right in sensors[:i]:
            n = int(counts.loc[left,right])
            value = float(corr.loc[left,right])
            valid = n >= 20 and math.isfinite(value) and abs(value) <= 1.000001
            cells.append(dict(left=left,right=right,n=n,r=round(max(-1,min(1,value)),4) if valid else None))
    return dict(days=[dict(date=d,**v) for d,v in days.items()], sensors=sensors, pairs=cells)


def _budget_curve(frame, outcomes, scores, expected):
    """Rank without labels, then count failures at fixed workload checkpoints."""
    import numpy as np
    ids = frame.index.to_numpy()
    y = np.asarray(outcomes)
    if (len(ids) != 235 or not frame.index.is_unique or scores.shape != (235, 2)
            or not np.isfinite(scores).all() or y.shape != (235,)
            or not np.isin(y, [0, 1]).all() or y.sum() != 17):
        raise ValueError("Invalid validation inputs")
    orders = [np.lexsort((ids, -scores[:, col])) for col in (0, 1)]
    for order, saved in zip(orders, expected, strict=True):
        if tuple(f"secom-{int(ids[i])+1:06d}" for i in order[:23]) != saved:
            raise ValueError("Ranking disagrees with saved queue")
    # Visit both lists at each rank. Keep the first occurrence of each record.
    merged = list(dict.fromkeys(i for pair in zip(*orders) for i in pair))
    totals = [np.cumsum(y[order]) for order in [*orders, merged]]
    if (len(set(orders[0][:23]) | set(orders[1][:23])) != 40
            or (totals[0][22], totals[1][22], totals[2][39]) != (2, 3, 4)):
        raise ValueError("Validation reference mismatch")
    return [dict(reviews=n, classifier=int(totals[0][n-1]),
                 isolation=int(totals[1][n-1]), merged=int(totals[2][n-1]))
            for n in (5, 10, 15, 23, 30, 40, 50, 60, 80, 100, 120, 150, 180, 210, 235)]


@lru_cache(maxsize=1)
def _process_insights(expected=None):
    from machine_learning.secom_api import export
    # Phase 31 symlinks local/ to the original model directory on this VM.
    root = LOCAL.resolve().parents[2]
    try:
        labels = export.read_source('secom_labels.data',root)
        rows = export.read_source('secom.data',root)
        _, (frame, outcomes) = export.development_split(labels,rows)
        if len(frame)!=235 or sum(outcomes)!=17:
            raise ValueError('Unexpected validation totals')
        dates = [datetime.strptime(labels[i].split(maxsplit=1)[1].strip().strip('"').split()[0],
                                   '%d/%m/%Y').date().isoformat() for i in frame.index]
        result = summarize_validation(frame,outcomes,dates)
        if expected is not None:
            try:
                bundle, _ = api.models()
                with api.lock:
                    values = batch.scores(bundle, frame)
                result["budgets"] = _budget_curve(frame, outcomes, values, expected)
            except (HTTPException, ValueError, RuntimeError, KeyError, TypeError, IndexError):
                # Preserve daily and correlation reports if the new check fails.
                result["budgets"] = None
        return result
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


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
                "queues": queues, "metrics": meta["validation"],
                "process_insights": _process_insights(tuple(
                    tuple(row.record_id for row in queue)
                    for queue in (queues.classifier, queues.isolation_forest)))}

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
