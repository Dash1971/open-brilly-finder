"""Numerical summaries of the played move and the best available alternative."""

import sys
from pathlib import Path
from statistics import mean, median, pstdev

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-master-v7"))
from evidence import cp, w
from extract_moves import material
from history import offers


def evidence(record):
    fen, uci, played, alt = record
    b = chess.Board(fen)
    color = b.turn
    before = material(b, color) - material(b, not color)
    x = {}
    for name, group, sign in [("p", played, -1), ("a", alt, 1)]:
        depths = sorted(group, key=int)
        values = [sign * cp(group[i][0][0]) for i in depths] or [-10000]
        pv = group[depths[-1]][0][1] if group else []
        tail = [w(i) for i in values[-5:]]
        x[name] = values[-1]
        x[name + "depth"] = int(depths[-1]) if depths else 0
        x[name + "mean"] = mean(tail)
        x[name + "sdev"] = pstdev(tail)
        x[name + "delta"] = tail[-1] - tail[0]
        x[name + "min"] = min(tail)
        x[name + "max"] = max(tail)
        x[name + "changes"] = len({group[i][0][1][0] for i in depths[-5:]})
        x[name + "stable"] = sum(group[i][0][1][0] == pv[0] for i in depths[-5:])
        board = b.copy(stack=False)
        if name == "p":
            board.push_uci(uci)
        x[name + "capture"] = int(bool(pv) and board.is_capture(chess.Move.from_uci(pv[0])))
        x[name + "check"] = int(bool(pv) and board.gives_check(chess.Move.from_uci(pv[0])))
        for ply in range(1, 9):
            if ply <= len(pv):
                board.push_uci(pv[ply - 1])
            val = material(board, color) - material(board, not color) - before
            if ply in [1, 2, 3, 4, 6, 8]:
                x[name + "net" + str(ply)] = val
            if name == "a" and ply == 1:
                x["anet"] = (
                    val - max([g for t in offers(board).values() for g, _ in t] + [0]) if pv else -10
                )
                x["asame"] = int(bool(pv) and pv[0][2:4] == uci[2:4])
                x["aorigin"] = int(bool(pv) and pv[0][:2] == uci[:2])
    x["gap"] = x["p"] - x["a"]
    x["wgap"] = w(x["p"]) - w(x["a"])
    x["clear"] = x["pmin"] - x["amax"]
    x["ceiling"] = x["pmax"] - x["amin"]
    x["diff"] = x["pmean"] - x["amean"]
    return {"d_" + key: val for key, val in x.items()}


def combine(x):
    p, a = x["d_p"], x["d_a"]
    pvals = [p, x["played_cp"], x["e_played"]]
    av = [a, x["alt_cp"], x["e_alt"]]
    gaps = [w(i) - w(j) for i, j in zip(pvals, av)]
    pp = [w(i) for i in pvals]
    aa = [w(i) for i in av]
    f = {
        "p_disagreement": pstdev(pp),
        "a_disagreement": pstdev(aa),
        "strength": mean(pp),
        "alternative": mean(aa),
        "min_gap": min(gaps),
        "max_gap": max(gaps),
        "gap": mean(gaps),
        "median": median(gaps),
        "bad_count": sum(v < -3 for v in gaps),
        "bad_loss": sum(max(0, -v) for v in gaps),
        "big_win": sum(v >= 400 for v in av),
        "mean_alt": median(av),
        "mean_played": median(pvals),
        "deep_change": w(p) - mean(pp[1:]),
        "deep_shift": w(a) - mean(aa[1:]),
        "a_safe": w(a) - w(x["r_cp"]),
        "r_gain": w(p) - w(x["r_cp"]),
        "improved": x["d_wgap"] - mean(gaps[1:]),
        "retained_net": x["d_pnet4"] - x["d_anet4"],
        "greedy": x["d_anet"] - x["net"],
        "avg_net": mean([x[key] for key in ["d_anet", "e_alt_net", "alt_net"]]),
        "worse_gap": min(x["d_diff"], x["d_wgap"]),
        "worse_alt": max(x["d_amean"], w(a)),
        "conservative": min(w(p), x["d_pmean"]) - max(w(a), x["d_amean"]),
        "bad": max(0, w(-10) - w(p)) + max(0, w(a) - w(435)) + max(0, w(a) - w(p)),
        "loss": max(0, w(a) - w(p)),
        "safe_win": max(0, min(25, w(a) - w(325))),
        "behind": max(0, w(-10) - w(p)),
    }
    return {"j_" + key: v for key, v in f.items()}
