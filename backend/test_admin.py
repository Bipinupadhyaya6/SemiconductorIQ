import secrets
import tempfile
import unittest
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.access import Account, create, protect

URL = "/api/v1/admin/"
AUTH = "/api/v1/auth/"


class AdminTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "accounts.sqlite3"
        self.app = FastAPI()
        protect(self.app,self.path)
        self.pw=secrets.token_urlsafe(22)
        for name,role in [('owner','admin'),('other','data')]:
            create(self.path,Account(display=name,username=name,role=role,password=self.pw))
        self.owner=self.login('owner')
        self.other=self.login('other')

    def login(self,name):
        client=TestClient(self.app,base_url="http://127.0.0.1",headers={"X-SIQ-Request":"1"})
        self.addCleanup(client.close)
        self.assertEqual(client.post(AUTH+"login",json=dict(username=name,password=self.pw)).status_code,200)
        return client

    def test_permissions(self):
        self.assertEqual(self.other.get(URL+'summary').status_code,403)
        self.assertEqual(self.other.post(URL+'role/other',json=dict(previous='data',role='admin')).status_code,403)
        self.assertEqual(self.owner.post(URL+'role/owner',json=dict(previous='admin',role='data')).status_code,409)

    def test_change_and_audit(self):
        body=dict(previous='data',role='backend')
        self.assertEqual(self.owner.post(URL+'role/other',json=body).status_code,200)
        self.assertEqual(self.other.get(AUTH+'me').status_code,401)
        self.assertEqual(self.owner.post(URL+'role/other',json=body).status_code,409)
        data=self.owner.get(URL+'summary').json()
        self.assertEqual(data['events'][0]['event'],'Role changed')
        self.assertEqual(data['sessions'],1)
        self.assertIsNone(data['totals'])
        self.assertNotIn(self.pw,str(data))
        self.assertNotIn('digest',str(data))
        self.assertEqual(self.login('other').get(AUTH+'me').json()['role'],'backend')
