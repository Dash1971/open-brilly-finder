# SPDX-License-Identifier: AGPL-3.0-only
"""Recreate the 848-case and 3,724-case full-fit models using archived feature windows."""

from pathlib import Path
import json, hashlib, math
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "archive/research/brilliants-improvement-2026-11-03/learning-v5"


# Weighted Gini kernel from learning-v5/forest-diagnostic/fit.py.
class Tree:
    """Existing cart.py weighted-Gini kernel; fixed forest/minleaf modifications."""

    def __init__(self, X, y, ids, w, names, groups, rng):
        self.X, self.y, self.ids, self.w, self.names, self.groups, self.rng = (
            X,
            y,
            ids,
            w,
            names,
            groups,
            rng,
        )

    def leaf(self, ix):
        positive = self.y[ix]
        return {
            "kind": "leaf",
            "bootstrap_window_rows": len(ix),
            "distinct_moves": len(np.unique(self.ids[ix])),
            "distinct_groups": len(np.unique(self.groups[ix])),
            "raw_positive_windows": int(positive.sum()),
            "raw_negative_windows": int((~positive).sum()),
            "raw_p": float(positive.mean()),
            "weighted_positive": float(self.w[ix][positive].sum()),
            "weighted_negative": float(self.w[ix][~positive].sum()),
        }

    @staticmethod
    def impurity(p, n):
        return 2 * p * n / (p + n)

    def fit(self, ix, depth=0):
        leaf = self.leaf(ix)
        parent = self.impurity(leaf["weighted_positive"], leaf["weighted_negative"])
        if depth >= 6 or leaf["distinct_moves"] < 16 or parent == 0:
            return leaf
        best = None
        bestgain = 1e-12
        for feature in self.rng.choice(
            self.X.shape[1], size=math.isqrt(self.X.shape[1]), replace=False
        ):
            values = self.X[ix, feature]
            order = np.argsort(np.nan_to_num(values, nan=-np.inf), kind="stable")
            indices = ix[order]
            v = values[order]
            n = len(indices)
            if n < 16:
                continue
            p = np.cumsum(self.w[indices] * self.y[indices])
            neg = np.cumsum(self.w[indices] * (~self.y[indices]))
            lp = p[:-1]
            ln = neg[:-1]
            rp = p[-1] - lp
            rn = neg[-1] - ln
            ids = self.ids[indices]
            _, first = np.unique(ids, return_index=True)
            _, reverse = np.unique(ids[::-1], return_index=True)
            last = n - 1 - reverse
            marks = np.zeros(n, dtype=int)
            marks[first] = 1
            leftcases = np.cumsum(marks)[:-1]
            marks[:] = 0
            marks[last] = 1
            rightcases = np.cumsum(marks[::-1])[::-1][1:]
            usable = (
                np.isfinite(v[:-1])
                & np.isfinite(v[1:])
                & (v[:-1] < v[1:])
                & (leftcases >= 8)
                & (rightcases >= 8)
            )
            if not usable.any():
                continue
            gains = parent - (self.impurity(lp, ln) + self.impurity(rp, rn))
            gains[~usable] = -np.inf
            j = int(np.argmax(gains))
            gain = float(gains[j])
            if gain > bestgain:
                bestgain = gain
                best = (
                    int(feature),
                    float(v[j] + (v[j + 1] - v[j]) / 2),
                    indices[: j + 1],
                    indices[j + 1 :],
                )
        if best is None:
            return leaf
        f, threshold, left, right = best
        return {
            "kind": "split",
            "feature": self.names[f],
            "feature_index": f,
            "threshold": threshold,
            "missing_goes": "left",
            "weighted_gini_gain": bestgain,
            "support": leaf,
            "left": self.fit(left, depth + 1),
            "right": self.fit(right, depth + 1),
        }


def refit(original):
    path = (
        OLD / "features.json"
        if original
        else ROOT / "studies/brilliant-training-2026-11-03/data/training.json"
    )
    data = json.loads(path.read_bytes())
    cases = data["cases"]
    windows = (
        data["window_rows"]
        if original
        else [c["windows"][w] for c in cases for w in ["current", "previous"]]
    )
    base = data["predictors"]
    names = base + [n + "__missing" for n in base]
    x = np.array(
        [
            [float(r["features"][n]) if r["features"][n] is not None else np.nan for n in base]
            + [float(r["features"][n] is None) for n in base]
            for r in windows
        ]
    )
    y = np.repeat(np.array([c["truth"] for c in cases], dtype=bool), 2)
    ids = np.repeat(np.arange(len(cases)), 2)
    eligible = np.array([r["eligible"] for r in windows], dtype=bool)
    group_order = sorted({c["group"] for c in cases})
    index = {g: i for i, g in enumerate(group_order)}
    groups = np.repeat(np.array([index[c["group"]] for c in cases]), 2)
    counts = np.bincount(ids[eligible], minlength=len(cases))
    weights = np.where(y, 1.0, 5.0) / np.maximum(1, counts[ids])
    train = np.flatnonzero(eligible)
    trees = []
    for number in range(64):
        rng = np.random.default_rng(np.random.SeedSequence([20261103, 5, number]))
        draws = rng.choice(np.arange(len(group_order)), size=len(group_order), replace=True)
        mult = np.bincount(draws, minlength=len(group_order))
        ix = np.repeat(train, mult[groups[train]])
        trees.append(Tree(x, y, ids, weights, names, groups, rng).fit(ix))
    model = {}
    if original:
        model["protocol_sha256"] = hashlib.sha256(
            (OLD / "forest-diagnostic/PROTOCOL.json").read_bytes()
        ).hexdigest()
    model.update(features=names, trees=trees)
    blob = (json.dumps(model, indent=2, allow_nan=False) + "\n").encode()
    expected = ROOT / (
        "studies/brilliant-moves/reference/v5/native/noSweatBrilliantForestModel.json"
        if original
        else "studies/brilliant-standard-learners-2026-11-04/selected-model.json"
    )
    print(len(cases), "cases", len(trees), "trees", hashlib.sha256(blob).hexdigest(), flush=True)
    if blob != expected.read_bytes():
        raise ValueError("Model differs from " + str(expected))


if __name__ == "__main__":
    refit(True)
    refit(False)
