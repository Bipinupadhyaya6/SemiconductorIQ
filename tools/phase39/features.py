"""Offline SECOM feature ablations. Run with python -m tools.phase39.features."""
from itertools import combinations
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import mutual_info_score
from threadpoolctl import threadpool_limits

from machine_learning.secom_api import export, model
from tools.phase38.benchmark import choose, folds, metrics


def drift(before, after):
    """Compare time windows using the earlier IQR. Never impute for drift."""
    if not before.columns.equals(after.columns) or before.empty or after.empty:
        raise ValueError("Expected aligned nonempty windows")
    quant = before.quantile([.25, .5, .75])
    width = quant.loc[.75] - quant.loc[.25]
    shift = (after.median() - quant.loc[.5]) / width.where(width > 0)
    missing = 100 * (after.isna().mean() - before.isna().mean())
    moved = shift.abs() > 1
    changed = missing.abs() >= 10
    flagged = moved | changed
    return dict(median_count=int(moved.sum()), missing_count=int(changed.sum()),
                unmeasurable=int(shift.isna().sum()), flagged=before.columns[flagged].tolist())


def fit_features(train, y):
    if len(train) != len(y) or set(np.unique(y)) != {0, 1} or not train.columns.is_unique:
        raise ValueError("Expected both classes, aligned rows and distinct sensors")
    missing = train.isna().mean()
    cols = train.columns[(missing <= .5) & (train.nunique() > 1)]
    if len(cols) < 8:
        raise ValueError("Too few eligible sensors")
    a = train[cols]
    cut = len(a) // 2
    past = drift(a.iloc[:cut], a.iloc[cut:])
    stable = cols[~cols.isin(past["flagged"])]
    if not len(stable):
        raise ValueError("No sensors passed the drift screen")
    raw = a.to_numpy(dtype=float)
    edges = np.nanquantile(raw, [.25, .5, .75], axis=0)
    codes = (raw[None] > edges[:, None, :]).sum(axis=0)
    codes[np.isnan(raw)] = 4
    mi = [mutual_info_score(y, c) for c in codes.T]
    top = cols[np.argsort(-np.asarray(mi), kind="stable")[:8]]
    return dict(cols=cols, stable=stable, top=top, center=train[top].mean(),
                scale=train[top].std(ddof=0), internal=past,
                indicators=train.columns[(missing > 0) & (missing < 1)])


def transform(frame, config):
    raw = frame[config["cols"]]
    mask = frame[config["indicators"]].isna().astype("int8").add_prefix("absent_")
    mask["missing_fraction"] = frame.isna().mean(axis=1)
    z = ((frame[config["top"]] - config["center"]) / config["scale"]).clip(-5, 5)
    pairs = pd.DataFrame({f"prod_{i}_{j}": z[i]*z[j] for i, j in combinations(z.columns, 2)},
                         index=frame.index)
    return {"Raw": raw, "Missing": pd.concat([raw, mask], axis=1),
            "Products": pd.concat([raw, pairs], axis=1),
            "DriftScreen": frame[config["stable"]],
            "Combined": pd.concat([raw, mask, pairs], axis=1)}


def predict(train, y, future, seed=42, only=None):
    if (not train.index.is_unique or not future.index.is_unique or
            len(train.index.intersection(future.index)) or not train.columns.equals(future.columns)):
        raise ValueError("Expected disjoint rows and matching schemas")
    config = fit_features(train, y)
    a, b = transform(train, config), transform(future, config)
    scores = {}
    for name, features in a.items():
        if only is not None and name not in only:
            continue
        # Keep Phase 38 weighted LightGBM fixed across feature sets.
        clf = lgb.LGBMClassifier(n_estimators=100, learning_rate=.04, max_depth=3,
                                 colsample_bytree=.65, reg_lambda=5., random_state=seed,
                                 scale_pos_weight=float(np.sqrt((len(y)-y.sum())/y.sum())),
                                 n_jobs=1, num_leaves=7, min_child_samples=20,
                                 deterministic=True, force_col_wise=True, verbosity=-1)
        clf.fit(features, y)
        scores[name] = clf.predict_proba(b[name])[:, 1]
    # Forward drift is diagnostic only, computed after all predictions.
    details = dict(inputs={k: len(v.columns) for k,v in a.items()}, top=config["top"].tolist(),
                   internal=config["internal"], forward=drift(a["Raw"], b["Raw"]))
    return scores, details


def stability(windows):
    sets = [set(w["features"]["top"]) for w in windows]
    return dict(always_selected=sorted(set.intersection(*sets)),
                pairwise_jaccard=[len(a & b)/len(a | b) for a,b in combinations(sets, 2)])


def run():
    labels = export.read_source("secom_labels.data")
    (x,y),(v,z) = export.development_split(labels, export.read_source("secom.data"))
    stamps = pd.to_datetime([labels[i].split(maxsplit=1)[1].strip().strip('"') for i in x.index],
                            format="mixed", dayfirst=True)
    windows = []
    for a,b in folds(stamps):
        future = x.iloc[a:b]
        pred, details = predict(x.iloc[:a], y[:a], future)
        scores = {k: metrics(y[a:b], p, future.index) for k,p in pred.items()}
        windows.append(dict(train=a, end=b, features=details, scores=scores))
    choice = choose(windows)
    stable = stability(windows)
    print("Training selection:", choice, "| Common top sensors:", stable["always_selected"], flush=True)
    if len(v) != 235 or z.sum() != 17:
        raise ValueError("Unexpected validation split")
    pred, details = predict(x, y, v)
    valid = {k: metrics(z,p,v.index) for k,p in pred.items()}
    print("Strategy      Fold hits@23  Valid @10 @23 @40   P@23   R@23     AP  PR-AUC")
    for name, row in valid.items():
        counts = row["budgets"]
        hits = "/".join(str(w["scores"][name]["budgets"]["23"]["found"]) for w in windows)
        print(f"{('*' if name == choice else ' ')+name:14}{hits:14}",
              *(f"{counts[k]['found']:3}" for k in ("10","23","40")),
              f"{counts['23']['precision']:6.1%} {counts['23']['recall']:6.1%}",
              f"{row['ap']:.4f} {row['pr_auc']:.4f}")
    print("Forward drift flags on eligible sensors:", len(details["forward"]["flagged"]))
    print("Historical validation only. No production changes.")
    return dict(selected=choice, stability=stable, windows=windows, validation=valid,
                features=details, source_sha256=export.EXPECTED,
                versions=dict(**model.VERSIONS, lightgbm=lgb.__version__))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        report = run()
    Path(__file__).with_name("results.local.json").write_text(
        json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
