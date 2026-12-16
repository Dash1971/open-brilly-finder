#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Fit the Master 19 final classifier from the exact ordered training inputs."""

import argparse
import gzip
from pathlib import Path
import tempfile

from catboost import CatBoostClassifier
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
FROZEN = HERE.parent / "runtime/brilliant-master-v19/forest.cbm.gz"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New .cbm path outside the published weights")
    args = parser.parse_args()
    if args.output.exists() or args.output.suffix != ".cbm":
        parser.error("Supply a new file ending in .cbm")
    d = pd.read_csv(HERE / "features.csv.gz", dtype={"gid": str})
    reference = CatBoostClassifier().load_model(blob=gzip.decompress(FROZEN.read_bytes()))
    columns = ["gid", "ply", "group", "y", "mover_elo", "source"]
    if list(d.columns) != columns + reference.feature_names_ or d.shape != (12592, 429):
        raise ValueError("Unexpected training schema")
    if (
        d.duplicated(["gid", "ply"]).any()
        or not d.mover_elo.ge(2400).all()
        or not d.y.isin([0, 1]).all()
    ):
        raise ValueError("Invalid training example")
    for file, key in [("gallery.csv", "game"), ("unseen-games.csv", "game_id")]:
        test = pd.read_csv(HERE.parent / "validation" / file, dtype=str)
        if set(test[key]) & set(d.gid):
            raise ValueError(f"Training game found in {file}")
    x = d[reference.feature_names_].astype("float32")
    if not np.isfinite(x.to_numpy()).all():
        raise ValueError("Non-finite features")
    model = CatBoostClassifier(
        iterations=500,
        depth=6,
        learning_rate=0.075,
        l2_leaf_reg=3.5,
        random_seed=19,
        thread_count=3,
        verbose=False,
        allow_writing_files=False,
        border_count=64,
        random_strength=0.55,
        loss_function="Logloss",
    )
    model.fit(x, d.y)
    error = np.max(
        np.abs(model.predict_proba(x, thread_count=1) - reference.predict_proba(x, thread_count=1))
    )
    print(
        f"{len(x):,} rows, {d.y.sum():,} positives, {x.shape[1]} features, {model.tree_count_} trees. Maximum probability difference {error:.3g}"
    )
    if not error <= 1e-12:
        raise ValueError("Fit differs from the reference. Check the package versions and platform.")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "fitted.cbm"
        model.save_model(str(path))
        with args.output.open("xb") as dest:
            dest.write(path.read_bytes())


if __name__ == "__main__":
    main()
