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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "brilliant-master-v10"))
sys.path.insert(0, str(HERE.parent / "brilliant-master-v11"))
sys.path.insert(0, str(HERE.parent / "brilliant-master-v12"))
sys.path.insert(0, str(HERE.parent / "brilliant-master-v13"))
sys.path.insert(0, str(HERE.parent / "brilliant-master-v14"))
from alternatives import compare, numbers
from return18 import refine as decide18
from repay17 import refine as decide17
from branches import refine as decide16
from budget11 import needs_deep
from direct import learned, need, rescore
from expired import refine as continued
from guard import refine
from material import board_score, candidate, rule
from policy import CUTOFF, classify
from refine14 import approval, eligible14, first
from repayment import unpaid
from resolve import analyze
from returns import classify as settlement
from review_master import recommended
from sequence import facts
from stable10 import FixedDepth
from tactics import eligible13, offer, refine13, root_rate

V7 = Path(__file__).resolve().parent.parent / "brilliant-master-v7"
sys.path.insert(0, str(V7))
from review import controls, derive, history, passes, score, search


def candidates(game, fast, model, experts, material, side="both", *, required=None):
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
        # The caller includes every earlier same-color offer back to the last gap.
        if required is not None and i not in required:
            previous.pop(mover, None)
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
        skip = False
        if eligible(current):
            cached_scores = consensus(experts, current, previous.get(mover))
            skip = not (
                needs_deep(current, cached_scores, CUTOFF)
                or candidate(current)
                or eligible13(current)
            )
            if not skip:
                current.update(facts(boards, moves))
                current.update(evidence(analyze((fen, m.uci()))))
                award, reason = decide(current, *cached_scores)

        prev = previous.get(mover)

        def get_scores(pair=cached_scores, x=current, p=prev):
            return pair if pair is not None else consensus(experts, x, p)

        if not skip:
            award, reason = refine(
                award,
                reason,
                current,
                previous.get(mover),
                get_scores,
                lambda x=current: x if "z_safe_escape" in x else facts(boards, moves),
                partial(settlement, record),
            )
        award, reason = recommended(award, reason, current["cap_val"] > 0)
        if not award and reason == "base" and candidate(current):
            if (
                max(current["e_alt"], current["d_a"]) < 100
                and min(current["d_diff"], current["d_wgap"], current["e_wgap"]) >= 0
            ):
                current.update(settlement(record))
            award, reason = rule(
                award, reason, current, *cached_scores, partial(board_score, material, current)
            )
        if not award and reason == "base" and eligible13(current) and not current["hang_is_moved"]:
            if "t_take_best6" not in current:
                current.update(settlement(record))

            def independent(fen=fen, m=m):
                return root_rate(search.engine.search(fen, 1, nodes=180000), m.uci())

            result = refine13(
                current,
                *cached_scores,
                partial(board_score, material, current),
                partial(offer, current),
                independent,
            )
            if result:
                award, reason = True, result
        if not award and reason == "base" and current["mat_total"] >= 20:
            if current["hang_age"] == 1:
                award, reason = continued(
                    award, reason, current, prev, lambda: facts(boards, moves), get_scores
                )
            elif eligible14(current):
                if "t_take_best6" not in current:
                    current.update(settlement(record))
                from functools import cache as cached

                @cached
                def safe(fen=fen, m=m):
                    return numbers(compare((fen, m.uci())))

                result = first(
                    current,
                    *cached_scores,
                    partial(board_score, material, current),
                    partial(offer, current),
                    partial(approval, current),
                    safe,
                    lambda fen=fen, m=m: not unpaid(fen, m.uci()),
                )
                if result:
                    award, reason = True, result
        if need(award, reason, current) and "t_take_best6" not in current:
            current.update(settlement(record))
        award, reason = rescore(
            award,
            reason,
            current,
            partial(learned, current),
            partial(board_score, material, current),
            partial(offer, current),
        )

        def enrich(full, x=current, r=record):
            if "z_safe_escape" not in x:
                x.update(facts(boards, moves))
            if full and "t_take_best6" not in x:
                x.update(settlement(r))
            return x

        award, reason = decide16(
            award,
            reason,
            current,
            prev,
            partial(board_score, material, current),
            partial(offer, current),
            partial(learned, current),
            enrich,
        )
        award, reason = decide17(award, reason, current, partial(offer, current), enrich)
        prior_award = award
        award, reason = decide18(award, reason, current, prev, enrich)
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", type=Path, default=HERE.parent / "brilliant-master-v11" / "combined.obf"
    )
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
    if args.model.suffix == ".obf":
        from pack import unpack

        model = unpack(args.model.read_bytes())
        experts = unpack(args.model.with_name("continuation.obf").read_bytes())
    else:
        model = json.loads(args.model.read_text())
        experts = json.loads(args.model.with_name("continuation-model.json").read_text())
    from pack import load_weights
    material = load_weights(HERE.parent / "brilliant-master-v12" / "material.json")
    targets = {}
    if args.manifest:
        with args.manifest.open() as f:
            for r in csv.DictReader(f):
                if r["game_id"] in targets:
                    raise ValueError("Duplicate game in manifest")
                targets[r["game_id"]] = r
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
                for result in candidates(g, fixed, model, experts, material, who):
                    writer.writerow({"game_id": gid, **result})
                sys.stdout.flush()
        if targets:
            raise ValueError("Games missing from PGN")
    finally:
        if hasattr(search, "engine"):
            search.engine.cmd("quit")
            search.engine.p.wait(timeout=5)
            del search.engine
