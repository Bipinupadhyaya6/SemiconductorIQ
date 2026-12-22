"""Local accounts and revocable sessions. Run python -m backend.access --help."""
import argparse
from contextlib import contextmanager
from getpass import getpass
from hashlib import pbkdf2_hmac, sha256
from hmac import compare_digest
import os
from pathlib import Path
import secrets
import sqlite3
import time
from typing import Literal

from contextlib import closing
from datetime import datetime, timedelta, timezone
from fastapi import Query, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware

PREFIX = "/api/v1/auth"
COOKIE = "siq_session"
TTL = 8 * 3600
ROLES = ("admin", "backend", "data", "frontend")
READ = {"/api/v1/" + p for p in (
    "model/status", "team/status", "team/validation", "monitoring/validation",
    "investigations", "explanations", "reviews", "auth/me")}
SCORING = {"/api/v1/predict", "/api/v1/review/batch", "/api/v1/monitoring/batch"}


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,31}$")
    password: SecretStr = Field(min_length=1, max_length=256)


class Account(Login):
    display: str = Field(min_length=1, max_length=24)
    role: Literal["admin", "backend", "data", "frontend"]


def location():
    return Path(os.getenv("SECOM_REVIEW_DIR", Path.home() / ".semiconductoriq")) / "accounts.sqlite3"


