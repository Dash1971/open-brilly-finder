# SPDX-License-Identifier: AGPL-3.0-only
"""Track material, threats and checks along engine continuations only."""

import json
import multiprocessing as mp
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brilliant-master-v7"))
from evidence import cp, w
from history import VALUE, exchange, offers
from search import eligible


def take(b, m):
    return (
        VALUE[b.piece_type_at(m.to_square) or 0]
        + int(b.is_en_passant(m))
        + (VALUE[m.promotion] - 1 if m.promotion else 0)
    )


def loot(b):
    return max([0] + [exchange(b, m) for m in b.generate_legal_captures()])


def line(b, start, mover, pv, offer):
    board = b.copy(stack=False)
    value = start
    net, secure, targets, checks, gain, forced = [], [], [], [], [], []
    payback = 12
    for i in range(10):
        own = board.turn == mover
        sign = 1 if own else -1
        g = 0
        if i < len(pv):
            m = chess.Move.from_uci(pv[i])
            g = take(board, m)
            value += sign * g
            board.push(m)
        gain.append(g)
        net.append(value)
        checks.append(int(board.is_check() and i < len(pv)))
        forced.append(min(6, board.legal_moves.count()) if checks[-1] else 6)
        profit = loot(board) if i < len(pv) else 0
        targets.append(profit)
        secure.append(value - sign * profit)
        if value >= 0 and secure[-1] >= 0 and sign == 1 and i < len(pv) and payback == 12:
            payback = i + 1
    result = {
        "payback": payback,
        "low": min(net),
        "worst": min(secure),
        "last": net[-1],
        "late": min(net[-4:]),
        "forcing": sum(checks[1:6:2]),
        "free": min(forced[1:6:2]),
        "threats": sum(targets[::2]),
        "simple": int(gain[1] > 0 and gain[2] == 0),
        "check2": checks[1],
        "forced_check": int(checks[1] and forced[1] == 1),
        "take2": gain[1],
        "take3": gain[2],
        "take4": gain[3],
        "attack2": targets[0],
        "attack3": targets[1],
        "first": net[0],
        "net2": net[1],
        "net4": net[3],
        "secure2": secure[1],
        "secure4": secure[3],
        "secure6": secure[5],
        "max4": max(secure[:4]),
        "best6": max(secure[1:6:2]),
        "min4": min(secure[:4]),
        "counter": net[0] + targets[0],
        "debt": sum(min(0, s) for s in secure[:6]),
        "unpaid": sum(int(s < 0) for s in secure[:6]),
        "tempo": sum(1 for i in range(1, 6, 2) if checks[i] or gain[i]),
        "pressure": sum(int(checks[i] or gain[i] > 0 or forced[i] < 4) for i in range(6)),
        "recap": int(len(pv) > 1 and pv[0][2:4] == pv[1][2:4]),
        "same": int(bool(pv) and pv[0][2:4] == offer[2:4]),
        "from": int(len(pv) > 1 and pv[1][:2] == offer[2:4]),
    }
    return result


def final(series):
    return series[max(series, key=int)] if series else []


def classify(record):
    fen, uci, roots, accepted, declined = record
    b = chess.Board(fen)
    mover = b.turn
    m = chess.Move.from_uci(uci)
    initial = take(b, m)
    alt = next((row[1] for row in final(roots) if row[1][0] != uci), [])
    before = loot(b)
    f = {}
    if alt:
        a = chess.Move.from_uci(alt[0])
        val = take(b, a)
        b.push(a)
        costs = offers(b)
        worst = max([0] + [g for ways in costs.values() for g, _ in ways])
        f.update(
            alt_moved=int(a.from_square == m.from_square),
            alt_to=int(a.to_square == m.to_square),
            alt_check=int(b.is_check()),
            alt_taken=val,
            alt_loss=val - worst,
            alt_sac=int(worst > val),
            alt_danger=loot(b),
        )
        b.pop()
    else:
        f.update(alt_moved=0, alt_to=0, alt_check=0, alt_taken=0, alt_loss=-10, alt_sac=0, alt_danger=0)
    b.push(m)
    for name, series in [("take", accepted), ("pass", declined)]:
        pv = final(series)[0][1] if series else []
        res = line(b, initial, mover, pv, uci)
        for k, v in res.items():
            f[name + "_" + k] = v
    for k in [
        "payback",
        "worst",
        "late",
        "net2",
        "net4",
        "min4",
        "debt",
        "unpaid",
        "counter",
        "secure2",
        "secure4",
        "best6",
    ]:
        f["diff_" + k] = f["take_" + k] - f["pass_" + k]
        f["both_" + k] = min(f["take_" + k], f["pass_" + k])
    f["lost_choice"] = f["take_secure2"] - before
    f["greed"] = f["alt_loss"] - f["take_secure2"]
    # Distinguish a stable best move from one that emerges only at the last depth.
    by_depth = [roots[d] for d in sorted(roots, key=int)]
    rank = [next((j for j, row in enumerate(v) if row[1][0] == uci), 2) for v in by_depth]
    for k, tail in [("all", rank), ("late", rank[-3:]), ("early", rank[:6])]:
        f[k + "_best"] = tail.count(0) / len(tail)
        f[k + "_missing"] = tail.count(2) / len(tail)
        f[k + "_rank"] = sum(tail) / len(tail)
    f["change"] = f["late_rank"] - f["early_rank"]
    f["top"] = next((i for i, v in enumerate(rank) if v == 0), 40)
    for name, group in [("ac", accepted), ("de", declined)]:
        vals = [-cp(group[d][0][0]) for d in sorted(group, key=int)] or [10000]
        f[name + "_length"] = len(vals)
        f[name + "_swing"] = w(vals[-1]) - w(vals[0])
        f[name + "_early"] = sum(w(v) for v in vals[:5]) / len(vals[:5])
        f[name + "_always"] = int(min(vals) >= -17)
        f[name + "_mate"] = int(vals[-1] > 9000)
    return {"t_" + k: v for k, v in f.items()}


def task(source):
    r = json.loads(source)
    return tuple(r[:2]), classify(r)
