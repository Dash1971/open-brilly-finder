# SPDX-License-Identifier: AGPL-3.0-only
"""Verify the cost of a move against material already available before the offer."""

import sys
from functools import lru_cache
from math import isfinite
from pathlib import Path

import chess
from alternatives import w
from policy import CUTOFF
from repayment import exchange, gain, offers
from score import probability

HERE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def model():
    directory = str(HERE.parent / "brilliant-master-v11")
    if directory not in sys.path:
        sys.path.insert(0, directory)
    from pack import load_weights

    return load_weights(HERE / "approval.json")


def approval(x):
    b = chess.Board(x["fen_before"])
    m = b.parse_uci(x["uci"])
    tot = [
        sum(v * len(b.pieces(pt, s)) for pt, v in enumerate([0, 1, 3, 3, 5, 9]) if pt)
        for s in (b.turn, not b.turn)
    ]
    data = [
        b.piece_type_at(m.from_square),
        b.piece_type_at(m.to_square) or int(b.is_en_passant(m)),
        int(b.gives_check(m)),
        int(b.is_check()),
        sum(tot),
        tot[0] - tot[1],
    ]

    def one(p, best, a, rank):
        features = [p, best, a, rank, *data, p - a, p - best, w(p) - w(a), w(p) - w(best)]
        if not all(map(isfinite, features)):
            raise ValueError("Incomplete approval evidence")
        return probability(model(), features)

    return (
        one(x["played_cp"], x["best_cp"], x["alt_cp"], x["rank"])
        + one(x["e_played"], x["e_best"], x["e_alt"], x["e_rank"])
    ) / 2


def recovery(fen, uci, alternative):
    """After each acceptance, value legal captures relative to the actual amount lost."""
    b = chess.Board(fen)
    m = b.parse_uci(uci)
    prior = {move for move in b.generate_legal_captures() if exchange(b, move) > 0}
    credit = gain(b, m)
    b.push(m)
    rows = []
    for ways in offers(b).values():
        for _, take in ways:
            cost = gain(b, take) - credit
            b.push(take)
            try:
                replies = {r: exchange(b, r) for r in b.generate_legal_captures()}
                old = max([v for r, v in replies.items() if r in prior] + [0])
                best = max([0, *replies.values()])
                safe = max([v for r, v in replies.items() if r.uci() == alternative] + [0])
                rows.append((old - cost, best - cost, safe - cost))
            finally:
                b.pop()
    if not rows:
        raise ValueError("Not a valid piece offer")
    return tuple(min(z) for z in zip(*rows))


def eligible14(x):
    return x["hang_age"] == 0 and 0.50 <= x["s"] < CUTOFF and x["e_played"] >= 0 and x["mat_total"] >= 20


def first(x, a, m, board, expert, vote, safe, paid):
    if not (
        0 <= a <= 1
        and 0 <= m <= 1
        and all(isfinite(x[k]) for k in ("d_a", "d_p", "d_wgap", "d_diff", "e_wloss", "z_safe_escape"))
    ):
        raise ValueError("Missing tactical comparison")
    if x["d_p"] < 0 or x["d_a"] >= 9000:
        return None
    avg = (x["s"] + a + m) / 3
    low = min(a, m)
    escape = x["z_safe_escape"] > 0
    close = x["e_wloss"] <= 5 and x["d_wgap"] >= -5
    if not x["hang_is_moved"]:
        if (
            (escape and avg >= 0.7 or close and board() >= 0.85)
            and safe()["safe_n"] > 0
            and safe()["safe_cp"] > 0
            and x["d_a"] - safe()["safe_cp"] >= 100
        ):
            return "alternative also costly"
        return None
    if x["e_played"] < x["e_alt"] and x["d_p"] < x["d_a"] and expert() < 0.95:
        return None
    check = x["gives_check"]
    if check and board() >= 0.7:
        old, _, _ = recovery(x["fen_before"], x["uci"], None)
        if old >= 0:
            return "check before recovery"
        if safe()["safe_capture"] and paid():
            return "check over capture"
    if check and min(x["e_played"], x["d_p"]) >= 300 and avg >= 0.8 and paid():
        return "winning check"
    if x["e_accept_best"] and board() >= 0.7 and safe()["safe_capture"]:
        _, _, surplus = recovery(x["fen_before"], x["uci"], safe()["safe_uci"])
        if surplus > 0:
            return "deferred capture"
    if min(x["e_wgap"], x["d_wgap"], x["d_diff"]) >= 0 and (
        low >= 0.9 or (escape and not x["cap_val"] and avg >= 0.8 and x["e_wgap"] >= 5)
    ):
        return "clear advantage"
    if max(x["e_alt"], x["d_a"]) < 100 and expert() >= 0.95:
        if vote() >= 0.8 and (not x["cap_val"] or min(x["e_wgap"], x["d_wgap"]) > 0):
            return "approved offer"
        if recovery(x["fen_before"], x["uci"], None)[1] >= 0:
            return "balanced exchange"
    return None
