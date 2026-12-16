#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Review finished standard PGNs, scoring only movers rated 2400+ with the combined model."""

import argparse
import csv
import json
import sys
from functools import partial
from pathlib import Path

import chess
import chess.engine
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-master-v8"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-master-v9"))
from contextual import consensus
from decision import decide, eligible
from evidence9 import evidence
from followup import refine
from policy import CUTOFF, classify
from resolve import analyze
from returns import classify as settlement
from sequence import facts

V7 = Path(__file__).resolve().parent.parent / "brilliant-master-v7"
sys.path.insert(0, str(V7))
from review import controls, derive, history, passes, score, search


def candidates(game, fast, model, experts, side="both"):
    if game.errors or game.board().chess960 or game.board().uci_variant != "chess":
        raise ValueError("Requires a valid standard-chess PGN")
    if game.headers.get("Result", "*") == "*":
        raise ValueError("Only completed games are supported")
    if not model.get("components") or model.get("cutoff") != CUTOFF:
        raise ValueError("Requires the original combined model")
    selected = {}
    for color, name in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        rating = game.headers.get(name + "Elo", "")
        if rating.isdigit() and int(rating) >= 2400 and side in ("both", name.lower()):
            selected[color] = game.headers[name]
    if not selected:
        print("Skipped game without a selected player rated 2400+", file=sys.stderr)
        return
    # A fresh mapping per game also isolates PGNs with missing or repeated Link headers.
    link = game.headers.get("Link", "")
    previous = {}
    board = game.board()
    boards, moves, cache = [board.copy(stack=False)], [], {}
    for i, m in enumerate(game.mainline_moves(), 1):
        mover = board.turn
        board.push(m)
        boards.append(board.copy(stack=False))
        moves.append(m)
        if mover not in selected:
            continue
        cache[i] = history.offers(board)
        if not cache[i]:
            previous.pop(mover, None)
            continue
        board.pop()
        fen = board.fen()
        san = board.san(m)
        number = board.fullmove_number
        before, db = controls.search(fast, board, mover)
        board.push(m)
        after, da = controls.search(fast, board, mover)
        features = controls.v6ref.v6_features(
            boards[i - 2].fen() if i > 1 else None, fen, m.uci(), before, (after[0][1], after[0][0])
        )
        features.update(history.features(boards, moves, cache, i))
        # Even a subthreshold combined score may influence the next turn.
        record = None
        verify = passes(features)
        if verify:
            if not hasattr(search, "engine"):
                search.init()
            record = search.search_one((fen, m.uci()))
            features.update(derive(record))
        s = score(model, features)
        current = dict(features, game_id=link or id(game), ply=i, s=s, fen_before=fen, uci=m.uci())
        award, reason = classify(
            current,
            previous.get(mover),
            partial(consensus, experts, current, previous.get(mover)),
        )
        cached_scores = None
        if eligible(current):
            cached_scores = consensus(experts, current, previous.get(mover))
            current.update(facts(boards, moves))
            current.update(evidence(analyze((fen, m.uci()))))
            award, reason = decide(current, *cached_scores)
        prior_award = award

        prev = previous.get(mover)

        def get_scores(pair=cached_scores, x=current, p=prev):
            return pair if pair is not None else consensus(experts, x, p)

        award, reason = refine(
            award,
            reason,
            current,
            previous.get(mover),
            get_scores,
            lambda x=current: x if "z_safe_escape" in x else facts(boards, moves),
            partial(settlement, record),
        )
        previous[mover] = current
        yield {
            "game": link,
            "player": selected[mover],
            "ply": i,
            "move": str(number) + ("." if mover else "...") + san,
            "uci": m.uci(),
            "depth_before": db,
            "depth_after": da,
            "verified": int(verify),
            "score": s,
            "base_brilliant": int(prior_award),
            "brilliant": int(award),
            "reason": reason,
        }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("pgn", type=Path)
    p.add_argument("--fast", type=Path, default=V7 / "sf19/sf19")
    p.add_argument("--side", choices=["white", "black", "both"], default="both")
    args = p.parse_args()
    model = json.loads(args.model.read_text())
    experts = json.loads(args.model.with_name("continuation-model.json").read_text())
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
            "base_brilliant",
            "brilliant",
            "reason",
        ],
    )
    writer.writeheader()
    try:
        with (
            args.pgn.open(encoding="utf-8-sig") as f,
            chess.engine.SimpleEngine.popen_uci(str(args.fast.resolve())) as fast,
        ):
            while (game := chess.pgn.read_game(f)) is not None:
                writer.writerows(candidates(game, fast, model, experts, args.side))
    finally:
        if hasattr(search, "engine"):
            search.engine.cmd("quit")
            search.engine.p.wait(timeout=5)
            del search.engine
