"""Authenticated scoring with a separate, append-only shortlist archive."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import json
import sqlite3

from fastapi import APIRouter, HTTPException, Query, Request
from backend.access import location
from machine_learning.secom_api.batch import BatchRequest, review_batch


def attach_batches(app, database=None, scorer=review_batch):
    path = Path(database or location().with_name("predictions.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    router = APIRouter(prefix="/api/v1/batches", tags=["Prediction history"])
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS batches (
            id TEXT PRIMARY KEY, created TEXT NOT NULL, owner TEXT NOT NULL,
            display TEXT NOT NULL, model TEXT NOT NULL, records INTEGER NOT NULL,
            missing INTEGER NOT NULL, shared INTEGER NOT NULL, selected INTEGER NOT NULL,
            result TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS by_owner ON batches(owner, created DESC);
        """)

    def scope(request):
        user = getattr(request.state, "account", None)
        if not user or user["role"] not in {"admin", "backend", "data"}:
            raise HTTPException(403, "Batch history access required.")
        if user["role"] == "admin":
            return "1", []
        return "owner=?", [user["username"]]

    @router.post("", status_code=201)
    def score(batch: BatchRequest, request: Request):
        scope(request)
        user = request.state.account
        result = scorer(batch)
        uid = uuid4().hex
        meta = dict(id=uid, created=datetime.now(timezone.utc).isoformat(),
                    owner=user["username"], display=user["display"], model=result.model_version,
                    records=result.records, missing=sum(r.features.count(None) for r in batch.records),
                    shared=result.shared_reviews, selected=result.unique_reviews)
        try:
            with closing(sqlite3.connect(path, timeout=8)) as db, db:
                db.execute("""INSERT INTO batches
                    (id,created,owner,display,model,records,missing,shared,selected,result)
                    VALUES (:id,:created,:owner,:display,:model,:records,:missing,:shared,:selected,:result)""",
                    dict(meta, result=result.model_dump_json()))
        except sqlite3.Error as exc:
            raise HTTPException(503, "Could not save the shortlist. Check database access.") from exc
        return dict(**meta, result=result)

    @router.get("")
    def listing(request: Request, q: str = Query("", max_length=80),
                day: str = Query("", pattern=r"^(|[0-9]{4}-[0-9]{2}-[0-9]{2})$"),
                offset: int = Query(0, ge=0, le=100000000)):
        where, args = scope(request)
        if q.strip():
            where += " AND instr(lower(id||' '||owner||' '||display||' '||model),lower(?))>0"
            args.append(q.strip())
        if day:
            where += " AND substr(created,1,10)=?"
            args.append(day)
        with closing(sqlite3.connect(path)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT id,created,owner,display,model,records,missing,shared,selected "
                              "FROM batches WHERE "+where+" ORDER BY created DESC,id DESC LIMIT 21 OFFSET ?",
                              args+[offset]).fetchall()
        return dict(items=[dict(r) for r in rows[:20]], more=len(rows)>20)

    @router.get("/{uid}")
    def detail(uid: str, request: Request):
        where, args = scope(request)
        with closing(sqlite3.connect(path)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM batches WHERE "+where+" AND id=?", args+[uid]).fetchone()
        if not row:
            raise HTTPException(404, "Batch unavailable.")
        return {**dict(row), "result":json.loads(row["result"])}

    app.include_router(router)
