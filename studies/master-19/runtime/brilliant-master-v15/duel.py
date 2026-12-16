# SPDX-License-Identifier: AGPL-3.0-only
"""Compare a played sacrifice and its best alternative with equal node budgets."""

import sys
from pathlib import Path
from statistics import mean, median

import chess

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE.parent / name)
    for name in ("brilliant-master-v7", "brilliant-master-v9", "brilliant-master-v13")
]
import search
from evidence import cp, w
from evidence9 import evidence
from history import exchange
from repayment import gain


def search_pair(fen, uci):
    b = chess.Board(fen)
    alt = [m.uci() for m in b.legal_moves if m.uci() != uci]
    b.push_uci(uci)
    if not hasattr(search, "engine"):
        search.init()
    return [
        fen,
        uci,
        search.engine.search(b.fen(), 1, nodes=150000),
        search.engine.search(fen, 1, alt, nodes=150000) if alt else {},
    ]


def material_path(board, line):
    b = board.copy(stack=False)
    color = b.turn
    delta = 0
    last = 0
    free = 0
    first = 0
    worst = 100
    neutral = 0
    checks = 0
    for i, u in enumerate(line[:10], 1):
        m = b.parse_uci(u)
        take = gain(b, m)
        check = b.gives_check(m)
        forced = b.legal_moves.count() == 1
        if not free and not (take or check or forced or b.is_check()):
            free = i
            first = delta
        sign = 1 if b.turn == color else -1
        delta += sign * take
        b.push(m)
        if sign == 1:
            checks += int(check)
        if i >= 2:
            worst = min(worst, delta)
            if delta >= 0 and not neutral:
                neutral = i
        if delta < 0:
            last = i
    return {
        "delta": delta,
        "worst": min(0, worst),
        "quiet": free or 11,
        "bank": first if free else delta,
        "checks": checks,
        "neutral": neutral or 11,
        "last": last,
    }


def derive(pair):
    fen, u, p, a = pair
    b = chess.Board(fen)
    m = b.parse_uci(u)
    v = {k[2:]: n for k, n in evidence(pair).items()}
    path = lambda serie: list(serie.values())[-1][0][1] if serie else []
    for prefix, line in [("actual", [u] + path(p)), ("other", path(a))]:
        v.update({prefix + "_" + k: n for k, n in material_path(b, line).items()})
    # Compare in units of one mover turn. The evaluation after the move has one fewer ply to search.
    played = {int(i) + 1: -cp(row[0][0]) for i, row in p.items() if row}
    alternative = {int(i): cp(row[0][0]) for i, row in a.items() if row}
    levels = sorted(set(played) & set(alternative))
    gaps = [w(played[i]) - w(alternative[i]) for i in levels] or [v["wgap"]]
    for k, tail in [("late", gaps[-6:]), ("mid", gaps[6:12] or gaps), ("all", gaps)]:
        v[k + "_med"] = median(tail)
        v[k + "_min"] = min(tail)
        v[k + "_max"] = max(tail)
        for tol in [0, 2, 5, 10]:
            v[k + "_within" + str(tol)] = mean(float(t >= -tol) for t in tail)
    if a:
        alt = b.parse_uci(path(a)[0])
        v["other_cost"] = gain(b, alt)
        v["other_type"] = b.piece_type_at(alt.from_square)
        v["other_same_piece"] = int(alt.from_square == m.from_square)
        v["other_see"] = exchange(b, alt) if b.is_capture(alt) else 0
    else:
        v.update(other_cost=0, other_type=0, other_same_piece=0, other_see=0)
    v["grade_gap"] = v["p"] - 10 * int(v["p"] > 9000) - v["a"]
    return {"j_" + k: val for k, val in v.items()}
