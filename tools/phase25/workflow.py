"""Isolated workflow test using the existing trusted local model and synthetic input."""
from pathlib import Path
import csv
import os
import secrets
import sys
import subprocess
import json
import tempfile
from fastapi.testclient import TestClient
from store import backup,restore

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))


def require(value,label):
    if not value:
        raise RuntimeError(label)


def main(folder):
    base=Path(folder)
    data=Path(os.environ["SECOM_REVIEW_DIR"]) if "--restored" in sys.argv else base/"test"
    os.environ["SECOM_REVIEW_DIR"]=str(data)
    os.environ.pop("SECOM_OLLAMA_MODEL",None)
    from backend.quality_console import create_app
    from backend.access import Account,create,location
    password=secrets.token_urlsafe(24)
    def client():
        return TestClient(create_app(),base_url="http://127.0.0.1",headers={"X-SIQ-Request":"1"})
    def login(c):
        require(c.post("/api/v1/auth/login",json=dict(username="qa",password=password)).status_code==200,"login")
    if "--restored" in sys.argv:
        password,token,url,batch=json.load(sys.stdin)
        with client() as c:
            c.cookies.set("siq_session",token)
            require(c.get(url).status_code==401,"old session survived restore")
            c.cookies.clear()
            login(c)
            require(c.get(url).json()["items"][0]["note"]=="Temporary QA","review restored")
            require(c.get("/api/v1/batches/"+batch["id"]).json()==batch,"batch restored")
            require(c.post("/api/v1/auth/logout",json={}).is_success,"logout")
            require(c.get(url).status_code==401,"session revoked")
        return
    with client() as c:
        create(location(),Account(username="qa",display="Test",role="admin",password=password))
        for url in ["/console/","/console/admin.js","/console/access.css","/health"]:
            require(c.get(url).status_code==200,url)
        for url in ["/api/v1/admin/summary","/api/v1/reviews","/api/v1/batches","/api/v1/model/status"]:
            require(c.get(url).status_code==401,url)
        login(c)
        for route in ["model/status","team/status","team/validation","monitoring/validation","investigations"]:
            require(c.get("/api/v1/"+route).status_code==200,route)
        rid=c.get("/api/v1/investigations").json()["cases"][0]["record_id"]
        require(c.post("/api/v1/investigations",json={"record_id":rid,"use_ai":False}).status_code==200,"case")
        journal=c.get("/api/v1/reviews").json()
        url="/api/v1/reviews/"+rid
        body=dict(batch=journal["batch"],revision=0,reviewed=True,note="Temporary QA")
        require(c.put(url,json=body).is_success,"save")
        require(c.put(url,json=body).status_code==409,"stale revision")
        with (ROOT/"docs/synthetic-20.csv").open(encoding="utf-8-sig",newline="") as f:
            records=[dict(record_id=r["record_id"],features=[float(r[f"sensor_{i:03d}"]) if r[f"sensor_{i:03d}"] else None for i in range(590)]) for r in csv.DictReader(f)]
        require(len(records)==20,"expected 20 synthetic records")
        r=c.post("/api/v1/batches",json={"records":records})
        require(r.status_code==201,"scoring")
        batch=r.json()
        require(batch["result"]["reviews_per_model"]==2,"review budget")
        require(c.get("/api/v1/admin/summary").json()["totals"]["records"]==20,"admin totals")
        token=c.cookies.get("siq_session")
    saved=backup(data,base/"backup")
    require(len(saved)==3,"database count")
    restored=base/"restore"
    restore(base/"backup",restored)
    try:
        restore(base/"backup",restored)
    except FileExistsError:
        pass
    else:
        raise RuntimeError("Restore must refuse existing directories")
    os.environ["SECOM_REVIEW_DIR"]=str(restored)
    subprocess.run([sys.executable,__file__,"--restored"],input=json.dumps([password,token,url,batch]),text=True,check=True)
    print("PASS | Test login, review, conflict, scoring, archive, admin, backup, restore, logout")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        main(folder)
