# SPDX-License-Identifier: AGPL-3.0-only
"""Discount recapture opportunities already present before a promotion."""

import chess
from repayment import exchange, gain, offers


def deferred_promotion(x):
    if not (
        x["hang_age"] == 0
        and x["hang_is_moved"] == 1
        and x["promo"] > 0
        and x["cap_val"] == 0
        and x["matdiff"] <= 0
        and x["played_cp"] >= 300
        and x.get("e_played", -10000) >= 300
    ):
        return False
    b = chess.Board(x["fen_before"])
    m = b.parse_uci(x["uci"])
    old = {r: exchange(b, r) for r in b.generate_legal_captures()}
    prior = max(old.values(), default=0)
    if prior <= 0:
        return False
    credit = gain(b, m)
    b.push(m)
    takes = offers(b).get(m.to_square, [])
    if not takes:
        return False
    for _, take in takes:
        cost = gain(b, take) - credit
        b.push(take)
        after = {r: exchange(b, r) for r in b.generate_legal_captures()}
        b.pop()
        best = max(after.values(), default=0)
        if not (0 < best and best - cost < prior and best >= cost):
            return False
        if not any(old.get(r, 0) >= v for r, v in after.items() if v == best):
            return False
    return True
