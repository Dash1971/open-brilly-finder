#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Re-score production and Master 19 from the same games and verify the published counts."""

import argparse
import csv
import gzip
import hashlib
import json
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import chess.pgn
from catboost import CatBoostClassifier

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "validation"
sys.path.insert(0, str(ROOT / "runtime/brilliant-master-v19"))
import master19
from firstpass import FirstPass
from master18 import controls, history, search
from score import probability


def check(ok, message):
    if not ok:
        raise ValueError(message)


def records(file):
    with (DATA / file).open() as f:
        return list(csv.DictReader(f))


def verify():
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        check(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name)
    for weight in json.loads((DATA / "weights.json").read_text()):
        data = (ROOT / "runtime" / weight["asset"]).read_bytes()
        check(
            hashlib.sha256(gzip.decompress(data)).hexdigest() == weight["decoded_sha256"],
            weight["asset"],
        )
    for name in ["gallery", "unseen"]:
        rows = records(name + ".csv")
        n = len(rows)
        check(n == len({(r["game"], r["ply"]) for r in rows}), name + " duplicates")
        check(n == (1073 if name == "gallery" else 55), name + " denominator")
        for col in ["production", "master19"]:
            selected = [r for r in rows if r[col] == "1"]
            if name == "gallery":
                print(col, len(selected), "of", n, "gallery moves", f"{len(selected) / n:.1%}")
                for k in ["direct", "indirect", "continuing", "outside"]:
                    print(
                        " ",
                        k,
                        sum(r["kind"] == k for r in selected),
                        "of",
                        sum(r["kind"] == k for r in rows),
                    )
            else:
                hits = sum(int(r["chesscom"]) for r in selected)
                print(
                    col,
                    hits,
                    "hits and",
                    len(selected) - hits,
                    "false positives in the independent sample",
                )


class Replay:
    """Exact UCI requests within one game. Missing evidence fails closed."""

    def __init__(self):
        self.games = json.loads(gzip.decompress((DATA / "engine-results.json.gz").read_bytes()))

    def get(self, engine, *args):
        return self.current[json.dumps([engine, args], separators=(",", ":"))]

    def depth(self, engine, board, color):
        lines, depth = self.get(
            "fast", board.root().fen(), [m.uci() for m in board.move_stack], color
        )
        return [tuple(line) for line in lines], depth

    def native(self, fen, multipv=1, searchmoves=None, nodes=200000):
        rows = self.get("deep", fen, multipv, searchmoves, nodes)
        return {int(k): v for k, v in rows.items()}

    def install(self, stack):
        stack.enter_context(patch.object(controls, "search", self.depth))
        stack.enter_context(patch.object(search.SF, "__init__", return_value=None))
        stack.enter_context(patch.object(search.SF, "search", self.native))
        stack.enter_context(patch("chess.engine.SimpleEngine.popen_uci"))


def gallery_replay(forest, policy):
    """Replay final scoring with the original supporting verdict and saved features."""
    import numpy as np
    import pandas as pd

    df = pd.read_csv(DATA / "gallery-features.csv.gz", dtype={"gid": str})
    check(list(df.columns[3:-2]) == forest.feature_names_, "Gallery feature order")
    x = df[forest.feature_names_].astype("float32")
    p = forest.predict_proba(x, thread_count=1)[:, 1]
    check(len(p) == 2214 and np.max(np.abs(p - df.p)) <= 1e-12, "Gallery score mismatch")
    hits = set()
    for row, score in zip(df.itertuples(), p):
        choice = master19.verdicts(score, policy, dict(net=row.net, e_alt=row.e_alt))
        check(choice[row.prior_award] == row.new, f"Gallery decision {row.gid} {row.ply}")
        if row.new:
            hits.add((row.gid, row.ply))
    labels = records("gallery.csv")
    for row in labels:
        key = (row["game"], int(row["ply"]))
        check(int(row["master19"]) == int(key in hits), f"Gallery label mismatch {key}")
    print("Verified all 2,214 gallery candidate scores and all 1,073 labeled decisions")


