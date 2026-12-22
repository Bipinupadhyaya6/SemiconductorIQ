"""Offline only. Run from repository root with python -m tools.phase38.benchmark."""
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import average_precision_score, auc, precision_recall_curve
from threadpoolctl import threadpool_limits

from machine_learning.secom_api import export, model


def folds(stamps):
    """Expanding training prefixes. Keep equal timestamps together."""
    times = pd.Index(stamps)
    if len(times) != 1096 or not times.is_monotonic_increasing or times.hasnans:
        raise ValueError("Expected 1096 chronologically ordered training timestamps")
    edges = [int(times.searchsorted(times[i])) for i in (496, 696, 896)] + [1096]
    for a, b in zip(edges, edges[1:]):
        if a < 1 or b - a < 40 or times[a-1] >= times[a]:
            raise ValueError("Invalid training window")
        yield a, b


def order(values, ids):
    values = np.asarray(values)
    if values.shape != (len(ids),) or not np.isfinite(values).all() or not pd.Index(ids).is_unique:
        raise ValueError("Expected finite scores and unique source IDs")
    return np.lexsort((np.asarray(ids), -values))


def metrics(y, values, ids):
    y = np.asarray(y)
    if y.shape != (len(ids),) or set(np.unique(y)) != {0, 1} or len(y) < 40:
        raise ValueError("Each evaluation window requires both classes and 40+ records")
    ranked = order(values, ids)
    precision, recall, _ = precision_recall_curve(y, values)
    failures = int(y.sum())
    result = dict(rows=len(y), failures=failures, ap=float(average_precision_score(y, values)),
                  pr_auc=float(auc(recall, precision)), budgets={})
    for k in (10, 23, 40):
        n = int(y[ranked[:k]].sum())
        result["budgets"][str(k)] = dict(found=n, missed=failures-n, precision=n/k,
                                         recall=n/failures, random_expected=k*failures/len(y))
    return result


def candidates(train, y, future):
    if set(np.unique(y)) != {0, 1} or not train.index.intersection(future.index).empty:
        raise ValueError("Invalid class balance or overlapping windows")
    cols = train.columns[(train.isna().mean() <= .5) & (train.nunique() > 1)]
    # Both tree implementations handle NaNs natively. No global imputation.
    a, b = train[cols], future[cols]
    weight = float(np.sqrt((len(y)-y.sum())/y.sum()))
    predictions = {}
    for suffix, w in (("plain", 1.), ("weighted", weight)):
        common = dict(n_estimators=100, learning_rate=.04, max_depth=3,
                      colsample_bytree=.65, reg_lambda=5., scale_pos_weight=w,
                      random_state=42, n_jobs=1)
        engines = {
            "XGB": xgb.XGBClassifier(**common, tree_method="hist", min_child_weight=2),
            "LGB": lgb.LGBMClassifier(**common, num_leaves=7, min_child_samples=20,
                                      deterministic=True, force_col_wise=True, verbosity=-1)
        }
        for name, estimator in engines.items():
            estimator.fit(a, y)
            predictions[name+"_"+suffix] = estimator.predict_proba(b)[:, 1]
        # Average ranks, preserving ties until final source-ID tie breaking.
        predictions["Blend_"+suffix] = sum(
            pd.Series(predictions[name+"_"+suffix]).rank(method="average").to_numpy()
            for name in engines) / 2
    return predictions


def choose(windows):
    def key(name):
        rows = [w["scores"][name] for w in windows]
        return (-sum(r["budgets"]["23"]["found"] for r in rows),
                -sum(r["ap"] for r in rows), name)
    return min(windows[0]["scores"], key=key)


def run():
    labels = export.read_source("secom_labels.data")
    (x, y), (v, z) = export.development_split(labels, export.read_source("secom.data"))
    stamps = pd.to_datetime([labels[i].split(maxsplit=1)[1].strip().strip('"') for i in x.index],
                            format="mixed", dayfirst=True)
    windows = []
    for a, b in folds(stamps):
        part = x.iloc[a:b]
        pred = candidates(x.iloc[:a], y[:a], part)
        windows.append(dict(train=a, end=b, scores={
            name: metrics(y[a:b], p, part.index) for name, p in pred.items()}))
    choice = choose(windows)
    print("Training folds selected", choice, flush=True)
    if len(v) != 235 or z.sum() != 17 or not x.index.intersection(v.index).empty:
        raise ValueError("Unexpected validation split")
    # Refit the reference in memory only. Never read or write production weights.
    ref = model.scores(model.fit(x, y), v)
    reference = export.results(v, z, ref)
    matches = tuple(reference[k] for k in ("classifier", "isolation", "shared", "unique_reviews")) == (2,3,1,40)
    if not matches:
        print("WARNING: refit differs from historical counts. No production improvement claim.")
    pred = {"RefitClassifier": ref[:,0], "RefitIsolation": ref[:,1], **candidates(x, y, v)}
    validation = {name: metrics(z, p, v.index) for name, p in pred.items()}
    print("Historical validation only. * = selected before validation")
    print("Strategy            @10 @23 @40    P@23    R@23      AP  PR-AUC")
    for name, row in validation.items():
        counts = row["budgets"]
        print(f"{('*' if name == choice else ' ')+name:19}",
              *(f"{counts[k]['found']:3}" for k in ("10","23","40")),
              f"{counts['23']['precision']:7.1%} {counts['23']['recall']:7.1%}",
              f"{row['ap']:7.4f} {row['pr_auc']:7.4f}")
    return dict(reference_counts_match=matches, refit=reference, selected=choice, folds=windows, validation=validation,
                versions=dict(**model.VERSIONS, lightgbm=lgb.__version__, xgboost=xgb.__version__),
                source_sha256=export.EXPECTED)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        report = run()
    path = Path(__file__).with_name("results.local.json")
    path.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print("Saved aggregate results to", path)
