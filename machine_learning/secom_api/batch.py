"""Phase 9. Separate review queues, sharing the Phase 8 fitted models."""
from typing import Literal
import pandas as pd
from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .api import Record, health, lock, models, router as scoring_router
from .model import COLUMNS, VERSION, scores

router = APIRouter(prefix="/api/v1", tags=["Batch review"])


class BatchRow(Record):
    record_id: str = Field(pattern=r"^secom-[0-9]{6}$",
                           description="One-based source row, for example secom-001097.")


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    records: list[BatchRow] = Field(min_length=10, max_length=500)

    @field_validator("records")
    @classmethod
    def distinct_ids(cls, records):
        ids = {r.record_id for r in records}
        if "secom-000000" in ids or len(ids) != len(records):
            raise ValueError("Use unique positive source row IDs.")
        return records


class RankedRow(BaseModel):
    record_id: str
    rank: int
    failure_score: float
    anomaly_score: float
    missing_sensors: int
    in_both: bool


class BatchResult(BaseModel):
    model_version: str
    review_only: Literal[True] = True
    records: int
    reviews_per_model: int
    shared_reviews: int
    unique_reviews: int
    classifier: list[RankedRow]
    isolation_forest: list[RankedRow]


def rank_rows(rows, values):
    k = len(rows) // 10
    # Fixed-width SECOM identifiers sort like the original source row numbers.
    def top(column):
        return sorted(range(len(rows)),
                      key=lambda i: (-float(values[i, column]), rows[i].record_id))[:k]
    classifier, isolation = top(0), top(1)
    shared = set(classifier) & set(isolation)

    def entries(order):
        return [RankedRow(record_id=rows[i].record_id, rank=rank,
                          failure_score=float(values[i, 0]), anomaly_score=float(values[i, 1]),
                          missing_sensors=rows[i].features.count(None), in_both=i in shared)
                for rank, i in enumerate(order, 1)]

    return BatchResult(model_version=VERSION, records=len(rows), reviews_per_model=k,
                       shared_reviews=len(shared), unique_reviews=2*k-len(shared),
                       classifier=entries(classifier), isolation_forest=entries(isolation))


@router.post("/review/batch", response_model=BatchResult)
def review_batch(request: BatchRequest):
    """Rank one batch independently by each score. Review floor(n/10) per model.

    For a single review budget choose one queue. A merged queue can exceed the budget.
    Only send sensor values and IDs. Labels stay with the evaluator.
    """
    bundle, _ = models()
    frame = pd.DataFrame([r.features for r in request.records], columns=COLUMNS, dtype=float)
    if frame[bundle["eligible"]].isna().all(axis=1).any():
        raise HTTPException(422, "Every record needs at least one observed eligible sensor.")
    with lock:
        values = scores(bundle, frame)
    return rank_rows(request.records, values)


app = FastAPI(title="SemiconductorIQ | Batch review", version="1.1",
              description="Experimental human review. Scores do not assign a pass or fail label.")
app.add_api_route("/health", health, methods=["GET"])
app.include_router(scoring_router)
app.include_router(router)