def evaluate(args):
    gallery = args.sample == "gallery"
    prod_file = ROOT.parent / "brilliant-exchange-2026-11-22/model/mute-exchange-model.json"
    check(
        hashlib.sha256(prod_file.read_bytes()).hexdigest()
        == "992a792a646b11e612486c4fe26796fc38ee47f395f2220b00d26db65ba1e27d",
        "Production asset mismatch",
    )
    production = json.loads(prod_file.read_text())
    forest, policy = master19.load()
    if args.model:
        forest = CatBoostClassifier().load_model(str(args.model))
    if not gallery:
        gallery_replay(forest, policy)
    labels = {
        (r["game"], int(r["ply"])): r for r in records("gallery.csv" if gallery else "unseen.csv")
    }
    scores = {(r["game"].split("/")[-1], int(r["ply"])): r for r in records("unseen-scores.csv")}
    seen = set()
    games = set()
    total = 0
    runner = FirstPass()
    original = controls.v6ref.v6_features

    def paired(*params):
        x = original(*params)
        value = probability(production, [float(x[k]) for k in production["features"]])
        calls.append(int(value >= production["cutoff"]))
        return x

    with ExitStack() as stack:
        replay = None
        if not args.live and not gallery:
            replay = Replay()
            replay.install(stack)
        search.init()
        if replay:
            stack.callback(delattr, search, "engine")
        else:
            stack.callback(search.shutdown)
        stack.callback(runner.quit)
        stream = stack.enter_context(
            gzip.open(DATA / "gallery.pgn.gz", "rt") if gallery else (DATA / "unseen.pgn").open()
        )
        while game := chess.pgn.read_game(stream):
            gid = game.headers["Link"].split("/")[-1]
            check(gid not in games and not game.errors, gid)
            games.add(gid)
            if replay:
                replay.current = replay.games[gid]
            side = game.headers["StudySide"] if gallery else "both"
            calls = []
            with search.engine.game_cache():
                # Run the full supporting pass to also score every production candidate.
                with patch.object(controls.v6ref, "v6_features", paired):
                    earlier = runner.evaluate(game, side)
                predictions = list(master19.candidates(game, forest, policy, side, earlier))
            new = {i: y for i, u, s, p, y in predictions}
            if not gallery:
                for i, u, s, p, y in predictions:
                    expected = scores.pop((gid, i))
                    check(
                        expected["uci"] == u
                        and abs(float(expected["score"]) - p) <= 1e-12
                        and int(expected["brilliant"]) == y,
                        f"Score mismatch {gid} {i}",
                    )
            board = game.board()
            for i, move in enumerate(game.mainline_moves(), 1):
                mover = "white" if board.turn else "black"
                board.push(move)
                if side not in ("both", mover):
                    continue
                check(int(game.headers[mover.title() + "Elo"]) >= 2400, gid)
                total += 1
                old = calls.pop(0) if history.offers(board) else 0
                actual = (old, new.get(i, 0))
                key = (gid, i)
                if key in labels:
                    seen.add(key)
                    target = tuple(int(labels[key][k]) for k in ("production", "master19"))
                    check(actual == target, f"{key} {actual} != {target}")
                elif not gallery:
                    check(not any(actual), f"Unexpected award {key}")
            check(not calls, gid + " candidate count")
    check(seen == labels.keys(), "Missing labeled moves")
    check(len(games) == (941 if gallery else 150), "Missing games")
    if not gallery:
        check(not scores and total == 12823, "Unseen score coverage")
    print("Verified both classifiers on", len(games), "games and", total, "eligible-side plies")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sample",
        choices=("unseen", "gallery", "counts"),
        default="unseen",
        help="Gallery uses live engines. Counts reads the saved decisions only.",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Replace the independent sample engine cache with live searches.",
    )
    parser.add_argument("--model", type=Path, help="Use a locally retrained final classifier.")
    args = parser.parse_args()
    verify()
    if args.sample != "counts":
        evaluate(args)
