"""Frozen Phase 4C and 5 transforms. No training at import time."""
from hashlib import sha256
import io
import json
from pathlib import Path
import platform

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.metrics import mutual_info_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[2]
LOCAL = Path(__file__).resolve().parent / "local"
COLUMNS = [f"sensor_{i:03d}" for i in range(590)]
ORDER = sha256(",".join(COLUMNS).encode()).hexdigest()
VERSION = "secom-review-v1"
VERSIONS = dict(python=platform.python_version(), numpy=np.__version__,
                pandas=pd.__version__, sklearn=sklearn.__version__, joblib=joblib.__version__)


def compact(frame, z, best):
    absolute = np.abs(z)
    return np.column_stack([z[:, best], frame.isna().mean(axis=1).to_numpy(),
                            absolute.mean(axis=1), absolute.max(axis=1),
                            (absolute > 3).mean(axis=1)])


def fit(train, target):
    cols = train.columns[(train.isna().mean() <= .50) & (train.nunique(dropna=True) > 1)]
    if len(cols) != 444:
        raise ValueError("Expected 444 eligible sensors. Check the training split.")
    a = train[cols]
    imputer, scaler = SimpleImputer(strategy="median"), StandardScaler()
    filled = imputer.fit_transform(a)
    z = scaler.fit_transform(filled)
    raw = a.to_numpy()
    edges = np.nanquantile(raw, [.25, .5, .75], axis=0)
    coded = (raw[None, :, :] > edges[:, None, :]).sum(axis=0)
    coded[np.isnan(raw)] = 4
    mi = np.array([mutual_info_score(target, v) for v in coded.T])
    best = np.argsort(-mi, kind="stable")[:40]
    clf = HistGradientBoostingClassifier(max_iter=90, learning_rate=.05, max_leaf_nodes=7,
                                        min_samples_leaf=15, l2_regularization=2,
                                        early_stopping=False, random_state=42)
    forest = IsolationForest(n_estimators=300, max_samples="auto", contamination="auto",
                             random_state=42, n_jobs=2)
    with threadpool_limits(limits=1):
        clf.fit(compact(a, z, best), target)
        forest.fit(filled)
    return dict(eligible=cols.tolist(), best=best, imputer=imputer, scaler=scaler,
                classifier=clf, forest=forest, order=ORDER, version=VERSION)


def scores(bundle, frame):
    if list(frame.columns) != COLUMNS:
        raise ValueError("Unexpected sensor order.")
    a = frame[bundle["eligible"]]
    if a.isna().all(axis=1).any():
        raise ValueError("Provide at least one observed eligible sensor.")
    filled = bundle["imputer"].transform(a)
    z = bundle["scaler"].transform(filled)
    with threadpool_limits(limits=1):
        p = bundle["classifier"].predict_proba(compact(a, z, bundle["best"]))[:, 1]
        anomaly = -bundle["forest"].score_samples(filled)
    result = np.column_stack((p, anomaly))
    if not np.isfinite(result).all():
        raise ValueError("Invalid score.")
    return result


def load_local(directory=LOCAL):
    # Load only locally generated files. The digest detects accidental changes.
    meta = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if meta["version"] != VERSION or meta["sensor_order_sha256"] != ORDER or meta["software"] != VERSIONS:
        raise ValueError("Model version, sensor order or Python environment differs. Re-export locally.")
    content = (directory / "models.joblib").read_bytes()
    if sha256(content).hexdigest() != meta["bundle_sha256"]:
        raise ValueError("Model digest mismatch. Re-export locally.")
    bundle = joblib.load(io.BytesIO(content))
    if bundle["version"] != VERSION or bundle["order"] != ORDER:
        raise ValueError("Model metadata mismatch.")
    return bundle, meta
