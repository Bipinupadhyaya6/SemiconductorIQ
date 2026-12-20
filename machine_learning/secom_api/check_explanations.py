"""Verify the Phase 10 API against the Phase 6 JSON and Phase 9 saved queues."""
import argparse
import json
import math
from urllib.request import urlopen

from .check_batch import call
from .explanations import REPORT, QUEUES, validate


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def main(port):
    report = json.loads(REPORT.read_text(encoding="utf-8-sig"))
    queues = json.loads(QUEUES.read_text(encoding="utf-8-sig"))
    expected, details = validate(report, queues)
    index = call(port, "explanations")
    require(index == expected.model_dump(), "The server and local reports differ.")
    for case in index["cases"]:
        rid = case["record_id"]
        response = call(port, f"explanations/{rid}")
        require(response == details[rid].model_dump(), f"Unexpected response for {rid}.")
        for name in ("classifier", "isolation_forest"):
            e = response[name]
            total = e["background_score"] + e["remaining_contribution"] + sum(
                t["contribution"] for t in e["top_inputs"])
            require(math.isclose(total, e["score"], abs_tol=1e-7), f"Score mismatch for {rid}.")
        print(rid, "|", case["reviewed_by"], "| ranks", case["classifier_rank"], case["isolation_rank"])
    call(port, "explanations/secom-999999", expected=404)
    call(port, "explanations/invalid-id", expected=422)
    with urlopen(f"http://127.0.0.1:{port}/review", timeout=10) as res:
        require(res.status == 200 and b"SemiconductorIQ" in res.read(), "Viewer unavailable.")
    print("PHASE 10 | Four saved cases verified. Eight model scores reconstructed.")
    print("Unknown ID 404 | Invalid ID 422 | Viewer 200")
    print("No models fitted or scored. Open", f"http://127.0.0.1:{port}/review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8001)
    main(parser.parse_args().port)
