"""Optional post-hoc sensitivity check. Never used for feature selection."""
import json
from pathlib import Path

from threadpoolctl import threadpool_limits

from .features import export, metrics, predict


def run():
    (x,y),(v,z) = export.development()
    if len(v) != 235 or z.sum() != 17:
        raise ValueError("Unexpected validation split")
    rows = []
    for seed in (7, 19, 42, 73, 101):
        pred, _ = predict(x,y,v,seed=seed,only=("Raw","DriftScreen"))
        counts = {name:metrics(z,p,v.index)["budgets"] for name,p in pred.items()}
        rows.append(dict(seed=seed, budgets=counts))
        print(seed, {k:[t[n]["found"] for n in ("10","23","40")] for k,t in counts.items()}, flush=True)
    return rows


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        rows = run()
    Path(__file__).with_name("sensitivity.local.json").write_text(
        json.dumps(rows, indent=2, allow_nan=False)+"\n", encoding="utf-8")
