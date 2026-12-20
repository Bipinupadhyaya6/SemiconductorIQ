"""Verify the running Phase 16 service without touching the reserved period."""
import json
import math
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request

HERE = Path(__file__).resolve().parent
LOCAL = HERE.parents[1] / "machine_learning/secom_api/local"
BASE = "http://127.0.0.1:8016"
from urllib.request import HTTPCookieProcessor
CLIENT = build_opener(ProxyHandler({}), HTTPCookieProcessor())


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def call(path, body=None, expected=200):
    content = None if body is None else json.dumps(body, allow_nan=False).encode()
    req = Request(BASE + path, data=content, headers={"X-SIQ-Request":"1", "Content-Type": "application/json"})
    try:
        with CLIENT.open(req, timeout=25) as response:
            require(response.status == expected, f"Unexpected response at {path}")
            if path.startswith("/console/"):
                return response.read()
            return json.load(response)
    except HTTPError as exc:
        if exc.code != expected:
            raise RuntimeError(f"{path} returned {exc.code}. {exc.read(300).decode(errors='replace')}") from exc


def validate(batch, monitor, index, strict=True):
    q, m, d = batch["queues"], batch["metrics"], monitor["drift"]
    a, b = ({row["record_id"] for row in q[k]} for k in ("classifier", "isolation_forest"))
    cases = {case["record_id"] for case in index["cases"]}
    require(batch["scope"] == "historical_validation" and q["review_only"] is True, "Wrong review scope")
    require(q["records"] == d["rows"] == 235 and d["sensors"] == 590, "Wrong SECOM schema")
    require(len(a) == len(b) == q["reviews_per_model"] == 23, "Wrong review budget")
    require(len(a & b) == q["shared_reviews"] and len(a | b) == q["unique_reviews"] == m["unique_reviews"],
            "Inconsistent review lists")
    require(cases <= a | b and len(cases) == len(index["cases"]) == m["failures"] - m["missed_by_both"],
            "Inconsistent investigation cases")
    if strict:
        observed = (len(a | b), len(a & b), m["classifier"], m["isolation"], m["failures"],
                    m["missed_by_both"], len(cases), d["distinct_flagged"])
        require(observed == (40, 6, 2, 3, 17, 13, 4, 44), f"Unexpected historical results {observed}")
    return cases


def verify(strict=True):
    from getpass import getpass
    call("/api/v1/auth/login", {"username": input("Admin username: "), "password": getpass("Password: ")})
    try:
        verify_authenticated(strict)
    finally:
        call("/api/v1/auth/logout", {})


def verify_authenticated(strict=True):
    for path in ("", "client.js", "console.js", "style.css", "processor.webp"):
        require(len(call("/console/" + path)) > 100, "Empty asset " + path)
    call("/health")
    api = "/api/v1/"
    model = call(api + "model/status")
    team = call(api + "team/status")
    batch = call(api + "team/validation")
    monitor = call(api + "monitoring/validation")
    index = call(api + "investigations")
    require(model["sensor_count"] == 590 and model["model_version"] == team["model_version"] ==
            batch["queues"]["model_version"] == monitor["model_version"], "Model version mismatch")
    require(model["sensor_order_sha256"] == team["sensor_order_sha256"] == monitor["sensor_order_sha256"],
            "Sensor mismatch")
    cases = validate(batch, monitor, index, strict)
    for rid in sorted(cases):
        report = call(api + "investigations", {"record_id": rid, "use_ai": False})
        require(report["record_id"] == rid and report["human_review_required"] is True and
                report["root_cause"] is None and len(report["models"]) == 2, "Invalid case " + rid)
    call(api + "investigations", {"record_id": "bad-id"}, 422)
    call(api + "investigations", {"record_id": "secom-999999"}, 404)
    if model.get("reports_only"):
        require(model["ready"] is False, "Reports mode must have inference disabled")
        call(api + "predict", {}, 404)
        print("Reports only | No predictions available")
    else:
        require(model["ready"] is True, "Model not ready")
        journal = call(api + "reviews")
        require(len(journal["records"]) == batch["queues"]["unique_reviews"], "Review database not ready")
        example = json.loads((LOCAL / "example.json").read_text(encoding="utf-8"))
        expected = json.loads((LOCAL / "expected.json").read_text(encoding="utf-8"))
        predicted = call(api + "predict", example)
        require(predicted["record_id"] == example["record_id"] and predicted["review_only"] is True,
                "Unexpected prediction response")
        for field in ("failure_score", "anomaly_score"):
            require(math.isclose(predicted[field], expected[field], abs_tol=1e-10, rel_tol=1e-9),
                    "Score mismatch for " + field)
        call(api + "predict", {"features": [1] * 589}, 422)
        print("Full API | Both saved validation example scores reproduced")
    print(f"PHASE 16 | Verified 235 records, {batch['queues']['unique_reviews']} distinct reviews, "
          f"{len(cases)} cases and {monitor['drift']['distinct_flagged']} sensor alerts")
    print(BASE + "/console/")
