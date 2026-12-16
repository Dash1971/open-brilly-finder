# SPDX-License-Identifier: AGPL-3.0-only
"""Rebuild the Master 19 training table from saved evidence and compare every cell."""

import argparse
import csv
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd

STUDY = Path(__file__).resolve().parents[2] / "studies/master-19"
sys.path.insert(0, str(STUDY / "runtime/brilliant-master-v19"))
from context19 import context


def records(folder, pattern):
    for path in sorted(folder.glob(pattern)):
        with path.open() as f:
            for line in f:
                yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("restored", type=Path)
    parser.add_argument("--out", type=Path, help="Optional new .csv.gz file")
    args = parser.parse_args()
    work = args.restored / "work"
    data = work / "nineteen"
    excluded = set(json.loads((data / "excluded.json").read_text()))
    ratings = {}
    with (work / "expanded/search-input.csv").open() as f:
        for r in csv.DictReader(f):
            if r["role"] == "training":
                ratings[r["game_id"], int(r["ply"])] = (
                    int(float(r["mover_elo"])),
                    "review" if r["chesscom_review_class"] else "gallery",
                )
    for player in json.loads((data / "split.json").read_text())["dev"]:
        for gid, _, elo, _, _ in json.loads(
            (work / "large/gallery" / (player + ".json")).read_text()
        ):
            ratings[gid] = (elo, "gallery")
    with (data / "inventory.csv").open() as f:
        labels = {
            (r["gid"], int(r["ply"])): int(r["y"])
            for r in csv.DictReader(f)
            if r["subset"] == "dev"
        }
    meta, features = [], []
    for group, pattern in [("archive", "archive*.jsonl"), ("dev", "evidence*.jsonl")]:
        past = {}
        for gid, i, x, target, *_ in records(data, pattern):
            key = gid, i
            if group == "dev" and key not in labels:
                continue
            if key in past:
                raise ValueError(key)
            # The previous move by this player contributes context only when it qualified.
            z = context(x, past.get((gid, i - 2)))
            past[key] = x
            if gid in excluded:
                continue
            label = labels[key] if group == "dev" else int(target)
            meta.append((gid, i, group, label, *ratings[gid if group == "dev" else key]))
            features.append({**x, **z})
    m = pd.DataFrame(meta, columns=["gid", "ply", "group", "y", "mover_elo", "source"])
    x = pd.DataFrame(features, dtype="float32").drop(columns=["c_safe_value", "c_safe_concession"])
    ref = pd.read_csv(STUDY / "training/features.csv.gz", dtype={"gid": str})
    pd.testing.assert_frame_equal(m, ref.iloc[:, :6], check_exact=True)
    pd.testing.assert_frame_equal(x, ref.iloc[:, 6:].astype(np.float32), check_exact=True)
    print("Matched all metadata and", *x.shape, "training feature matrix")
    if args.out:
        pd.concat([m, x], axis=1).to_csv(
            args.out, mode="x", index=False, compression={"method": "gzip", "mtime": 0}
        )


if __name__ == "__main__":
    main()
