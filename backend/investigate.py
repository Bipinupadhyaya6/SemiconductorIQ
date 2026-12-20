"""Phase 14 adds retrospective investigation routes to the Phase 13 shared app."""
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from agents.secom_investigation import investigate, local_model
from backend.secom_team import create_app as create_team_app
from machine_learning.secom_api import explanations, monitoring

router = APIRouter(prefix="/api/v1/investigations", tags=["Case investigations"])


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    record_id: str = Field(pattern=explanations.ID)
    use_ai: bool = False


@router.get("")
def available_cases():
    """Return the four archived validation cases and optional AI configuration."""
    index = explanations.list_cases()
    return {"cases": index.cases, "ai_configured": bool(local_model()), "scope": index.scope}


@router.post("")
def report(req: InvestigationRequest):
    """Assemble a read-only report. Local model ranking requires explicit opt-in."""
    index, cases = explanations.read_cases()
    if req.record_id not in cases:
        raise HTTPException(404, "No saved investigation evidence for this record.")
    historical = monitoring.validation()
    m = historical["validation_metrics"]
    counts = (historical["drift"]["rows"], m["reviewed_each"], m["unique_reviews"],
              m["failures"], m["missed_by_both"])
    if counts != (index.records, index.reviews_per_model, index.unique_reviews,
                  index.failures, index.missed_by_both):
        raise HTTPException(503, "The monitoring reference differs from the saved case period.")
    return investigate(index, cases[req.record_id], historical["drift"], req.use_ai)


def create_app():
    app = create_team_app()
    known = set(app.openapi()["paths"]) | {getattr(r, "path", "") for r in app.routes}
    if known & {"/api/v1/investigations", "/investigate"}:
        raise RuntimeError("An investigation route exists. Coordinate with the backend owner before registering it twice.")
    app.include_router(router)

    @app.get("/investigate", include_in_schema=False)
    def page():
        return FileResponse(Path(__file__).with_name("investigate.html"), headers={"Cache-Control":"no-store"})

    app.openapi_schema = None
    return app
