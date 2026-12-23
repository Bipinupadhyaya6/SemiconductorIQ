"""Offline comparison of human-review queues. Never writes a model."""
from itertools import combinations
import json
from pathlib import Path

import lightgbm
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.metrics import mutual_info_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from machine_learning.secom_api import export, model
from tools.phase38.benchmark import folds, metrics, order
from tools.phase39.features import predict

BUDGETS = ("10", "23", "40")
SEEDS = (42, 7, 19, 73, 101)
POLICIES = ("Merged", "ThreeWay", "RRF10", "RRF60")


def fit_prefix(train, target):
    """Mirror Phase 8 for smaller training windows with variable eligible counts."""
    cols = train.columns[(train.isna().mean() <= .50) & (train.nunique(dropna=True) > 1)]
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
                             random_state=42, n_jobs=1)
    with threadpool_limits(limits=1):
        clf.fit(model.compact(a, z, best), target)
        forest.fit(filled)
    return dict(eligible=cols.tolist(), best=best, imputer=imputer, scaler=scaler,
                classifier=clf, forest=forest, order=model.ORDER, version=model.VERSION)


def interleave(orders):
    """Visit equal ranks in strategy order, keeping only first occurrences."""
    return np.array(list(dict.fromkeys(i for group in zip(*orders, strict=True) for i in group)))


def strategies(ref, drift, ids):
    if ref.shape != (len(ids), 2):
        raise ValueError("Expected two reference columns")
    queues = [order(values, ids) for values in (ref[:,0], ref[:,1], drift)]
    result = dict(zip(("Classifier", "Isolation", "DriftScreen"), queues))
    result["Merged"] = interleave(queues[:2])
    result["ThreeWay"] = interleave(queues)
    ranks = np.argsort(np.stack(queues), axis=1) + 1
    for k in (10, 60):
        result[f"RRF{k}"] = order((1.0 / (k + ranks)).sum(axis=0), ids)
    return result


def evaluate(queues, y, ids):
    # Strict ranking scores evaluate the actual queue, including ID tie breaks.
    return {name: metrics(y, -np.argsort(idx), ids) for name,idx in queues.items()}


def choose_policy(windows):
    def key(name):
        rows = [w["scores"][name] for w in windows]
        hits = [-sum(r["budgets"][k]["found"] for r in rows) for k in ("23","10","40")]
        return (*hits, -sum(r["ap"] for r in rows), POLICIES.index(name))
    return min(POLICIES, key=key)


def stability(repeats, y):
    result = {}
    for name in repeats[0]:
        result[name] = {}
        for k in BUDGETS:
            sets = [set(q[name][:int(k)]) for q in repeats]
            similarities = [len(a & b)/len(a | b) for a,b in combinations(sets, 2)]
            hits = [int(y[list(s)].sum()) for s in sets]
            result[name][k] = dict(hits=hits, mean_jaccard=float(np.mean(similarities)),
                                   min_jaccard=min(similarities))
    return result


def run():
    labels = export.read_source("secom_labels.data")
    (x,y),(v,z) = export.development_split(labels, export.read_source("secom.data"))
    stamps = pd.to_datetime([labels[i].split(maxsplit=1)[1].strip().strip('"') for i in x.index],
                            format="mixed", dayfirst=True)
    windows = []
    for a,b in folds(stamps):
        train, future = x.iloc[:a], x.iloc[a:b]
        ref = model.scores(fit_prefix(train,y[:a]), future)
        drift, _ = predict(train,y[:a],future,only=("DriftScreen",))
        queues = strategies(ref, drift["DriftScreen"], future.index)
        windows.append(dict(train=a,end=b,scores=evaluate(queues,y[a:b],future.index)))
    selected = choose_policy(windows)
    print("Policy selected on training folds:", selected, flush=True)
    if len(v) != 235 or z.sum() != 17:
        raise ValueError("Unexpected validation window")
    ref = model.scores(model.fit(x,y), v)
    np.testing.assert_allclose(model.scores(fit_prefix(x,y), v), ref, rtol=1e-9, atol=1e-10)
    counts = export.results(v,z,ref)
    fields = ("classifier","isolation","shared","unique_reviews")
    if tuple(counts[f] for f in fields) != (2,3,1,40):
        raise ValueError(f"Historical baseline mismatch: {counts}. Check ML versions.")
    repeats = []
    for seed in SEEDS:
        drift, _ = predict(x,y,v,seed=seed,only=("DriftScreen",))
        repeats.append(strategies(ref, drift["DriftScreen"], v.index))
    valid = evaluate(repeats[0],z,v.index)
    stable = stability(repeats,z)
    print("Strategy       Fold@23  @10 @23 @40   P@23   R@23     AP  J@23  Hits@23 by seed")
    for name,r in valid.items():
        c = r["budgets"]
        fold_hits = "/".join(str(w["scores"][name]["budgets"]["23"]["found"]) for w in windows)
        s = stable[name]["23"]
        print(f"{('*' if name == selected else ' ')+name:15}{fold_hits:8}",
              *(f"{c[k]['found']:3}" for k in BUDGETS),
              f"{c['23']['precision']:6.1%} {c['23']['recall']:6.1%} {r['ap']:.4f}",
              f"{s['mean_jaccard']:.3f}", s["hits"])
    print("Historical validation only. No deployment.")
    return dict(selected=selected, folds=windows, validation=valid, seeds=SEEDS, stability=stable,
                versions=dict(**model.VERSIONS, lightgbm=lightgbm.__version__),
                source_sha256=export.EXPECTED)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        report = run()
    Path(__file__).with_name("results.local.json").write_text(
        json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
