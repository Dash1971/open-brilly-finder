# SPDX-License-Identifier: AGPL-3.0-only
"""Refit the selected r009 forest directly from the published Mute Selective archives."""

import argparse, hashlib, io, json, os, tarfile
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import sklearn
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[1] / "studies/brilliant-selective-2026-11-06"
PREFIX = "research/brilliant-forest-auto-2026-11-06/"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Optional new file for the rebuilt JSON")
    args = parser.parse_args()
    index = json.loads((ROOT / "SOURCE-MANIFEST.json").read_text())
    files = {row["source"]: row for row in index["files"]}

    def read(name):
        row = files[PREFIX + name]
        with tarfile.open(ROOT / row["archive"]) as arc:
            blob = arc.extractfile(row["member"]).read()
        if hashlib.sha256(blob).hexdigest() != row["published_sha256"]:
            raise ValueError(name)
        return blob

    manifest = json.loads(read("MANIFEST.json"))
    if sklearn.__version__ != manifest["versions"]["sklearn"]:
        raise ValueError("Use scikit-learn 1.7.2")
    config = next(r for r in manifest["recipes"] if r["id"] == "r009")
    names = json.loads(read("CASES.json"))["features"]
    with np.load(io.BytesIO(read("DATA.npz")), allow_pickle=False) as d:
        X, truth, eligible, cg = [d[k] for k in ["X", "truth", "eligible", "groups"]]
    X32 = np.nan_to_num(X, nan=-1e9).astype(np.float32)
    y = np.repeat(truth, 2)
    ids = np.repeat(np.arange(len(truth)), 2)
    wg = np.repeat(cg, 2)
    counts = np.bincount(ids[eligible], minlength=len(truth))
    weights = np.where(y, 1.0, config["cost"]) / np.maximum(1, counts[ids])
    groups = np.unique(cg)

    def tree(number):
        # Fold 3 means the complete fit in the original fit_worker.py.
        def random(stream):
            return np.random.default_rng(np.random.SeedSequence([20261106, 31, 3, number, stream]))

        draw = random(0).choice(groups, size=round(len(groups) * config["fraction"]), replace=True)
        mult = np.bincount(draw, minlength=int(cg.max()) + 1)
        ix = np.flatnonzero(eligible & (mult[wg] > 0))
        est = DecisionTreeClassifier(
            criterion=config["criterion"],
            splitter=config["splitter"],
            max_depth=config["depth"],
            max_features=config["mtry"],
            min_samples_leaf=config["row_min"],
            min_samples_split=2,
            max_leaf_nodes=config["max_leaves"],
            random_state=int(random(1).integers(0, 2**31 - 1)),
        )
        est.fit(X32[ix], y[ix], sample_weight=weights[ix] * mult[wg[ix]])
        t = est.tree_

        def distinct(r):
            return len(np.unique(ids[r]))

        def build(n, r):
            if t.children_left[n] >= 0:
                f = int(t.feature[n])
                threshold = float(t.threshold[n])
                z = X[r, f]
                mask = np.isnan(z) | (z <= threshold)
                a, b = r[mask], r[~mask]
                if min(distinct(a), distinct(b)) >= config["minleaf"]:
                    return dict(
                        kind="split",
                        feature_index=f,
                        threshold=threshold,
                        left=build(t.children_left[n], a),
                        right=build(t.children_right[n], b),
                    )
            w = mult[wg[r]]
            return dict(
                kind="leaf", raw_p=float(np.dot(w, y[r]) / w.sum()), distinct_moves=distinct(r)
            )

        return build(0, ix)

    result = dict(features=names, trees=[tree(i) for i in range(128)])
    blob = (json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n").encode()
    print(len(truth), "cases", len(result["trees"]), "trees", hashlib.sha256(blob).hexdigest())
    if blob != read("models/r009/fullfit.json"):
        raise ValueError("Rebuilt forest differs")
    if args.out:
        with args.out.open("xb") as dest:
            dest.write(blob)


if __name__ == "__main__":
    main()
