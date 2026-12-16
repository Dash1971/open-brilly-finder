# SPDX-License-Identifier: AGPL-3.0-only
"""Rebuild Mute Exchange v8 from the ordered public candidate table alone."""

from pathlib import Path
import argparse, hashlib, json, math, os

os.environ["OMP_NUM_THREADS"] = "2"
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import precision_recall_curve
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parents[1] / "studies/brilliant-exchange-2026-11-22"


def wc(cp):
    return 100.0 / (1 + math.exp(-0.00368208 * cp))


def fit(x, y):
    return HistGradientBoostingClassifier(
        max_iter=400,
        learning_rate=0.05,
        max_leaf_nodes=31,
        min_samples_leaf=20,
        l2_regularization=1.0,
        random_state=0,
    ).fit(x, y)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Optional new file for the rebuilt JSON")
    args = parser.parse_args()
    if sklearn.__version__ != "1.9.0":
        raise ValueError("Use scikit-learn 1.9.0")
    data = pd.read_csv(ROOT / "data/candidates.csv.gz", low_memory=False, dtype={"game_id": str})
    t = data[data.role == "training"]
    X = t.iloc[:, 12:].astype(float).copy()
    y = t.training_label.to_numpy(dtype=int)
    if X.shape != (33037, 91) or y.sum() != 7806:
        raise ValueError("Unexpected training data")
    # Invert the original six-significant-digit export using discrete counts and cp scores.
    X["wc_best"] = X[["best_cp", "played_cp"]].max(axis=1).map(wc)
    X["wc_played"] = X.played_cp.map(wc)
    X["wc_alt"] = X.alt_cp.map(wc).where(X.alt_cp != -9999, 0)
    X["wc_gain_vs_alt"] = X.wc_played - X.wc_alt
    X["wc_loss"] = X.wc_best - X.wc_played
    n = X.n_legal - 1
    X["alt_safe_frac"] = (X.alt_safe_frac * n).round() / n.clip(lower=1)
    for col in ("wc_best", "wc_played", "wc_alt", "wc_gain_vs_alt", "wc_loss", "alt_safe_frac"):
        if not (X[col].map(lambda x: float("%g" % x)) == t[col]).all():
            raise ValueError(col)
    x = X.to_numpy()
    oof = np.zeros(len(y))
    for train, test in GroupKFold(5).split(x, y, t.game_id.to_numpy()):
        oof[test] = fit(x[train], y[train]).predict_proba(x[test])[:, 1]
    prec, rec, thresholds = precision_recall_curve(y, oof)
    ok = prec[:-1] >= 0.953
    cutoff = float(thresholds[np.argmax(rec[:-1] * ok)])
    model = fit(x, y)
    fields = dict(
        f="feature_idx", t="num_threshold", l="left", r="right", v="value", leaf="is_leaf"
    )
    trees = [
        {
            k: p.nodes[v].astype(float if k in ("t", "v") else int).tolist()
            for k, v in fields.items()
        }
        for (p,) in model._predictors
    ]
    result = dict(
        name="mute-brilliant-v8",
        trained="2026-11-22",
        learner="sklearn HistGradientBoostingClassifier 400x31",
        evidence="Stockfish 18, fixed 200k-node searches capped at depth 12",
        features=list(X.columns),
        baseline=float(model._baseline_prediction.ravel()[0]),
        cutoff=cutoff,
        trees=trees,
    )
    blob = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
    print(len(y), "rows", len(trees), "trees", cutoff, hashlib.sha256(blob).hexdigest())
    if blob != (ROOT / "model/mute-exchange-model.json").read_bytes():
        raise ValueError("Model bytes differ")
    if args.out:
        with args.out.open("xb") as dest:
            dest.write(blob)


if __name__ == "__main__":
    main()
