"""Turn bounded root, acceptance and other-reply searches into inference features."""

import csv
import gzip
import json
import math
import sys
from statistics import mean

import chess
from search import eligible

from extract_moves import VAL, material, offers


def cp(score):
    kind, n = score
    if kind == "cp":
        return max(-9000, min(9000, n))
    return (10000 - 10 * min(abs(n), 99)) * (1 if n > 0 else -1)


def w(v):
    return 100 / (1 + math.exp(-0.00368208 * v))


def pv_material(b, line, mover):
    b = b.copy(stack=False)
    out = {}
    for i, u in enumerate(line, 1):
        b.push_uci(u)
        if i in (1, 2, 3, 4, 6, 8):
            out[i] = material(b, mover) - material(b, not mover)
    return out


def derive(record):
    fen, uci, roots, accept, decline = record
    root = [roots[d] for d in sorted(roots, key=int)]
    top = max(map(len, root))
    root = [v for v in root if len(v) == top]
    lines = root[-1]
    best = cp(lines[0][0])
    alt, amove = next(((cp(l[0]), l[1][0]) for l in lines if l[1][0] != uci), (-9999, None))
    rank = next((i for i, l in enumerate(lines, 1) if l[1][0] == uci), 3)

    def scores(series):
        return [-cp(series[k][0][0]) for k in sorted(series, key=int)] or [10000]

    a = scores(accept)
    d = scores(decline)
    av, dv = a[-1], d[-1]
    played = min(av, dv)
    f = dict(
        best=best,
        alt=alt,
        acc=av,
        dec=dv,
        played=played,
        rank=rank,
        alt_gap=played - alt,
        loss=max(0, best - played),
        wloss=max(0, w(best) - w(played)),
        wgap=w(played) - w(alt),
        penalty=av - dv,
        wpenalty=w(av) - w(dv),
        accept_best=int(av <= dv),
        n_decline=int(bool(decline)),
    )
    tail = root[-5:]
    f["first_rate"] = mean(int(v[0][1][0] == uci) for v in tail)
    f["two_rate"] = mean(int(any(l[1][0] == uci for l in v)) for v in tail)
    f["changes"] = len(set(v[0][1][0] for v in tail))
    f["mean_gap"] = mean(w(cp(v[0][0])) - w(cp(v[-1][0])) for v in tail)
    for name, seq in [("acc", a), ("dec", d), ("root", [cp(v[0][0]) for v in root])]:
        recent = seq[-4:]
        f[name + "_range"] = w(max(recent)) - w(min(recent))
        f[name + "_trend"] = w(seq[-1]) - w(recent[0])
        f[name + "_mean"] = mean(w(s) for s in recent)
    board = chess.Board(fen)
    mover = board.turn
    start = material(board, mover) - material(board, not mover)
    if amove:
        move = chess.Move.from_uci(amove)
        gain = VAL.get(board.piece_type_at(move.to_square), int(board.is_en_passant(move)))
        board.push(move)
        f["alt_net"] = gain - max([o[3] for o in offers(board, mover)] + [0])
        board.pop()
    else:
        f["alt_net"] = 0
    board.push_uci(uci)
    for name, seq in [("acc", accept), ("dec", decline)]:
        pv = seq[max(seq, key=int)][0][1] if seq else []
        vals = pv_material(board, pv, mover)
        for step in (1, 2, 3, 4, 6, 8):
            f[f"{name}_net{step}"] = vals[step] - start if step in vals else -30
        f[name + "_recovery"] = next((i for i, v in vals.items() if i >= 2 and v >= start), 10)
    return {"e_" + key: val for key, val in f.items()}


def write(source, raw, output):
    with open(source) as file:
        rows = [r for r in csv.DictReader(file) if eligible(r)]
    keys = {(r["fen_before"], r["uci"]) for r in rows}
    features = {}
    with open(raw) as file:
        for line in file:
            record = json.loads(line)
            key = tuple(record[:2])
            if key in keys:
                features[key] = derive(record)
    if keys - set(features):
        raise ValueError(f"{len(keys - set(features))} searches missing")
    with gzip.open(output, "wt", newline="") as file:
        writer = csv.DictWriter(file, ["game_id", "ply", *next(iter(features.values()))])
        writer.writeheader()
        for r in rows:
            writer.writerow(
                dict(game_id=r["game_id"], ply=r["ply"], **features[r["fen_before"], r["uci"]])
            )
    print(output, len(rows), "positions", len(features), "unique searches")
