# SPDX-License-Identifier: AGPL-3.0-only
"""Check whether moving the offered piece could have saved its material value."""

import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-master-v13"))
from repayment import exchange, gain, offers


def veto(fen, uci):
    """True only if an already losing piece has no safe legal flight.
    Leave stationary offers alone.
    Never award anything from here and never propagate a corrected score.
    """
    b = chess.Board(fen)
    if b.is_check():
        return False
    m = b.parse_uci(uci)
    if m.promotion:
        return False
    cap = gain(b, m)
    if cap <= 0:
        return False
    b.push(m)
    offered = offers(b)
    if not offered:
        return False
    target = max(offered, key=lambda t: (max(v for v, _ in offered[t]), b.piece_type_at(t)))
    cost = max(v for v, _ in offered[target]) - cap
    if cost <= 0:
        return False
    moved = target == m.to_square
    if not moved:
        return False
    origin = m.from_square
    offered_piece = b.piece_at(target)
    b.pop()
    if b.piece_at(origin) != offered_piece:
        return False
    if not b.is_attacked_by(not b.turn, origin):
        return False
    b.push(chess.Move.null())
    before = max(
        (exchange(b, r) for r in b.generate_legal_moves(to_mask=chess.BB_SQUARES[origin])), default=0
    )
    b.pop()
    if before < max(2, cost):
        return False
    for alt in b.generate_legal_moves(from_mask=chess.BB_SQUARES[origin]):
        if alt == m:
            continue
        credit = gain(b, alt)
        b.push(alt)
        loss = max(
            (exchange(b, r) for r in b.generate_legal_moves(to_mask=chess.BB_SQUARES[alt.to_square])),
            default=0,
        )
        b.pop()
        if loss <= credit:
            return False
    return True
