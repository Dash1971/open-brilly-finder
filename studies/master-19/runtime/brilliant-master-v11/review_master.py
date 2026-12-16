#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Recommended master detector for completed PGNs. Exclude captures from new lasting offers."""

import argparse
import csv
import json
import sys
from pathlib import Path

import chess.engine
import chess.pgn
from master11 import HERE, V7, FixedDepth, candidates, search
from pack import unpack


def recommended(award, reason, is_capture):
    return (False, "base") if reason == "lasting" and is_capture else (award, reason)


def review(game, fast, model, experts, side):
    moves = game.mainline()
    for record in candidates(game, fast, model, experts, side):
        if record["reason"] == "lasting":
            node = next(n for i, n in enumerate(moves, 1) if i == record["ply"])
            award, why = recommended(
                record["brilliant"], record["reason"], node.parent.board().is_capture(node.move)
            )
            record.update(brilliant=int(award), reason=why)
        yield record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pgn", type=Path)
    parser.add_argument("--fast", type=Path, default=V7 / "sf19/sf19")
    parser.add_argument("--model", type=Path, default=HERE / "combined.obf")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--side", choices=("white", "black", "both"), default="both")
    group.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    if args.model.suffix == ".obf":
        model = unpack(args.model.read_bytes())
        experts = unpack(args.model.with_name("continuation.obf").read_bytes())
    else:
        model = json.loads(args.model.read_text())
        experts = json.loads(args.model.with_name("continuation-model.json").read_text())
    targets = {}
    if args.manifest:
        with args.manifest.open() as f:
            for row in csv.DictReader(f):
                if row["game_id"] in targets:
                    raise ValueError("Duplicate game")
                targets[row["game_id"]] = row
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
            chess.engine.SimpleEngine.popen_uci(str(args.fast.resolve())) as fast,
            args.pgn.open(encoding="utf-8-sig") as f,
        ):
            while game := chess.pgn.read_game(f):
                gid = game.headers.get("Link", "").split("/")[-1]
                side = args.side
                if args.manifest:
                    selected = targets.pop(gid)
                    color = selected["color"]
                    if (
                        color not in ("White", "Black")
                        or selected["account"] != game.headers[color]
                        or int(selected["rating"]) != int(game.headers[color + "Elo"])
                    ):
                        raise ValueError("Manifest disagrees with game")
                    side = color.lower()
                for row in review(game, FixedDepth(fast), model, experts, side):
                    writer.writerow({"game_id": gid, **row})
        if targets:
            raise ValueError("Missing games")
    finally:
        if hasattr(search, "engine"):
            search.engine.cmd("quit")
            search.engine.p.wait(timeout=5)
            del search.engine
