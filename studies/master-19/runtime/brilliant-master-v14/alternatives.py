# SPDX-License-Identifier: AGPL-3.0-only
"""Search for the strongest alternative that avoids a net offer of a piece."""

import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-master-v7"))
import search
from evidence import cp, w
from history import VALUE, offers


def legal_savings(board, skip):
    for m in board.legal_moves:
        if m == skip:
            continue
        credit = (
            VALUE[board.piece_type_at(m.to_square) or 0]
            + int(board.is_en_passant(m))
            + (VALUE[m.promotion] - 1 if m.promotion else 0)
        )
        board.push(m)
        costs = offers(board)
        worst = max([value for ways in costs.values() for value, _ in ways], default=0)
        board.pop()
        if credit >= worst:
            yield m.uci()


def compare(pair):
    fen, uci = pair
    b = chess.Board(fen)
    safe = list(legal_savings(b, b.parse_uci(uci)))
    if not hasattr(search, "engine"):
        search.init()
    result = search.engine.search(fen, 1, safe, nodes=90000) if safe else {}
    return [fen, uci, len(safe), result]


def numbers(record):
    fen, uci, count, result = record
    if count and not result:
        raise ValueError("No search output")
    last = [v[0] for v in result.values() if v][-5:]
    scores = [cp(v[0]) for v in last] or [-10000]
    line = last[-1][1] if last else ["----"]
    m = line[0]
    b = chess.Board(fen)
    move = chess.Move.from_uci(m) if count else None
    agree = sum(row[1][0] == m for row in last)
    return {
        "safe_uci": m,
        "safe_n": count,
        "safe_cp": scores[-1],
        "safe_low": min(scores),
        "safe_high": max(scores),
        "safe_mean": sum(map(w, scores)) / len(scores),
        "safe_agree": agree,
        "safe_origin": int(m[:2] == uci[:2]),
        "safe_target": int(m[2:] == uci[2:]),
        "safe_check": int(bool(move and b.gives_check(move))),
        "safe_capture": int(bool(move and b.is_capture(move))),
    }
