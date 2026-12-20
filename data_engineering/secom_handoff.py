"""Check the shared HTTP service using the exact validation records from Phase 8."""
import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from machine_learning.secom_api.check_batch import as_records, call, require, verify
from machine_learning.secom_api.export import development
from machine_learning.secom_api.model import COLUMNS, LOCAL, ORDER, load_local, scores


def checked_csv(path, original):
    """Accept only one validation-only CSV matching the canonical, pre-imputation data."""
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        header = next(csv.reader(stream), [])
    require(len(set(header)) == len(header), "Duplicate CSV columns.")
    require({"record_id", *COLUMNS}.issubset(header), "Expected record_id and all 590 named sensors.")
    extra = set(header) - {"record_id", "quality_label", "timestamp", *COLUMNS}
    require(not extra, f"Unexpected CSV columns: {sorted(extra)}")
    frame = pd.read_csv(path, encoding="utf-8-sig", usecols=["record_id", *COLUMNS], float_precision="round_trip")
    ids = [f"secom-{i+1:06d}" for i in original.index]
    require(len(frame) == len(ids) and set(frame["record_id"]) == set(ids),
            "Expected exactly the validation IDs, once each. Exclude training and test rows.")
    x = frame.set_index("record_id").loc[ids, COLUMNS].astype(float)
    require(np.allclose(x.to_numpy(), original.to_numpy(), rtol=1e-12, atol=1e-12, equal_nan=True),
            "Validation readings or missing positions differ. Supply the original pre-imputation values.")
    x.index = original.index
    return x


def run(port=8013, csv_file=None):
    status = call(port, "team/status")
    active = call(port, "model/status")
    require(active["sensor_count"] == 590 and active["sensor_order_sha256"] == status["sensor_order_sha256"] == ORDER,
            "Inconsistent sensor schema.")
    bundle, meta = load_local()
    _, (frame, y) = development()
    require(len(frame) == 235 and int(y.sum()) == 17, "Unexpected validation period.")
    source = "Phase 8 validation split"
    if csv_file:
        frame = checked_csv(csv_file, frame)
        source = "validation CSV"
    rows = as_records(frame)
    response = call(port, "review/batch", {"records": rows})
    summary = verify(response, frame, y, rows, scores(bundle, frame), meta["validation"])
    report = call(port, "monitoring/validation")
    require(report["drift"]["rows"] == 235 and all(report["validation_metrics"][k] == v
            for k, v in summary.items()), "Monitoring reference differs.")
    require(call(port, "explanations")["unique_reviews"] == summary["unique_reviews"],
            "Explanation reference differs.")
    payload = dict(queues=response, source=source, bundle_sha256=meta["bundle_sha256"],
                   sensor_order_sha256=ORDER)
    with TemporaryDirectory(dir=LOCAL) as temp:
        path = Path(temp) / "team_review.json"
        path.write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
        path.replace(LOCAL / path.name)
    readback = call(port, "team/validation")
    require(readback["queues"] == response and readback["source"] == source, "Shared result readback failed.")
    print("PHASE 13 |", "Shared backend" if status["shared"] else "Demo backend only", status["backend"])
    print("Input:", source, "| Verified", len(rows), "validation rows and both ranked lists")
    print("Unique reviews", summary["unique_reviews"], "| Failures found", summary["failures"]-summary["missed_by_both"])
    print("Monitoring and explanation counts matched. No test rows scored.")
    print("Next: open the React team page.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8013)
    parser.add_argument("--csv", type=Path, help="Amit's validation-only CSV in the Phase 13 schema")
    args = parser.parse_args()
    run(args.port, args.csv)