@contextmanager
def connect(path):
    con = sqlite3.connect(path, timeout=8)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def init(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS audit (
            id INTEGER PRIMARY KEY, stamp TEXT NOT NULL, actor TEXT NOT NULL,
            event TEXT NOT NULL, target TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS accounts (
            username TEXT PRIMARY KEY, display TEXT NOT NULL, role TEXT NOT NULL,
            salt BLOB NOT NULL, digest BLOB NOT NULL, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY, username TEXT NOT NULL, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS failures (ip TEXT, stamp INTEGER);
        CREATE INDEX IF NOT EXISTS recent_failures ON failures(ip,stamp);
        """)


def derive(password, salt):
    return pbkdf2_hmac("sha256", password.encode(), salt, 600000)


class RoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    previous: Literal["admin","backend","data","frontend"]
    role: Literal["admin","backend","data","frontend"]


def log_event(con,actor,event,target=""):
    con.execute("INSERT INTO audit(stamp,actor,event,target) VALUES(?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(), actor,event,target))


def require_admin(con,actor):
    con.execute("BEGIN IMMEDIATE")
    if not con.execute("SELECT 1 FROM accounts WHERE username=? AND role='admin' AND active=1",(actor,)).fetchone():
        raise HTTPException(403,"Administrator required.")


def create(path, account, actor=None):
    password = account.password.get_secret_value()
    if len(password.strip()) < 15 or not account.display.strip() or not account.display.isprintable():
        raise ValueError("Use a valid display name and at least 15 password characters.")
    salt = secrets.token_bytes(16)
    digest = derive(password, salt)
    with connect(path) as con:
        if actor is not None:
            require_admin(con,actor)
        log_event(con,actor or "[local CLI]","Account created",account.username.lower()+" · "+account.role)
        con.execute("INSERT INTO accounts(username,display,role,salt,digest) VALUES(?,?,?,?,?)",
                    (account.username.lower(), account.display.strip(), account.role, salt, digest))


def session_id(req):
    return sha256(req.cookies.get(COOKIE, "").encode()).hexdigest()


def identity(path, req):
    with connect(path) as con:
        user = con.execute("""SELECT a.username,a.display,a.role,s.expires FROM accounts a
            JOIN sessions s ON s.username=a.username
            WHERE s.id=? AND s.expires>? AND a.active=1""",
            (session_id(req), int(time.time()))).fetchone()
        return dict(user) if user else None


def allowed(role, method, path):
    if role == "admin":
        return True
    if path == "/api/v1/batches" or path.startswith("/api/v1/batches/"):
        return role in ("backend", "data") and method in ("GET", "POST")
    if method in ("GET", "HEAD"):
        return (path in READ or path.startswith(("/api/v1/reviews/", "/api/v1/explanations/"))
                or (role == "backend" and path in ("/docs", "/openapi.json", "/docs/oauth2-redirect")))
    if method == "POST":
        return path in (PREFIX + "/logout", "/api/v1/investigations") or (
            path in SCORING and role in ("backend", "data"))
    return method == "PUT" and path.startswith("/api/v1/reviews/") and role in ("backend", "data")


def _system_health(home, now):
    """Expose only selected, typed monitoring fields. Never return raw lines."""
    import json
    import math
    import re

    def tail(path, count):
        if path.is_symlink() or not path.is_file():
            return []
        try:
            with path.open('rb') as f:
                start = max(0, f.seek(0, 2) - 256 * 1024)
                f.seek(start)
                if start:
                    f.readline()
                return f.read(256 * 1024).decode('utf-8', 'replace').splitlines()[-count:]
        except OSError:
            return []

    bounds = dict(cpu_pct=100, available_mib=10**8, disk_pct=100, free_gib=10**8,
                  health_ms=60000, guest_ms=60000)
    backups = {'ok', 'writing', 'missing', 'unreadable', 'overdue-or-clock',
               'invalid', 'incomplete', 'checksum-error'}
    deploys = {'ok', 'running', 'unknown', 'unreadable', 'failed', 'stalled'}
    labels = {'high CPU', 'low available memory', 'slow HTTPS', 'low disk space',
              'release agent error', 'health HTTP error', 'guest HTTP error'}
    labels.update('deployment '+s for s in deploys)
    labels.update('daily backup '+s for s in backups)
    labels.update(s+' inactive' for s in ('nginx.service', 'semiconductoriq.service',
                                           'cron.service', 'siq33.timer'))
    samples = {}
    root = home / '.siq34'
    lines = tail(root/'metrics.jsonl', 320)
    if len(lines) < 300:
        lines = tail(root/'previous.jsonl', 320-len(lines)) + lines
    for line in lines:
        try:
            r = json.loads(line)
            t = datetime.fromisoformat(r['utc'])
            if t.tzinfo is None:
                continue
            ts = int(t.timestamp())
            if not now-86400 <= ts <= now+60:
                continue
            if any(type(r[k]) not in (int, float) or not 0 <= r[k] <= maximum
                   or not math.isfinite(r[k]) for k, maximum in bounds.items()):
                continue
            if not isinstance(r['alerts'], list):
                continue
            row = {k:r[k] for k in bounds}
            row.update(ts=ts, backup=r['backup'] if r['backup'] in backups else 'unknown',
                       deployment=r['deployment'] if r['deployment'] in deploys else 'unknown',
                       alerts=sorted({a if a in labels else 'Other alert' for a in r['alerts'][:24]}))
            for key in ('health_http','guest_http'):
                row[key] = r[key] if re.fullmatch('[0-9]{3}',r[key]) else '—'
            samples[ts] = row
        except (KeyError, ValueError, TypeError, OverflowError, OSError, RecursionError):
            continue
    events = []
    for line in reversed(tail(home/'.siq33/history.log', 200)):
        p = line.split()
        if (len(p) == 13 and p[2:6] == ['siq33','1503569354','Production','main']
                and p[6] in ('plan','deploy') and re.fullmatch('[0-9]{10}',p[0])
                and re.fullmatch('[a-f0-9]{40}',p[11])
                and p[1] in ('OK','START','SKIP','FAILED-check-journal')):
            events.append(dict(ts=int(p[0]), mode=p[6], commit=p[11][:12],
                               status=p[1].split('-')[0]))
            if len(events) == 12:
                break
    return dict(now=now, samples=[samples[k] for k in sorted(samples)], events=events)


def protect(app, path=None):
    path = Path(path or location()).resolve()
    init(path)

    @app.middleware("http")
    async def gate(req: Request, call_next):
        route = req.scope["path"]
        method = req.method
        public = (method in ("GET", "HEAD") and (route == "/health" or route == "/console"
                  or route.startswith("/console/"))) or (method == "POST" and route == PREFIX + "/login")
        if method not in ("GET", "HEAD", "OPTIONS"):
            origin = req.headers.get("origin")
            if (req.headers.get("x-siq-request") != "1" or
                    (origin and origin != str(req.base_url).rstrip("/"))):
                return JSONResponse({"detail":"Use the same-origin console."}, status_code=403)
        if not public:
            user = identity(path, req)
            if not user:
                return JSONResponse({"detail":"Sign in to continue."}, status_code=401)
            if not allowed(user["role"], method, route):
                return JSONResponse({"detail":"Permission denied."}, status_code=403)
            req.state.account = user
        response = await call_next(req)
        if route.startswith(PREFIX) and response.status_code == 422:
            response = JSONResponse({"detail":"Check account fields and password length."},status_code=422)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.get("/api/v1/admin/system-health")
    def system_health(req: Request):
        if req.state.account["role"] != "admin":
            raise HTTPException(403, "Administrator required.")
        return _system_health(Path.home(), int(time.time()))

    @app.get("/api/v1/admin/summary")
    def summary(req: Request, offset: int = Query(0, ge=0, le=10000000)):
        if req.state.account["role"] != "admin":
            raise HTTPException(403,"Administrator required.")
        now = datetime.now(timezone.utc)
        first = (now.date()-timedelta(days=6)).isoformat()
        with connect(path) as con:
            events = [dict(r) for r in con.execute(
                "SELECT * FROM audit ORDER BY id DESC LIMIT 26 OFFSET ?", (offset,))]
            sessions = con.execute("SELECT COUNT(*) FROM sessions WHERE expires>?",(int(now.timestamp()),)).fetchone()[0]
            accounts = [dict(r) for r in con.execute(
                "SELECT username,display,role,active FROM accounts ORDER BY username")]
        sizes, errors = {}, []
        totals, days = None, []
        for name in ("accounts","predictions","reviews"):
            db = path if name=="accounts" else path.with_name(name+".sqlite3")
            try:
                sizes[name] = sum(p.stat().st_size for p in (db,Path(str(db)+"-wal"),Path(str(db)+"-shm")) if p.exists())
                if name!="predictions" or not db.exists():
                    continue
                with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as con:
                    con.row_factory = sqlite3.Row
                    con.execute("BEGIN")
                    totals = dict(con.execute("""SELECT COUNT(*) batches, COALESCE(SUM(records),0) records,
                        COALESCE(SUM(selected),0) selected, COALESCE(SUM(shared),0) shared FROM batches""").fetchone())
                    days = [dict(r) for r in con.execute("""SELECT substr(created,1,10) day,
                        SUM(records) records, COUNT(*) batches FROM batches WHERE created>=?
                        GROUP BY substr(created,1,10) ORDER BY day""",(first,))]
            except (OSError,sqlite3.Error):
                errors.append(name)
                if name=="predictions":
                    totals = None
        return dict(as_of=now.isoformat(),accounts=accounts,sessions=sessions,events=events[:25],
                    more=len(events)>25,storage=sizes,errors=errors,totals=totals,days=days)

    @app.post("/api/v1/admin/role/{username}")
    def role(username: str, form: RoleUpdate, req: Request):
        actor = req.state.account["username"]
        if username==actor:
            raise HTTPException(409,"You cannot change your own role.")
        with connect(path) as con:
            require_admin(con,actor)
            row=con.execute("SELECT role FROM accounts WHERE username=?",(username,)).fetchone()
            if not row:
                raise HTTPException(404,"Unknown account.")
            if row["role"]!=form.previous:
                raise HTTPException(409,"Role changed. Refresh and try again.")
            if row["role"]!=form.role:
                con.execute("UPDATE accounts SET role=? WHERE username=?",(form.role,username))
                con.execute("DELETE FROM sessions WHERE username=?",(username,))
                log_event(con,actor,"Role changed",username+" · "+row["role"]+" → "+form.role)
        return {"updated":username}


    @app.post(PREFIX + "/login")
    def login(req: Request, form: Login, response: Response):
        now = int(time.time())
        ip = req.client.host if req.client else "local"
        username = form.username.lower()
        with connect(path) as con:
            con.execute("DELETE FROM failures WHERE stamp<=?", (now-300,))
            con.execute("DELETE FROM sessions WHERE expires<=?", (now,))
            if con.execute("SELECT count(*) FROM failures WHERE ip=?", (ip,)).fetchone()[0] >= 10:
                raise HTTPException(429, "Too many attempts. Wait five minutes.")
            reserve = con.execute("INSERT INTO failures VALUES(?,?)", (ip,now)).lastrowid
            row = con.execute("SELECT * FROM accounts WHERE username=?", (username,)).fetchone()
        digest = derive(form.password.get_secret_value(), row["salt"] if row else bytes(16))
        if not row or not compare_digest(row["digest"], digest) or not row["active"]:
            raise HTTPException(401, "Invalid username or password.")
        token = secrets.token_urlsafe(32)
        with connect(path) as con:
            con.execute("DELETE FROM failures WHERE rowid=? AND ip=?", (reserve,ip))
            con.execute("DELETE FROM sessions WHERE id=?", (session_id(req),))
            inserted = con.execute("""INSERT INTO sessions SELECT ?,username,? FROM accounts
                WHERE username=? AND active=1 AND digest=?""",
                (sha256(token.encode()).hexdigest(),now+TTL,username,digest))
            if not inserted.rowcount:
                raise HTTPException(401, "Account changed. Sign in again.")
            log_event(con,username,"Signed in")
        response.set_cookie(COOKIE, token, max_age=TTL, httponly=True, samesite="strict",
                            secure=req.url.scheme=="https", path="/")
        return {"username":username,"display":row["display"],"role":row["role"],"expires":now+TTL}

    @app.get(PREFIX + "/me")
    def me(req: Request):
        return req.state.account

    @app.post(PREFIX + "/logout")
    def logout(req: Request, response: Response):
        with connect(path) as con:
            con.execute("DELETE FROM sessions WHERE id=?", (session_id(req),))
            log_event(con,req.state.account["username"],"Signed out")
        response.delete_cookie(COOKIE, path="/", httponly=True, samesite="strict")
        return {"signed_out":True}

    @app.get(PREFIX + "/users")
    def users():
        with connect(path) as con:
            return [dict(r) for r in con.execute(
                "SELECT username,display,role,active FROM accounts ORDER BY username")]

    @app.post(PREFIX + "/users",status_code=201)
    def add(form: Account, req: Request):
        try:
            create(path,form,req.state.account["username"])
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Username already exists.")
        except ValueError as exc:
            raise HTTPException(422,str(exc))
        return {"created":form.username.lower()}

    @app.post(PREFIX + "/users/{username}/toggle")
    def toggle(username: str, req: Request):
        if username == req.state.account["username"]:
            raise HTTPException(409,"You cannot disable your own account.")
        with connect(path) as con:
            actor = req.state.account["username"]
            require_admin(con,actor)
            if not con.execute("UPDATE accounts SET active=1-active WHERE username=?", (username,)).rowcount:
                raise HTTPException(404, "Unknown account.")
            enabled=con.execute("SELECT active FROM accounts WHERE username=?",(username,)).fetchone()[0]
            log_event(con,actor,"Enabled" if enabled else "Disabled",username)
            con.execute("DELETE FROM sessions WHERE username=?", (username,))
        return {"updated":username}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["create","reset"])
    parser.add_argument("username")
    parser.add_argument("--role", choices=ROLES,default="frontend")
    parser.add_argument("--display")
    args = parser.parse_args()
    path = location()
    init(path)
    secret = getpass("Password (15 or more characters): ")
    if len(secret.strip()) < 15 or len(secret)>256 or secret != getpass("Confirm password: "):
        raise SystemExit("Password length or confirmation invalid.")
    if args.action=="create":
        try:
            create(path,Account(username=args.username,display=args.display or args.username,
                                role=args.role,password=secret))
        except sqlite3.IntegrityError:
            raise SystemExit("Account exists. Use reset to change the password.")
        except ValueError:
            raise SystemExit("Check the username and display name.")
    else:
        salt = secrets.token_bytes(16)
        with connect(path) as con:
            if not con.execute("UPDATE accounts SET salt=?,digest=? WHERE username=?",
                               (salt,derive(secret,salt),args.username.lower())).rowcount:
                raise SystemExit("Unknown account.")
            con.execute("DELETE FROM sessions WHERE username=?",(args.username.lower(),))
            log_event(con,"[local CLI]","Password reset",args.username.lower())
    print("Account saved.",args.username.lower())


if __name__=="__main__":
    main()
