"""Send only validation measurements to localhost. Keep outcomes on the client."""
import argparse
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from .export import development
from .model import LOCAL, ORDER, VERSION, load_local, scores


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def call(port, path, payload=None, expected=200):
    url = f"http://127.0.0.1:{port}/api/v1/{path}"
    data = None if payload is None else json.dumps(payload, allow_nan=False).encode()
    req = Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=60) as response:
            code, result = response.status, json.load(response)
    except HTTPError as exc:
        code, result = exc.code, None
    require(code == expected, f"{path} returned HTTP {code}, expected {expected}. "
                              "Check the server module, port and local export.")
    return result


def as_records(frame):
    return [dict(record_id=f"secom-{int(idx)+1:06d}",
                 features=[None if pd.isna(x) else float(x) for x in row])
            for idx, row in zip(frame.index, frame.to_numpy())]


def verify(response, frame, y, rows, offline, reference):
    n, k = len(frame), len(frame)//10
    require(response["review_only"] is True and response["model_version"] == VERSION
            and response["records"] == n and response["reviews_per_model"] == k,
            "Model version, scope or review budget mismatch.")
    selected = []
    for col, field in enumerate(["classifier", "isolation_forest"]):
        indices = np.lexsort((frame.index.to_numpy(), -offline[:, col]))[:k]
        queue = response[field]
        require([e["record_id"] for e in queue] == [rows[i]["record_id"] for i in indices],
                f"{field} queue differs from the local model ranking.")
        require([e["rank"] for e in queue] == list(range(1, k+1)), "Unexpected ranks.")
        for i, item in zip(indices, queue):
            np.testing.assert_allclose([item["failure_score"], item["anomaly_score"]],
                                       offline[i], rtol=1e-9, atol=1e-10)
            require(item["missing_sensors"] == rows[i]["features"].count(None), "Missing count differs.")
        selected.append(set(indices.tolist()))
    a, b = selected
    shared = {rows[i]["record_id"] for i in a & b}
    require(all(e["in_both"] == (e["record_id"] in shared)
                for e in response["classifier"] + response["isolation_forest"]), "Incorrect overlap flags.")
    require(response["shared_reviews"] == len(shared) and response["unique_reviews"] == len(a | b),
            "Incorrect combined workload.")
    failures = set(np.flatnonzero(y).tolist())
    summary = dict(reviewed_each=k, failures=len(failures), classifier=len(a & failures),
                   isolation=len(b & failures), shared=len(a & b & failures),
                   missed_by_both=len(failures - (a | b)), unique_reviews=len(a | b))
    require(all(reference[name] == value for name, value in summary.items()),
            "The API results differ from the Phase 8 validation manifest.")
    return summary


def main(port):
    status = call(port, "model/status")
    require(status["sensor_order_sha256"] == ORDER and status["sensor_count"] == 590,
            "Unexpected API sensor layout.")
    bundle, meta = load_local()
    _, (frame, y) = development()
    require(len(frame) == 235 and int(y.sum()) == 17, "Unexpected validation period.")
    rows = as_records(frame)
    response = call(port, "review/batch", {"records": rows})
    summary = verify(response, frame, y, rows, scores(bundle, frame), meta["validation"])
    # Repeated input vectors force a complete tie. The lowest source ID wins.
    small = rows[:10]
    ties = [dict(r, features=small[0]["features"]) for r in reversed(small)]
    result = call(port, "review/batch", {"records": ties})
    winner = min(r["record_id"] for r in ties)
    require(all(result[name][0]["record_id"] == winner for name in ("classifier", "isolation_forest")),
            "Source row tie-break failed.")
    for bad in [small[:9], small[:-1]+[small[0]],
                small[:-1]+[dict(small[-1], quality_label=1)],
                small[:-1]+[dict(small[-1], features=[1.0]*591)]]:
        call(port, "review/batch", {"records": bad}, expected=422)

    # Keep validation examples in the Phase 8 Git-ignored directory.
    for name, obj in [("batch_example.json", {"records": small}), ("batch_queues.json", response)]:
        (LOCAL/name).write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf-8")
    print("PHASE 9 | Batch API verified on 235 validation records")
    print(f"Classifier {summary['classifier']}/17 | Isolation Forest {summary['isolation']}/17 "
          f"| {summary['reviewed_each']} reviews per model")
    print(f"Shared reviews {response['shared_reviews']} | Unique reviews {summary['unique_reviews']} "
          f"| Shared failures {summary['shared']} | Missed by both {summary['missed_by_both']}")
    print("Tie-break passed. Four invalid batches rejected. No reserved records scored.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8001)
    main(parser.parse_args().port)
