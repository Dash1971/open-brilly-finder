#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Score completed standard games. Only moves by players rated 2400+ qualify."""

import argparse
import csv
import json
import sys
from pathlib import Path

import chess.pgn
from catboost import CatBoostClassifier

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "brilliant-master-v18"))
from evidence19 import eligible, features, search
from context19 import context
from pack import read_asset


def load():
    policy = json.loads((HERE / "policy19.json").read_text())
    model = CatBoostClassifier().load_model(blob=read_asset(HERE / "forest.cbm"))
    return model, policy


def verdicts(score, policy, x):
    """The answers for an earlier rejection and an earlier award, respectively."""
    new = (
        x["net"] <= -policy["min_loss"]
        and x["e_alt"] <= policy["max_alternative_cp"]
        and score >= policy["cutoff"]
    )
    keep = score >= policy["keep"]
    return new, keep


def estimate(model, x, prior):
    values = {**x, **context(x, prior)}
    return float(model.predict_proba([values[k] for k in model.feature_names_], thread_count=1)[1])


def classify(model, policy, x, prior, earlier):
    score = estimate(model, x, prior)
    return score, verdicts(score, policy, x)[bool(earlier)]


def eligible_rows(game, side, cache):
    if (
        game.errors
        or game.headers["Result"] == "*"
        or game.board().chess960
        or game.board().uci_variant != "chess"
    ):
        raise ValueError("Expected a completed standard chess game")
    selected = set()
    for color, label in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        rating = game.headers.get(label + "Elo", "")
        if side in ("both", label.lower()) and rating.isdigit() and int(rating) >= 2400:
            selected.add(color)
    board = game.board()
    boards, moves = [board.copy(stack=False)], []
    for i, move in enumerate(game.mainline_moves(), 1):
        mover = board.turn
        moves.append(move)
        board.push(move)
        boards.append(board.copy(stack=False))
        if mover in selected and eligible(boards, moves, cache):
            yield i, boards, moves


def scored(game, model, policy, side, cache):
    prior = {}
    for i, boards, moves in eligible_rows(game, side, cache):
        move = moves[-1]
        if not hasattr(search, "engine"):
            search.init()
        record = search.search_one((boards[-2].fen(), move.uci()))
        x = features(boards, moves, cache, record)
        score = estimate(model, x, prior.get(i - 2))
        prior[i] = x
        yield [i, move.uci(), boards[-2].san(move), score], verdicts(score, policy, x)


def candidates(game, model, policy, side="both", previous_calls=None):
    """Compatibility entry point for callers with precomputed earlier awards."""
    if previous_calls is None:
        raise ValueError("Missing first pass")
    for row, choices in scored(game, model, policy, side, {}):
        yield row + [int(choices[row[0] in previous_calls])]


def dependencies(rows, offers):
    """A gap in same-color offers resets the earlier detector's state.

    Include offers that fail the second detector's stricter loss filter. They can
    still affect the earlier detector on the following turn.
    """
    required = set()
    for row, (new, keep) in rows:
        if new == keep:
            continue
        i = row[0]
        while offers.get(i) and i not in required:
            required.add(i)
            i -= 2
    return required


def optimized(game, model, policy, side, runner, *, skip=True):
    """Use exactly one native search per distinct request in a game."""
    if not hasattr(search, "engine"):
        search.init()
    offers = {}
    with search.engine.game_cache():
        rows = list(scored(game, model, policy, side, offers))
        required = dependencies(rows, offers) if skip else None
        earlier = runner.evaluate(game, side, required=required)
    for row, choices in rows:
        yield row + [int(choices[row[0] in earlier])]


def main():
    from firstpass import FirstPass

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pgn", type=Path)
    parser.add_argument("--side", choices=["white", "black", "both"], default="both")
    parser.add_argument(
        "--full-first-pass",
        action="store_true",
        help="Run all earlier checks while still sharing search results",
    )
    parser.add_argument(
        "--workers",
        type=int,
        choices=(1, 2),
        default=1,
        help="Use two independent Stockfish processes for lower latency at higher memory usage",
    )
    args = parser.parse_args()
    model, policy = load()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["game", "ply", "uci", "san", "score", "brilliant"])
    runner = FirstPass()
    search.init(args.workers)
    try:
        with args.pgn.open(encoding="utf-8-sig") as f:
            while g := chess.pgn.read_game(f):
                for row in optimized(
                    g, model, policy, args.side, runner, skip=not args.full_first_pass
                ):
                    writer.writerow([g.headers.get("Link", "")] + row)
    finally:
        try:
            runner.quit()
        finally:
            search.shutdown()


if __name__ == "__main__":
    main()
