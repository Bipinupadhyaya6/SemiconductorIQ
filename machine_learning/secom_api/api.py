"""Standalone FastAPI demo and reusable router. No raw dataset required at service time."""
from functools import lru_cache
from threading import Lock
import logging
import math

import numpy as np
import pandas as pd
from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .model import COLUMNS, VERSION, load_local, scores

router = APIRouter(prefix="/api/v1", tags=["Experimental quality scores"])
lock = Lock()
logger = logging.getLogger(__name__)


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    record_id: str | None = Field(default=None, max_length=128)
    features: list[float | None] = Field(min_length=590, max_length=590,
        description="Ordered sensor_000 through sensor_589. Use null for missing measurements.")

    @field_validator("features", mode="before")
    @classmethod
    def validate_features(cls, values):
        if not isinstance(values, list) or len(values) != len(COLUMNS):
            raise ValueError("Expected exactly 590 measurements.")
        for value in values:
            if value is None:
                continue
            if type(value) not in (float, int) or abs(value) > np.finfo(np.float32).max or not math.isfinite(value):
                raise ValueError("Use finite numeric sensors within float32 range or null.")
        if all(v is None for v in values):
            raise ValueError("At least one sensor must be observed.")
        return values


class ReviewScores(BaseModel):
    record_id: str | None
    model_version: str
    failure_score: float
    anomaly_score: float
    missing_sensors: int
    review_only: bool = True


@lru_cache(maxsize=1)
def models():
    try:
        return load_local()
    except Exception as exc:
        logger.exception("Could not load the local SECOM bundle")
        raise HTTPException(503, "ML models unavailable. Check the local export and restart.") from exc


@router.get("/model/status")
def status():
    _, meta = models()
    return {"ready": True, "model_version": VERSION, "sensor_count": len(COLUMNS),
            "sensor_order_sha256": meta["sensor_order_sha256"], "review_only": True}


@router.post("/predict", response_model=ReviewScores)
def predict(record: Record):
    """Return two independent ranking scores. Higher values indicate greater review priority."""
    bundle, _ = models()
    frame = pd.DataFrame([record.features], columns=COLUMNS, dtype=float)
    if frame[bundle["eligible"]].isna().all(axis=None):
        raise HTTPException(422, "Provide a reading for at least one eligible sensor.")
    with lock:
        failure, anomaly = scores(bundle, frame)[0]
    return ReviewScores(record_id=record.record_id, model_version=VERSION,
                        failure_score=float(failure), anomaly_score=float(anomaly),
                        missing_sensors=record.features.count(None))


app = FastAPI(title="SemiconductorIQ | Local ML review", version="1.0",
              description="Experimental scores for human review. No automatic pass/fail decision.")
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
