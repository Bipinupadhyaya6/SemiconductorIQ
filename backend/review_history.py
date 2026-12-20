"""Append-only local human review decisions for one saved validation queue."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from fastapi import APIRouter, HTTPException, Response, Request
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    batch: str = Field(pattern=r"^[a-f0-9]{64}$")
    revision: int = Field(ge=0, le=2147483647)
    reviewed: bool
    note: str = Field(default="", max_length=1000)

def attach(app, database=None, get_validation=None):
    if get_validation is None:
        get_validation = next(route.endpoint for route in app.routes
                              if getattr(route, "path", "") == "/api/v1/team/validation")
    if database is None:
        folder = Path(os.environ.get("SECOM_REVIEW_DIR", Path.home() / ".semiconductoriq"))
        database = folder / "reviews.sqlite3"
    db = Path(database)
    router = APIRouter(prefix="/api/v1/reviews", tags=["Human review history"])

    def connect():
        db.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db, timeout=8)
        conn.row_factory = sqlite3.Row
        conn.execute("""CREATE TABLE IF NOT EXISTS decisions (
            batch TEXT NOT NULL, record_id TEXT NOT NULL, revision INTEGER NOT NULL,
            reviewed INTEGER NOT NULL CHECK(reviewed IN (0,1)), reviewer TEXT NOT NULL,
            note TEXT NOT NULL, saved_at TEXT NOT NULL,
            PRIMARY KEY(batch, record_id, revision))""")
        return conn

    def scope():
        result = jsonable_encoder(get_validation())
        q = result["queues"]
        if result["scope"] != "historical_validation" or q["review_only"] is not True:
            raise HTTPException(503, "Validation queue unavailable.")
        ids = {r["record_id"] for key in ("classifier", "isolation_forest") for r in q[key]}
        data = json.dumps(q, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
        return hashlib.sha256(data).hexdigest(), ids

    def encode(row):
        return {**dict(row), "reviewed": bool(row["reviewed"])}

    @router.get("")
    def latest(response: Response):
        response.headers["Cache-Control"] = "no-store"
        batch, ids = scope()
        with closing(connect()) as conn:
            rows = conn.execute("""SELECT * FROM decisions AS d WHERE batch=? AND revision=(
                SELECT MAX(revision) FROM decisions WHERE batch=d.batch AND record_id=d.record_id)
                ORDER BY saved_at DESC""", (batch,))
            return {"batch": batch, "records": sorted(ids), "items": [encode(r) for r in rows]}

    @router.get("/{record_id}")
    def history(record_id: str, response: Response):
        response.headers["Cache-Control"] = "no-store"
        batch, ids = scope()
        if record_id not in ids:
            raise HTTPException(404, "Record outside review queue.")
        with closing(connect()) as conn:
            rows = conn.execute("""SELECT * FROM decisions WHERE batch=? AND record_id=?
                                   ORDER BY revision DESC""", (batch, record_id))
            return {"batch": batch, "items": [encode(r) for r in rows]}

    @router.put("/{record_id}")
    def save(record_id: str, decision: Decision, request: Request):
        account = getattr(request.state, "account", None)
        if not account or account["role"] not in ("admin", "backend", "data"):
            raise HTTPException(403, "Review access required.")
        reviewer = f"{account['display']} (@{account['username']})"
        batch, ids = scope()
        if batch != decision.batch:
            raise HTTPException(409, "Queue changed. Refresh before reviewing.")
        if record_id not in ids:
            raise HTTPException(404, "Record outside review queue.")
        with closing(connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            version = conn.execute("""SELECT COALESCE(MAX(revision),0) FROM decisions
                                      WHERE batch=? AND record_id=?""", (batch, record_id)).fetchone()[0]
            if decision.revision != version:
                raise HTTPException(409, "Another review was saved. Copy your note and refresh the queue.")
            saved = datetime.now(timezone.utc).isoformat()
            conn.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?,?)",
                         (batch, record_id, version+1, int(decision.reviewed), reviewer,
                          decision.note.strip(), saved))
            return {"record_id": record_id, "revision": version+1, "saved_at": saved}

    app.include_router(router)
