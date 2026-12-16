"""Search the best alternative that avoids an immediate material sacrifice."""

import csv
import multiprocessing as mp
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brilliant-master-v7"))
import search
from evidence import cp, w
from history import VALUE, offers


def rescue(fen, uci):
    b = chess.Board(fen)
    safe = []
    for m in b.legal_moves:
        if m.uci() == uci:
            continue
        g = VALUE[b.piece_type_at(m.to_square) or 0] + int(b.is_en_passant(m))
        if m.promotion:
            g += VALUE[m.promotion] - 1
        b.push(m)
        lost = max((v for ways in offers(b).values() for v, _ in ways), default=0)
        b.pop()
        if lost <= g:
            safe.append(m.uci())
    if not safe:
        return {"r_choices": 0, "r_cp": -10000, "r_mean": 0, "r_spread": 0, "r_check": 0}
    if not hasattr(search, "engine"):
        search.init()
    lines = search.engine.search(fen, 1, safe, nodes=24000)
    ev = [cp(lines[i][0][0]) for i in sorted(lines)][-4:]
    val = [w(x) for x in ev]
    b.push_uci(lines[max(lines)][0][1][0])
    return {
        "r_choices": len(safe),
        "r_cp": ev[-1],
        "r_mean": sum(val) / len(val),
        "r_spread": max(val) - min(val),
        "r_check": int(b.is_check()),
    }


def process(r):
    return {"game_id": r["game_id"], "ply": r["ply"], **rescue(r["fen_before"], r["uci"])}
