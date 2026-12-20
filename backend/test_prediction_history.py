from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import sqlite3
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.prediction_history import attach_batches
from machine_learning.secom_api.batch import BatchResult

URL = "/api/v1/batches"


def score(batch):
    row = dict(rank=1, record_id=batch.records[0].record_id, failure_score=.12,
               anomaly_score=.43, missing_sensors=1, in_both=True)
    return BatchResult(model_version="demo", records=10, reviews_per_model=1,
                       shared_reviews=1, unique_reviews=1, classifier=[row], isolation_forest=[row])


class HistoryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "history.db"
        self.user = dict(role="data", username="amit", display="Amit")
        self.payload = {"records":[dict(record_id=f"secom-{i:06d}", features=[None]+[1]*589)
                                   for i in range(1,11)]}
        self.c = self.client()

    def client(self):
        app = FastAPI()
        @app.middleware("http")
        async def who(req, call_next):
            req.state.account = self.user
            return await call_next(req)
        attach_batches(app,self.path,score)
        client = TestClient(app)
        self.addCleanup(client.close)
        return client

    def save(self):
        r = self.c.post(URL,json=self.payload)
        self.assertEqual(r.status_code,201)
        return r.json()

    def test_restart(self):
        b = self.save()
        self.assertEqual(self.client().get(URL+"/"+b["id"]).json(), b)
        self.assertEqual(b["missing"],10)
        with sqlite3.connect(self.path) as db:
            self.assertNotIn("features",str(db.execute("select * from batches").fetchall()))
        db.close()

    def test_scope(self):
        b = self.save()
        self.user.update(username="other",role="backend")
        self.assertEqual(self.c.get(URL).json()["items"],[])
        self.assertEqual(self.c.get(URL+"/"+b["id"]).status_code,404)
        self.user.update(role="admin")
        self.assertEqual(self.c.get(URL+"/"+b["id"]).status_code,200)
        self.user.update(role="frontend")
        self.assertEqual(self.c.get(URL).status_code,403)
        self.assertEqual(self.c.post(URL,json=self.payload).status_code,403)

    def test_filters(self):
        a,b = self.save(),self.save()
        self.assertNotEqual(a["id"],b["id"])
        self.assertEqual(len(self.c.get(URL,params={"q":"AMIT","day":b["created"][:10]}).json()["items"]),2)
        self.assertEqual(len(self.c.get(URL,params={"q":b["id"]}).json()["items"]),1)
        self.assertEqual(self.c.get(URL+"?day=1999-01-01").json()["items"],[])

    def test_no_spoof(self):
        self.assertEqual(self.c.post(URL,json=dict(self.payload,owner="other")).status_code,422)
        self.assertEqual(self.c.get(URL).json()["items"],[])
