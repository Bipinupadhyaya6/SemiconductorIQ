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


class SystemHealthTests(unittest.TestCase):
    def setUp(self):
        import json
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.d = self.home/'.siq34'
        self.d.mkdir()
        self.file = self.d/'metrics.jsonl'
        self.sample = dict(utc='2026-12-22T11:09:58+00:00',cpu_pct=0.0,available_mib=520,
                           disk_pct=14.8,free_gib=23.87,deployment='ok',backup='ok',health_ms=25,
                           health_http='200',guest_ms=24,guest_http='401',alerts=[],unexpected='PRIVATE')
        self.file.write_text(json.dumps(self.sample))
        self.clock = 1797937798

    def read(self):
        from backend.access import _system_health
        return _system_health(self.home,self.clock)

    def test_sample(self):
        data = self.read()
        self.assertEqual(data['samples'][0]['available_mib'],520)
        self.assertNotIn('PRIVATE',str(data))

    def test_rotated_and_invalid(self):
        import json
        self.file.rename(self.d/'previous.jsonl')
        self.file.write_text('broken\n'+json.dumps(dict(self.sample,cpu_pct=float('nan'))))
        self.assertEqual(len(self.read()['samples']),1)
        self.clock+=86401
        self.assertFalse(self.read()['samples'])

    def test_redaction(self):
        import json
        self.file.write_text(json.dumps(dict(self.sample,alerts=['PRIVATE','high CPU'],backup='PRIVATE')))
        self.assertNotIn('PRIVATE',str(self.read()))
        self.assertIn('high CPU',self.read()['samples'][0]['alerts'])

    def test_history(self):
        d=self.home/'.siq33'
        d.mkdir()
        (d/'history.log').write_text('bad\n1797882214 SKIP siq33 1503569354 Production main deploy 4 2 50882044017 1797882138 '+'a'*40+' PRIVATE')
        events=self.read()['events']
        self.assertEqual(events[0]['commit'],'a'*12)
        self.assertNotIn('PRIVATE',str(events))

    def test_endpoint(self):
        from unittest.mock import patch
        app=FastAPI()
        path=self.home/'accounts.sqlite3'
        protect(app,path)
        password=secrets.token_urlsafe(20)
        with TestClient(app,base_url='http://127.0.0.1',headers={'X-SIQ-Request':'1'}) as client:
            self.assertEqual(client.get(URL+'system-health').status_code,401)
            for role in ('frontend','backend','data','admin'):
                create(path,Account(display=role,username=role,role=role,password=password))
                self.assertEqual(client.post(AUTH+'login',json=dict(username=role,password=password)).status_code,200)
                with patch('backend.access._system_health',return_value={'samples':[]}) as read:
                    response=client.get(URL+'system-health')
                    self.assertEqual(response.status_code,200 if role=='admin' else 403)
                    self.assertEqual(read.called,role=='admin')
                    if role=='admin':
                        self.assertEqual(response.headers['cache-control'],'no-store')
