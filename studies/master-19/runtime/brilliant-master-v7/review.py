#!/usr/bin/env python3
"""Review completed standard games locally with the same master-level threshold at every rating.
Only moves by players rated at least 2400 in PGN headers qualify for this study.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import chess
import chess.engine
import chess.pgn
import controls
import history
import search
from evidence import derive
from score import passes, score


def candidates(game, fast, model, side, all_scores=False):
    if game.errors or game.board().chess960 or game.board().uci_variant != "chess":
        raise ValueError("Requires a valid standard-chess PGN")
    if game.headers.get("Result", "*") == "*":
        raise ValueError("Only completed games are supported")
    selected = set()
    for color, name in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        rating = game.headers.get(name + "Elo", "")
        if rating.isdigit() and int(rating) >= 2400 and side in ("both", name.lower()):
            selected.add(color)
    if not selected:
        print("Skipped game without a selected player rated 2400+", file=sys.stderr)
        return
    board = game.board()
    boards, moves, cache = [board.copy(stack=False)], [], {}
    for i, m in enumerate(game.mainline_moves(), 1):
        mover = board.turn
        fen = board.fen()
        san = board.san(m)
        number = board.fullmove_number
        board.push(m)
        boards.append(board.copy(stack=False))
        moves.append(m)
        if mover not in selected:
            continue
        cache[i] = history.offers(board)
        if not cache[i]:
            continue
        board.pop()
        before, db = controls.search(fast, board, mover)
        board.push(m)
        after, da = controls.search(fast, board, mover)
        features = controls.v6ref.v6_features(
            boards[i - 2].fen() if i > 1 else None, fen, m.uci(), before, (after[0][1], after[0][0])
        )
        features.update(history.features(boards, moves, cache, i))
        verify = model["screen"] and passes(features)
        skip = False
        if verify and "components" in model and not all_scores:
            fast_score = score(model["components"][0], features)
            ceiling = (1 - model["mix"]) * fast_score + model["mix"]
            skip = ceiling < model["cutoff"]
            verify = not skip
        if verify:
            if not hasattr(search, "engine"):
                search.init()
            features.update(derive(search.search_one((fen, m.uci()))))
        s = None if skip else score(model, features)
        yield dict(
            game=game.headers.get("Link", ""),
            player=game.headers["White" if mover else "Black"],
            ply=i,
            move=str(number) + ("." if mover else "...") + san,
            uci=m.uci(),
            depth_before=db,
            depth_after=da,
            verified=int(verify),
            score="" if s is None else f"{s:.8f}",
            brilliant=int(s is not None and s >= model["cutoff"]),
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("pgn", type=Path)
    p.add_argument("--fast", type=Path, default=Path(__file__).parent / "sf19/sf19")
    p.add_argument("--side", choices=["white", "black", "both"], default="both")
    p.add_argument(
        "--all-scores",
        action="store_true",
        help="Run every eligible search even when the final award is impossible",
    )
    args = p.parse_args()
    model = json.loads(args.model.read_text())
    writer = csv.DictWriter(
        sys.stdout,
        [
            "game",
            "player",
            "ply",
            "move",
            "uci",
            "depth_before",
            "depth_after",
            "verified",
            "score",
            "brilliant",
        ],
    )
    writer.writeheader()
    try:
        with (
            args.pgn.open(encoding="utf-8-sig") as f,
            chess.engine.SimpleEngine.popen_uci(str(args.fast.resolve())) as fast,
        ):
            while (game := chess.pgn.read_game(f)) is not None:
                writer.writerows(candidates(game, fast, model, args.side, args.all_scores))
    finally:
        if hasattr(search, "engine"):
            search.engine.cmd("quit")
            search.engine.p.wait(timeout=5)
