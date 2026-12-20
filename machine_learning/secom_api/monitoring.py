"""Serve the existing Phase 10 application plus read-only drift endpoints."""
import json
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from .api import lock, models
from .batch import BatchRequest
from .drift import CACHE, NAMES, changes, score_profile
from .model import COLUMNS, ORDER, VERSION, scores
from .monitor_view import render
import pandas as pd

router = APIRouter(prefix="/api/v1/monitoring", tags=["Monitoring"])


def context():
    bundle, meta = models()
    try:
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
        data = cache["validation"]
        if (cache["schema"] != 1 or cache["bundle_sha256"] != meta["bundle_sha256"]
                or cache["reference"]["columns"] != COLUMNS or data["model_version"] != VERSION
                or data["sensor_order_sha256"] != ORDER or data["drift"]["rows"] != 235):
            raise ValueError("Reference mismatch")
    except (OSError, KeyError, ValueError, TypeError) as exc:
        raise HTTPException(503, "Rebuild the local reference with python -m machine_learning.secom_api.drift and restart.") from exc
    return bundle, cache


@router.get("/validation")
def validation():
    """Historical comparison of training and validation, with labeled validation metrics."""
    return context()[1]["validation"]


@router.post("/batch")
def batch(request: BatchRequest):
    """Compare 10–500 rows with training sensors and validation score distributions.

    New batches have no labels. No accuracy or failure counts are inferred.
    """
    bundle, cache = context()
    frame = pd.DataFrame([row.features for row in request.records], columns=COLUMNS, dtype=float)
    if frame[bundle["eligible"]].isna().all(axis=1).any():
        raise HTTPException(422, "Provide at least one eligible measurement in every row.")
    with lock:
        profile = score_profile(scores(bundle, frame))
    previous = cache["validation"]["score_summary"]
    diff = {name: {stat: v - previous[name][stat] for stat, v in profile[name].items()}
            for name in NAMES}
    return dict(scope="unlabeled_batch", model_version=VERSION, sensor_order_sha256=ORDER,
                drift=changes(cache["reference"], frame), score_summary=profile,
                score_change_vs_validation=diff, review_only=True)


# A separate entry point keeps the original Phase 10 files unchanged.
from .explanations import app
app.include_router(router)
app.title = "SemiconductorIQ | Quality monitoring"
app.version = "1.3"


@app.get("/monitor", response_class=HTMLResponse, include_in_schema=False)
def dashboard():
    return render(validation())
