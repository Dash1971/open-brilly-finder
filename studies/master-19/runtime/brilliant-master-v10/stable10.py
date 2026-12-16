#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Review completed PGNs with the original classifier and a fixed-depth initial search."""

import argparse
import csv
import json
import sys
from pathlib import Path

import chess.engine
import chess.pgn
from recommend import gate
from review10 import V7, candidates, search


class FixedDepth:
    """Forward the same board and search parameters, removing the time cap."""

    def __init__(self, engine):
        self.engine = engine

    def analyse(self, board, limit, **kwargs):
        if limit.depth != 12:
            raise ValueError("Expected a depth-12 first pass")
        return self.engine.analyse(board, chess.engine.Limit(depth=limit.depth), **kwargs)


def main(recommended=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("pgn", type=Path)
    parser.add_argument("--fast", type=Path, default=V7 / "sf19/sf19")
    side = parser.add_mutually_exclusive_group()
    side.add_argument("--side", choices=["both", "white", "black"], default="both")
    side.add_argument(
        "--manifest",
        type=Path,
        help="Optional CSV with game_id, account, color and rating for the side to review",
    )
    args = parser.parse_args()
    model = json.loads(args.model.read_text())
    experts = json.loads(args.model.with_name("continuation-model.json").read_text())
    targets = {}
    if args.manifest:
        with args.manifest.open() as f:
            for r in csv.DictReader(f):
                if r["game_id"] in targets:
                    raise ValueError("Duplicate game in manifest")
                targets[r["game_id"]] = r
    allowed = (
        json.loads(Path(__file__).with_name("approved-rules.json").read_text()) if recommended else None
    )
    writer = csv.DictWriter(
        sys.stdout,
        [
            "game_id",
            "game",
            "player",
            "ply",
            "move",
            "uci",
            "depth_before",
            "depth_after",
            "verified",
            "score",
            "base_brilliant",
            "brilliant",
            "reason",
        ],
    )
    writer.writeheader()
    try:
        with (
            chess.engine.SimpleEngine.popen_uci(str(args.fast.resolve())) as engine,
            args.pgn.open(encoding="utf-8-sig") as f,
        ):
            fixed = FixedDepth(engine)
            while g := chess.pgn.read_game(f):
                gid = g.headers.get("Link", "").split("/")[-1]
                who = args.side
                if args.manifest:
                    r = targets.pop(gid)
                    color = r["color"]
                    if g.headers[color] != r["account"] or int(g.headers[color + "Elo"]) != int(
                        r["rating"]
                    ):
                        raise ValueError("Manifest disagrees with PGN")
                    who = color.lower()
                for result in candidates(g, fixed, model, experts, who):
                    if allowed is not None:
                        result = gate(result, allowed)
                    writer.writerow({"game_id": gid, **result})
                sys.stdout.flush()
        if targets:
            raise ValueError("Games missing from PGN")
    finally:
        if hasattr(search, "engine"):
            search.engine.cmd("quit")
            search.engine.p.wait(timeout=5)
            del search.engine
