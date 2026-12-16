# SPDX-License-Identifier: AGPL-3.0-only
"""Recognize a standing piece offer whose immediate compensation has disappeared."""

import sys
from pathlib import Path

import chess

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE / name) for name in ("brilliant-master-v13", "brilliant-master-v7")]
from history import exchange, offers
from repayment import gain, repayment


def eligible(x, p):
    return (
        x["hang_age"] == 1
        and 1 <= x["h_age"] <= 3
        and 0.25 <= x["s"] < 0.8473998878508194
        and p is not None
        and x.get("game_id") not in ("", None)
        and p["game_id"] == x["game_id"]
        and p["ply"] == x["ply"] - 2
        and 0 <= p["s"] < 0.25
        and 0 <= x.get("e_wloss", 100) <= 5
        and x["e_played"] >= 0
        and x["e_alt"] < 9000
        and x["e_rank"] in (1, 2)
    )


def position(x):
    b = chess.Board(x["fen_before"])
    move = b.parse_uci(x["uci"])
    credit = gain(b, move)
    b.push(move)
    return b, credit


def deficit(b, move, credit):
    """Cost after taking the piece, less the best immediate legal exchange anywhere."""
    cost = gain(b, move) - credit
    b.push(move)
    try:
        back = max((exchange(b, m) for m in b.generate_legal_captures()), default=0)
        return cost - max(0, back)
    finally:
        b.pop()


def move_replaced(x, target):
    return chess.Move.from_uci(x["uci"]).to_square == target


def expired(x, p):
    """Same target, previously even on all acceptances, now costs two or more."""
    b, credit = position(x)
    old, old_credit = position(p)
    current = offers(b)
    if not current:
        return False
    target = max(current, key=lambda t: (max(g for g, _ in current[t]), b.piece_type_at(t)))
    earlier = offers(old).get(target)
    if move_replaced(x, target) or not earlier or old.piece_at(target) != b.piece_at(target):
        return False
    if any(deficit(old, m, old_credit) > 0 for _, m in earlier):
        return False
    for _, move in current[target]:
        if deficit(b, move, credit) < 2:
            continue
        # Either a piece captured on the prior turn supplied the missing credit,
        # or a longer forcing line still fails to restore material now.
        if old_credit >= 3:
            return True
        cost = gain(b, move) - credit
        b.push(move)
        recovered = repayment(b, cost)
        b.pop()
        if not recovered:
            return True
    return False


def refine(award, reason, x, p, board_facts, context):
    if award or reason != "base" or not eligible(x, p):
        return award, reason
    if board_facts()["z_safe_escape"] > 0 and expired(x, p):
        a, m = context()
        if 0.6 <= a <= 1 and 0.6 <= m <= 1:
            return True, "expired compensation"
    return award, reason
