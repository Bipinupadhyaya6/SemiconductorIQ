"""End-to-end checks for a running local monitoring server."""
import argparse
from urllib.request import urlopen

import numpy as np
from .check_batch import call, require, as_records
from .export import development


def main(port):
    status = call(port, "monitoring/validation")
    (train, _), (val, _) = development()
    d = status["drift"]
    # Independent reproduction from the Phase 4B notebook.
    span = (train.quantile(.75) - train.quantile(.25)).replace(0, np.nan)
    shift = (val.median() - train.median()) / span
    missing = 100 * (val.isna().mean() - train.isna().mean())
    check = (shift.abs() > 1) | (missing.abs() > 10)
    expected = set(shift.index[check])
    require((d["training_rows"], d["rows"], d["sensors"]) == (1096, 235, 590), "Bad time split or layout.")
    require((d["measurable"], d["shift_count"], d["missing_count"]) ==
            (int(shift.count()), int((shift.abs() > 1).sum()), int((missing.abs() > 10).sum())),
            "The drift counts differ from the notebook calculation.")
    require(expected == {r["sensor"] for r in d["flagged"]} and len(expected) == d["distinct_flagged"],
            "Flagged sensors differ.")
    for item in d["flagged"]:
        name = item["sensor"]
        np.testing.assert_allclose(item["missing_change_pp"], missing[name], atol=1e-10)
        if np.isfinite(shift[name]):
            np.testing.assert_allclose(item["shift_iqr"], shift[name], atol=1e-10)
        else:
            require(item["shift_iqr"] is None, "Unmeasurable sensor must have a null shift.")
    # Send only validation measurements, without outcomes, to the batch endpoint.
    records = as_records(val)
    result = call(port, "monitoring/batch", {"records": records})
    require(result["scope"] == "unlabeled_batch" and "validation_metrics" not in result,
            "Unlabeled batches must not include outcome metrics.")
    require(result["drift"] == d, "Batch drift differs from the saved report.")
    for changes in result["score_change_vs_validation"].values():
        np.testing.assert_allclose(list(changes.values()), 0, atol=1e-10)
    call(port, "monitoring/batch", {"records": records[:9]}, expected=422)
    call(port, "monitoring/batch", {"records": records[:9] + [dict(records[9], quality_label=1)]}, expected=422)
    with urlopen(f"http://127.0.0.1:{port}/monitor", timeout=15) as page:
        require(page.status == 200 and b"Sensor drift and model scores" in page.read(), "Dashboard unavailable.")
    print("PHASE 11 | Monitoring verified on 235 validation rows")
    print(f"Measurable {d['measurable']} | Median shifts {d['shift_count']} | Missing-rate changes {d['missing_count']}")
    print(f"More missing {d['missing_increased']} | Less missing {d['missing_decreased']} | Unique sensors {d['distinct_flagged']}")
    print("Score summaries matched. Two invalid requests rejected. No reserved rows scored.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8001)
    main(parser.parse_args().port)
