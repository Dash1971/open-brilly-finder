# SPDX-License-Identifier: AGPL-3.0-only
"""Reject apparent immediate repayment arising solely from clearing a queen attack."""

import chess
from repayment import exchange, gain, offers


def clearance(fen, uci, *, minimum=2):
    b = chess.Board(fen)
    m = b.parse_uci(uci)
    if m.promotion or b.is_castling(m):
        return False
    origin = chess.BB_SQUARES[m.from_square]
    credit = gain(b, m)
    b.push(m)
    takes = offers(b).get(m.to_square, [])
    if len(takes) < minimum:
        return False
    for _, take in takes:
        cost = gain(b, take) - credit
        if cost <= 0:
            return False
        b.push(take)
        clean = False
        for reply in b.generate_legal_captures():
            net = exchange(b, reply)
            if net < cost:
                continue
            if (
                b.piece_type_at(reply.to_square) != chess.QUEEN
                or net < 9
                or not chess.between(reply.from_square, reply.to_square) & origin
            ):
                return False
            clean = True
        if not clean:
            return False
        b.pop()
    return True


def eligible(x):
    return (
        x["hang_age"] == 0
        and x["hang_is_moved"] == 1
        and 0.5 <= x["s"] < 0.8473998878508194
        and x["mat_total"] >= 20
        and x["e_played"] >= 0
        and x["e_alt"] < 9000
    )
