"""Explicit offline snapshot mode. No model loader, prediction endpoints or AI."""
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="SemiconductorIQ · Saved reports only")
data = json.loads(Path(os.environ.get("SECOM_REPORT_PATH", "/reports/reports.json")).read_text(encoding="utf-8"))
app.mount("/console", StaticFiles(directory="frontend/quality-console/src", html=True), name="console")


@app.get("/health")
def health():
    return {"status": "ok", "mode": "reports_only", "inference": False}


def reader(key):
    def read():
        return data[key]
    read.__name__ = key.replace("/", "_")
    return read


for name in ("team/status", "model/status", "team/validation", "monitoring/validation", "investigations"):
    app.add_api_route("/api/v1/" + name, reader(name), methods=["GET"])


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    record_id: str = Field(pattern=r"^secom-[0-9]{6}$")
    use_ai: bool = False


@app.post("/api/v1/investigations")
def investigation(req: Case):
    if req.use_ai:
        raise HTTPException(422, "AI ordering is unavailable in reports-only mode.")
    if req.record_id not in data["cases"]:
        raise HTTPException(404, "No saved investigation for this record.")
    return data["cases"][req.record_id]

from backend.access import protect
protect(app)
