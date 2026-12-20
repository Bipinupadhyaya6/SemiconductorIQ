"""Exercise HTTP routes with synthetic queues and a temporary database."""
import json
import socket
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import uvicorn
from fastapi import FastAPI
from backend.review_history import attach


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.q = dict(review_only=True, classifier=[{"record_id": "secom-001304"}],
                      isolation_forest=[], model_version="v1")
        self.start()
        self.item = dict(batch=self.call()[1]["batch"], revision=0,
                         reviewed=True, note="Verify the measurement log.")
        self.rid = "/secom-001304"

    def start(self):
        app = FastAPI()
        @app.middleware("http")
        async def identify(request, call_next):
            request.state.account = dict(role="data", username="amit", display="Amit")
            return await call_next(request)
        attach(app, Path(self.temp.name) / "test.sqlite3",
               lambda: dict(scope="historical_validation", queues=self.q))
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self.url = "http://127.0.0.1:%d/api/v1/reviews" % sock.getsockname()[1]
        self.server = uvicorn.Server(uvicorn.Config(app, log_level="error", ws="none"))
        self.thread = threading.Thread(target=self.server.run, kwargs={"sockets": [sock]}, daemon=True)
        self.thread.start()
        limit = time.monotonic() + 10
        while not self.server.started:
            if time.monotonic() > limit:
                self.fail("Startup timed out")
            time.sleep(.02)

    def tearDown(self):
        self.server.should_exit = True
        self.thread.join(5)

    def call(self, path="", body=None):
        req = Request(self.url + path, method="GET" if body is None else "PUT",
                      data=None if body is None else json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as exc:
            return exc.code, json.load(exc)

    def test_restart_and_reopen(self):
        self.assertEqual(self.call(self.rid, self.item)[0], 200)
        self.tearDown()
        self.start()
        self.assertEqual(self.call()[1]["items"][0]["note"], self.item["note"])
        self.assertEqual(self.call(self.rid, dict(self.item, revision=1, reviewed=False))[0], 200)
        self.assertEqual([r["reviewed"] for r in self.call(self.rid)[1]["items"]], [False, True])

    def test_concurrent_writers(self):
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda name: self.call(self.rid, dict(self.item, note=name))[0],
                                  ["Amit", "Bipin"]))
        self.assertEqual(sorted(codes), [200, 409])

    def test_unknown_record(self):
        self.assertEqual(self.call("/secom-999999", self.item)[0], 404)
        self.assertEqual(self.call("/secom-999999")[0], 404)

    def test_batch_change(self):
        self.assertEqual(self.call(self.rid, self.item)[0], 200)
        self.q["model_version"] = "v2"
        self.assertEqual(self.call()[1]["items"], [])
        self.assertEqual(self.call(self.rid, self.item)[0], 409)

    def test_validation(self):
        for bad in (dict(quality_label=1), dict(reviewer=" "), dict(note="a"*1001), dict(reviewed="yes")):
            self.assertEqual(self.call(self.rid, dict(self.item, **bad))[0], 422)
        self.assertEqual(self.call()[1]["items"], [])
