"""Exercise the assembled FastAPI service with temporary synthetic fixtures only."""
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request

import numpy as np
import pandas as pd
import uvicorn

from . import api, drift, explanations, export, model, monitoring
from .check_batch import as_records


class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Fit the real preprocessing and models on deterministic, generated data.
        rng = np.random.default_rng(12)
        x = rng.normal(size=(331, 590))
        x[:, 444:] = 0.0
        x[::5, 1] = np.nan
        x[96:, 0] += 4
        frame = pd.DataFrame(x, columns=model.COLUMNS)
        train, val = frame.iloc[:96], frame.iloc[96:]
        target = (x[:96, 0] > .6).astype(int)
        y_val = (np.arange(len(val)) % 14 == 0).astype(int)
        bundle = model.fit(train, target)
        cls.expected = model.scores(bundle, val)
        cls.records = as_records(val.iloc[:20])
        cls.tmp = cls.enterClassContext(TemporaryDirectory())
        folder = Path(cls.tmp)
        metrics = export.results(val, y_val, cls.expected)
        selected = [bundle["eligible"][i] for i in bundle["best"]]
        export.save_verified(bundle, val, cls.expected, metrics, selected, folder)
        _, meta = model.load_local(folder)
        ref = drift.reference(train)
        saved = dict(schema=1, reference=ref, bundle_sha256=meta["bundle_sha256"],
                     validation=dict(model_version=model.VERSION, sensor_order_sha256=model.ORDER,
                                     drift=drift.changes(ref, val), validation_metrics=metrics,
                                     score_summary=drift.score_profile(cls.expected)))
        cache = folder / "fixture.json"
        cache.write_text(json.dumps(saved, allow_nan=False), encoding="utf-8")
        # Never use developer bundles, cached validation reports or raw files.
        api.models.cache_clear()
        cls.addClassCleanup(api.models.cache_clear)
        cls.enterClassContext(patch.object(api, "load_local", lambda: model.load_local(folder)))
        cls.enterClassContext(patch.object(monitoring, "CACHE", cache))
        cls.enterClassContext(patch.object(explanations, "REPORT", folder / "absent.json"))
        cls.enterClassContext(patch.object(explanations, "QUEUES", folder / "absent-queues.json"))

        sock = socket.socket()
        cls.addClassCleanup(sock.close)
        sock.bind(("127.0.0.1", 0))
        cls.url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        cls.http = build_opener(ProxyHandler({}))
        config = uvicorn.Config(monitoring.app, log_level="error", access_log=False,
                                loop="asyncio", http="h11", ws="none")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 5)
        cls.addClassCleanup(setattr, server, "should_exit", True)
        deadline = time.monotonic() + 20
        while not server.started:
            if not thread.is_alive() or time.monotonic() >= deadline:
                raise RuntimeError("Temporary test server failed to start.")
            time.sleep(.02)

    def call(self, path, payload=None, expected=200):
        data = None if payload is None else json.dumps(payload, allow_nan=False).encode()
        req = Request(self.url + path, data=data, headers={"Content-Type": "application/json"})
        try:
            response = self.http.open(req, timeout=20)
        except HTTPError as exc:
            response = exc
        with response:
            self.assertEqual(response.status, expected, path)
            content = response.read().decode()
            return json.loads(content) if "application/json" in response.headers["Content-Type"] else content

    def test_service_contract(self):
        self.assertEqual(self.call("/health"), {"status": "ok"})
        schema = self.call("/openapi.json")
        for method, route in [
            ("get", "/health"), ("get", "/api/v1/model/status"),
            ("post", "/api/v1/predict"), ("post", "/api/v1/review/batch"),
            ("get", "/api/v1/explanations"), ("get", "/api/v1/explanations/{record_id}"),
            ("get", "/api/v1/monitoring/validation"), ("post", "/api/v1/monitoring/batch")
        ]:
            self.assertIn(method, schema["paths"][route])
        status = self.call("/api/v1/model/status")
        self.assertEqual(status["sensor_count"], 590)
        self.assertEqual(status["sensor_order_sha256"], model.ORDER)
        self.assertTrue(status["review_only"])

    def test_reloaded_predictions_match(self):
        record = self.records[4]  # row 100 contains a missing reading
        result = self.call("/api/v1/predict", record)
        self.assertEqual(result["record_id"], record["record_id"])
        self.assertEqual(result["missing_sensors"], 1)
        self.assertTrue(result["review_only"])
        self.assertNotIn("predicted_label", result)
        np.testing.assert_allclose([result["failure_score"], result["anomaly_score"]],
                                   self.expected[4], atol=1e-10, rtol=1e-9)

    def test_reject_bad_inputs(self):
        for values in ([1]*589, [1]*591, [None]*590, [True]*590, ["2"]*590, [None]*444+[1]*146):
            self.call("/api/v1/predict", {"features": values}, 422)
        self.call("/api/v1/predict", dict(self.records[0], quality_label=1), 422)

    def test_review_budget_and_order(self):
        out = self.call("/api/v1/review/batch", {"records": self.records[::-1]})
        self.assertEqual(out["reviews_per_model"], 2)
        for col, name in enumerate(("classifier", "isolation_forest")):
            idx = np.argsort(-self.expected[:20, col], kind="stable")[:2]
            self.assertEqual([v["record_id"] for v in out[name]], [self.records[i]["record_id"] for i in idx])
        self.assertEqual(out["unique_reviews"] + out["shared_reviews"], 4)

    def test_monitoring_and_no_inferred_labels(self):
        saved = self.call("/api/v1/monitoring/validation")
        self.assertEqual(saved["drift"]["rows"], 235)
        self.assertIn("sensor_000", [x["sensor"] for x in saved["drift"]["flagged"]])
        data = self.call("/api/v1/monitoring/batch", {"records": self.records})
        self.assertEqual(data["scope"], "unlabeled_batch")
        self.assertNotIn("validation_metrics", data)
        self.assertEqual(data["drift"]["rows"], 20)
        self.assertIn("Sensor drift", self.call("/monitor"))

    def test_missing_reference_is_unavailable(self):
        with patch.object(monitoring, "CACHE", Path(self.tmp) / "missing.json"):
            self.call("/api/v1/monitoring/validation", expected=503)
        self.assertEqual(self.call("/health")["status"], "ok")

    def test_missing_explanations_and_invalid_id(self):
        self.assertIn("SemiconductorIQ", self.call("/review"))
        with self.assertLogs(explanations.logger, level="WARNING"):
            self.call("/api/v1/explanations", expected=503)
        self.call("/api/v1/explanations/bad-id", expected=422)


if __name__ == "__main__":
    unittest.main()
