"""Phase 11. Build a local reference from development data, never from the holdout."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from .model import COLUMNS, LOCAL, ORDER, VERSION, load_local, scores
from .export import development, results

CACHE = LOCAL / "monitoring_v1.json"
NAMES = ("classifier", "isolation_forest")


def numbers(series):
    return [float(v) if np.isfinite(v) else None for v in series]


def reference(train):
    if train.empty or not train.columns.is_unique:
        raise ValueError("Expected training rows and distinct sensor names.")
    iqr = train.quantile(.75) - train.quantile(.25)
    return dict(columns=list(train.columns), rows=len(train), median=numbers(train.median()),
                iqr=numbers(iqr), missing=train.isna().sum().astype(int).tolist())


def changes(ref, batch):
    """Apply the two descriptive Phase 4B thresholds before imputation."""
    if list(batch.columns) != ref["columns"] or batch.empty:
        raise ValueError("Batch columns or row count invalid.")
    base = np.array(ref["median"], dtype=float)
    iqr = np.array(ref["iqr"], dtype=float)
    med = batch.median().to_numpy(dtype=float)
    usable = np.isfinite(med) & np.isfinite(base) & (iqr > 0)
    delta = np.full(len(base), np.nan)
    np.divide(med - base, iqr, out=delta, where=usable)
    n, m = ref["rows"], len(batch)
    old_missing = np.asarray(ref["missing"], dtype=np.int64)
    new_missing = batch.isna().sum().to_numpy(dtype=np.int64)
    # Integer comparison avoids false alarms at exactly 10 percentage points.
    diff = new_missing * n - old_missing * m
    pp = 100.0 * diff / (n * m)
    missing_flag = np.abs(diff) * 10 > n*m
    shift_flag = np.abs(delta) > 1.0
    details = []
    for j in np.flatnonzero(missing_flag | shift_flag):
        details.append(dict(sensor=ref["columns"][j],
            shift_iqr=float(delta[j]) if usable[j] else None,
            training_missing_pct=float(100*old_missing[j]/n),
            current_missing_pct=float(100*new_missing[j]/m),
            missing_change_pp=float(pp[j]), shift_flag=bool(shift_flag[j]),
            missing_flag=bool(missing_flag[j])))
    return dict(training_rows=n, rows=m, sensors=len(base), measurable=int(usable.sum()),
                shift_count=int(shift_flag.sum()), missing_count=int(missing_flag.sum()),
                missing_increased=int((missing_flag & (diff > 0)).sum()),
                missing_decreased=int((missing_flag & (diff < 0)).sum()),
                distinct_flagged=len(details), flagged=details)


def score_profile(values):
    if len(values) == 0 or values.shape[1] != 2 or not np.isfinite(values).all():
        raise ValueError("Expected two finite score columns.")
    return {name: dict(median=float(np.median(values[:, j])),
                       p90=float(np.quantile(values[:, j], .90)),
                       maximum=float(np.max(values[:, j]))) for j, name in enumerate(NAMES)}


def build():
    bundle, manifest = load_local()
    (train, _), (val, y) = development()
    if list(train.columns) != COLUMNS or (len(train), len(val)) != (1096, 235):
        raise ValueError("Check the source schema and dates.")
    ref = reference(train)
    values = scores(bundle, val)
    metrics = results(val, y, values)
    for key, value in metrics.items():
        if not np.isclose(value, manifest["validation"][key], rtol=0, atol=1e-8):
            raise ValueError(f"Validation differs from the Phase 8 export for {key}.")
    data = dict(scope="historical_validation", model_version=VERSION, sensor_order_sha256=ORDER,
                drift=changes(ref, val), score_summary=score_profile(values), validation_metrics=metrics)
    payload = dict(schema=1, bundle_sha256=manifest["bundle_sha256"], reference=ref, validation=data)
    with TemporaryDirectory(dir=LOCAL) as temp:
        dest = Path(temp) / CACHE.name
        dest.write_text(json.dumps(payload, allow_nan=False, indent=2), encoding="utf-8")
        dest.replace(CACHE)
    drift = data["drift"]
    print("Phase 11 | Reference built from 1096 training rows. Validation rows scored: 235.")
    print("Measurable", drift["measurable"], "| Median shifts", drift["shift_count"],
          "| Missing-rate changes", drift["missing_count"])
    print("Saved", CACHE)
    print("No model refitted. No reserved records scored.")


if __name__ == "__main__":
    build()
