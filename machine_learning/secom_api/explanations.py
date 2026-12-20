"""Read-only, retrospective explanation viewer for the Phase 6 validation cases."""
import json
import logging
import math
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Path as Param
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, FiniteFloat

from .api import router as scoring_router, health
from .batch import BatchResult, router as batch_router
from .model import ROOT, LOCAL, ORDER, VERSION
from .export import EXPECTED

REPORT = ROOT / "machine_learning/evaluation/secom_phase6_explanations.json"
QUEUES = LOCAL / "batch_queues.json"
ID = r"^secom-[0-9]{6}$"
router = APIRouter(prefix="/api/v1/explanations", tags=["Validation explanations"])
logger = logging.getLogger(__name__)


class Effect(BaseModel):
    input: str = Field(pattern=r"^(sensor_[0-9]{3}|mean_abs_z|max_abs_z|missing_fraction|fraction_abs_z_gt_3)$")
    contribution: FiniteFloat
    mc_se: FiniteFloat = Field(ge=0)
    was_imputed: bool | None


class Explanation(BaseModel):
    background_score: FiniteFloat
    score: FiniteFloat
    remaining_contribution: FiniteFloat
    top_inputs: list[Effect] = Field(min_length=6, max_length=6)


class Summary(BaseModel):
    record_id: str = Field(pattern=ID)
    classifier_rank: int = Field(ge=1, le=235)
    isolation_rank: int = Field(ge=1, le=235)
    reviewed_by: Literal["Both", "Classifier only", "Isolation only"]


class Detail(Summary):
    scope: Literal["saved_validation_case"] = "saved_validation_case"
    classifier: Explanation
    isolation_forest: Explanation


class Index(BaseModel):
    scope: Literal["saved_validation_cases"] = "saved_validation_cases"
    records: int
    reviews_per_model: int
    shared_reviews: int
    unique_reviews: int
    failures: int
    missed_by_both: int
    cases: list[Summary]


def check(ok):
    if not ok:
        raise ValueError("Saved reports do not agree.")


def validate(report, queues):
    """Validate the paired files without fitting, scoring, or opening a model bundle."""
    q = BatchResult.model_validate(queues)
    check(report["phase"] == 6 and report["input_hashes"] == EXPECTED and report["sensor_order"] == ORDER)
    check(q.model_version == VERSION and q.records == report["validation_rows"] == 235)
    k = q.reviews_per_model
    check(k == report["review_budget_per_model"] == 23)
    lists = []
    for group in (q.classifier, q.isolation_forest):
        check([r.rank for r in group] == list(range(1, k+1)))
        members = {r.record_id: r for r in group}
        check(len(members) == k)
        lists.append(members)
    a, b = lists
    check(len(a.keys() & b.keys()) == q.shared_reviews)
    check(len(a.keys() | b.keys()) == q.unique_reviews == report["unique_reviews"])
    check(all(r.in_both == (r.record_id in a and r.record_id in b)
              for group in lists for r in group.values()))
    cases = {}
    groups = {"Both": 0, "Classifier only": 0, "Isolation only": 0}
    for item in report["cases"]:
        case = Detail(record_id=item["Record"], classifier_rank=item["Classifier rank"],
                      isolation_rank=item["Isolation rank"], reviewed_by=item["Reviewed by"],
                      classifier=item["Classifier"], isolation_forest=item["Isolation Forest"])
        rid = case.record_id
        check(rid not in cases and (rid in a or rid in b))
        category = "Both" if rid in a and rid in b else "Classifier only" if rid in a else "Isolation only"
        check(category == case.reviewed_by)
        groups[category] += 1
        for queue, rank in ((a, case.classifier_rank), (b, case.isolation_rank)):
            check((rank <= k) == (rid in queue))
            if rid in queue:
                hit = queue[rid]
                check(rank == hit.rank)
                check(math.isclose(hit.failure_score, case.classifier.score, abs_tol=1e-8))
                check(math.isclose(hit.anomaly_score, case.isolation_forest.score, abs_tol=1e-8))
        for exp in (case.classifier, case.isolation_forest):
            check(len({t.input for t in exp.top_inputs}) == 6)
            total = exp.background_score + exp.remaining_contribution + sum(t.contribution for t in exp.top_inputs)
            check(abs(total - exp.score) <= 1e-7)
        cases[rid] = case
    f = report["failures"]
    check((groups["Both"], groups["Classifier only"], groups["Isolation only"], f["missed_by_both"])
          == (f["shared"], f["classifier_only"], f["isolation_only"], 13) == (1, 1, 2, 13))
    summaries = [Summary.model_validate(case.model_dump()) for case in
                 sorted(cases.values(), key=lambda c: (c.reviewed_by != "Both", c.record_id))]
    return Index(records=q.records, reviews_per_model=k, shared_reviews=q.shared_reviews,
                 unique_reviews=q.unique_reviews, failures=17, missed_by_both=f["missed_by_both"],
                 cases=summaries), cases


def read_cases():
    try:
        return validate(json.loads(REPORT.read_text(encoding="utf-8-sig")),
                        json.loads(QUEUES.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        logger.warning("Explanation reports unavailable or inconsistent (%s)", type(exc).__name__)
        raise HTTPException(503, "Check the Phase 6 report and run the Phase 9 batch check again.") from exc


@router.get("", response_model=Index)
def list_cases():
    """List only the known validation failures explained in Phase 6."""
    return read_cases()[0]


@router.get("/{record_id}", response_model=Detail)
def get_case(record_id: str = Param(pattern=ID)):
    """Retrieve a saved explanation. No new record is scored."""
    cases = read_cases()[1]
    if record_id not in cases:
        raise HTTPException(404, "No saved Phase 6 explanation for that ID.")
    return cases[record_id]


app = FastAPI(title="SemiconductorIQ | Validation review", version="1.2")
app.add_api_route("/health", health, methods=["GET"])
app.include_router(scoring_router)
app.include_router(batch_router)
app.include_router(router)


@app.get("/review", include_in_schema=False)
def viewer():
    return FileResponse(Path(__file__).with_name("review.html"), headers={"Cache-Control": "no-store"})
