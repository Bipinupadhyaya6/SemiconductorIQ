"""Run from the repository root with python -m machine_learning.secom_api.export."""
import json
import os
from hashlib import sha256
from tempfile import TemporaryDirectory
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from .model import ROOT, LOCAL, COLUMNS, ORDER, VERSION, VERSIONS, fit, scores, load_local

EXPECTED = {
    "secom.data": "20f0e7ee434f7dcbae0eea9ffff009a2b57f42d6b0dc9a5bd4f00782c0a3374c",
    "secom_labels.data": "126884cf453705c9e61a903fe906f0665a3b45ce3639e621edc5c93c89627e03",
}


def read_source(name, root=None):
    content = ((root or ROOT) / "data/raw/secom" / name).read_bytes()
    if sha256(content).hexdigest() != EXPECTED[name]:
        raise ValueError(f"Unexpected {name} hash. Restore the original Phase 6 files.")
    return content.decode("utf-8-sig").splitlines()


def development():
    labels = read_source("secom_labels.data")
    rows = read_source("secom.data")
    return development_split(labels, rows)


def development_split(labels, rows):
    stamps = pd.Series([s.strip().split(maxsplit=1)[1].strip('"') for s in labels])
    t = pd.to_datetime(stamps, format="%d/%m/%Y %H:%M:%S", errors="coerce")
    t = t.fillna(pd.to_datetime(stamps, format="%d/%m/%Y %H:%M", errors="coerce"))
    if len(t) != 1567 or t.isna().any() or len(rows) != 1567:
        raise ValueError("Unexpected source rows or timestamps.")
    t = t.sort_values(kind="stable")
    first, last = pd.Timestamp("2008-09-26 03:12:00"), pd.Timestamp("2008-10-05 19:45:00")
    train = t[t < first].index
    val = t[(t >= first) & (t < last)].index
    if (len(train), len(val), int((t >= last).sum())) != (1096, 235, 236):
        raise ValueError("Unexpected SECOM time windows.")

    def subset(ids):
        if not ids.is_unique or (t.loc[ids] >= last).any():
            raise ValueError("Only development rows may be parsed.")
        x = np.asarray([rows[i].split() for i in ids], dtype=float)
        y = np.array([int(labels[i].split()[0]) for i in ids])
        if x.shape != (len(ids), 590) or np.isinf(x).any() or not np.isin(y, [-1, 1]).all():
            raise ValueError("Invalid development rows.")
        return pd.DataFrame(x, index=ids, columns=COLUMNS), (y == 1).astype(int)

    return subset(train), subset(val)


def results(frame, y, values):
    def queue(col):
        # Ties use the ascending original source row.
        order = np.lexsort((frame.index.to_numpy(), -values[:, col]))
        return set(order[:len(frame)//10].tolist())
    a, b = queue(0), queue(1)
    failed = set(np.flatnonzero(y).tolist())
    return dict(reviewed_each=len(a), failures=len(failed), classifier=len(a & failed),
                isolation=len(b & failed), shared=len(a & b & failed),
                missed_by_both=len(failed - (a | b)), unique_reviews=len(a | b),
                classifier_ap=float(average_precision_score(y, values[:, 0])),
                isolation_ap=float(average_precision_score(y, values[:, 1])))


def check_reference(summary, selected):
    folder = ROOT / "machine_learning/evaluation"
    report = json.loads((folder / "secom_phase5_validation.json").read_text(encoding="utf-8"))
    explanations = json.loads((folder / "secom_phase6_explanations.json").read_text(encoding="utf-8"))
    if (report["input_sha256"] != EXPECTED or explanations["input_hashes"] != EXPECTED
            or report["sensor_order_sha256"] != ORDER or explanations["sensor_order"] != ORDER
            or explanations["classifier_inputs"][:40] != selected):
        raise ValueError("Saved features or data differ from the Phase 5/6 reports.")
    baseline = dict(reviewed_each=23, failures=17, classifier=2, isolation=3, shared=1,
                    missed_by_both=13, unique_reviews=explanations["unique_reviews"])
    if any(summary[k] != v for k, v in baseline.items()):
        raise ValueError(f"Validation counts differ from previous reports: {summary}")
    for name, key in [("classifier", "classifier_ap"), ("isolation_forest", "isolation_ap")]:
        if abs(summary[key] - report["validation"][name]["average_precision"]) > 0.000051:
            raise ValueError(f"{name} validation AP changed. Check the Phase 6 environment.")


def save_verified(bundle, val, before, summary, selected, directory):
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as stage:
        temp = Path(stage)
        artifact = temp / "models.joblib"
        joblib.dump(bundle, artifact, compress=3)
        meta = dict(version=VERSION, software=VERSIONS, input_sha256=EXPECTED,
                    sensor_order_sha256=ORDER, sensor_count=len(COLUMNS),
                    bundle_sha256=sha256(artifact.read_bytes()).hexdigest(),
                    training_rows=1096, validation_rows=len(val), excluded_rows=236,
                    selected=selected, validation=summary, purpose="experimental review only")
        def write(name, data):
            (temp / name).write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf-8")
        write("manifest.json", meta)
        restored, _ = load_local(temp)
        after = scores(restored, val)
        np.testing.assert_allclose(after, before, rtol=0, atol=1e-12)
        # A single validation example for a local round-trip check. Exclude labels.
        row = val.iloc[0]
        features = [None if pd.isna(x) else float(x) for x in row]
        write("example.json", {"record_id": f"secom-{int(row.name)+1:06d}", "features": features})
        write("expected.json", dict(failure_score=float(before[0, 0]), anomaly_score=float(before[0, 1])))
        for name in ("models.joblib", "example.json", "expected.json", "manifest.json"):
            os.replace(temp / name, directory / name)


def main():
    print("Phase 8 |", VERSIONS)
    (train, y_train), (val, y_val) = development()
    bundle = fit(train, y_train)
    selected = [bundle["eligible"][i] for i in bundle["best"]]
    before = scores(bundle, val)
    summary = results(val, y_val, before)
    check_reference(summary, selected)
    save_verified(bundle, val, before, summary, selected, LOCAL)
    print("Validation", summary)
    print("PHASE 8 | Export verified. Reloaded scores match on 235 validation rows.")
    print("Trained on 1096 rows. No reserved rows fitted or scored.")
    print("Local files", LOCAL)


if __name__ == "__main__":
    main()
