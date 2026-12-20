"""Local authentication tests with a disposable review queue."""
from pathlib import Path
from tempfile import TemporaryDirectory
import secrets
import sqlite3
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.access import protect, create, Account, connect
from backend.review_history import attach

AUTH = "/api/v1/auth"
QUEUE = "/api/v1/reviews"
RID = "/secom-001304"


class AccessTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "accounts.sqlite3"
        self.notes = Path(tmp.name) / "reviews.sqlite3"
        self.app = FastAPI()
        attach(self.app, self.notes, lambda: dict(scope="historical_validation",
            queues=dict(review_only=True, classifier=[dict(record_id=RID[1:])], isolation_forest=[])))
        protect(self.app, self.db)
        self.pw = secrets.token_urlsafe(24)
        self.client = self.browser()

    def browser(self):
        c = TestClient(self.app, base_url="http://127.0.0.1", headers={"X-SIQ-Request":"1"})
        self.addCleanup(c.close)
        return c

    def login(self, role):
        create(self.db, Account(username="qa", password=self.pw, display="Reviewer", role=role))
        res = self.client.post(AUTH+"/login", json=dict(username="qa", password=self.pw))
        self.assertEqual(res.status_code, 200)
        self.assertIn("httponly", res.headers["set-cookie"].lower())

    def test_anonymous_and_origin(self):
        self.assertEqual(self.client.get(QUEUE).status_code, 401)
        r = self.client.post(AUTH+"/login", json={}, headers={"Origin":"http://localhost:1234"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.post(AUTH+"/login", json=dict(username="qa",password=self.pw)).status_code,401)

    def test_read_only(self):
        self.login("frontend")
        self.assertEqual(self.client.get(QUEUE).status_code,200)
        self.assertEqual(self.client.get(AUTH+"/users").status_code,403)
        self.assertEqual(self.client.post("/api/v1/predict",json={}).status_code,403)
        self.assertEqual(self.client.put(QUEUE+RID,json={}).status_code,403)

    def test_review_identity_and_legacy(self):
        self.login("data")
        batch = self.client.get(QUEUE).json()["batch"]
        with sqlite3.connect(self.notes) as db:
            db.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?,?)",
                       (batch,RID[1:],1,1,"Legacy","Previous note","2026-01-01"))
        db.close()
        body = dict(batch=batch, revision=1, reviewed=True, note="Checked")
        self.assertEqual(self.client.put(QUEUE+RID,json=dict(body, reviewer="Fake")).status_code,422)
        self.assertTrue(self.client.put(QUEUE+RID,json=body).is_success)
        history = self.client.get(QUEUE+RID).json()["items"]
        self.assertEqual([r["reviewer"] for r in history], ["Reviewer (@qa)", "Legacy"])

    def test_logout(self):
        self.login("backend")
        cookie = self.client.cookies.get("siq_session")
        self.assertEqual(self.client.post(AUTH+"/logout",json={}).status_code,200)
        self.client.cookies.set("siq_session",cookie)
        self.assertEqual(self.client.get(QUEUE).status_code,401)

    def test_expiration(self):
        self.login("backend")
        with connect(self.db) as db:
            db.execute("UPDATE sessions SET expires=0")
        self.assertEqual(self.client.get(QUEUE).status_code,401)

    def test_team(self):
        self.login("admin")
        new = dict(username="dev",role="backend",display="Dev",password=self.pw)
        self.assertEqual(self.client.post(AUTH+"/users",json=new).status_code,201)
        other = self.browser()
        self.assertEqual(other.post(AUTH+"/login",json=dict(username="dev",password=self.pw)).status_code,200)
        self.assertEqual(self.client.post(AUTH+"/users/qa/toggle").status_code,409)
        self.assertEqual(self.client.post(AUTH+"/users/dev/toggle").status_code,200)
        self.assertEqual(other.get(QUEUE).status_code,401)
