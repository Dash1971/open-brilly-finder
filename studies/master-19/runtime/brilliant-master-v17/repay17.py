# SPDX-License-Identifier: AGPL-3.0-only
"""Compare the same capture before an offer, after a pass, and after every acceptance."""

import sys
from pathlib import Path
import chess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brilliant-master-v16"))
from branches import passes, veto, derive, search_pair
from forcing import mate_in_one
from history import exchange, VALUE


def exchanges(board):
    """Same-value non-pawn exchanges, keyed by exact source and target."""
    return {
        r: exchange(board, r)
        for r in board.generate_legal_captures()
        if not r.promotion
        and board.piece_type_at(r.to_square) not in (None, chess.PAWN)
        and VALUE[board.piece_type_at(r.from_square)] == VALUE[board.piece_type_at(r.to_square)]
    }


def motifs(fen, uci):
    b = chess.Board(fen)
    m = b.parse_uci(uci)
    old = exchanges(b)
    b.push(m)
    threat = {}
    if not b.is_check():
        # A hypothetical pass tests whether the offer itself changed the exchange.
        b.push(chess.Move.null())
        threat = exchanges(b)
        b.pop()
    target = m.to_square
    takes = list(b.generate_legal_captures(to_mask=chess.BB_SQUARES[target]))
    if not takes:
        return dict(ways17=0, major17=0, equal17=0, promotion17=0, mate17=0, queen17=0)
    major = equal = promotion = True
    mate = queen = len(takes) >= 2
    clean_queen = False
    for take in takes:
        queen &= b.piece_type_at(take.from_square) != chess.PAWN
        b.push(take)
        free = {
            q: value
            for q, value in exchanges(b).items()
            if q.to_square != target
            and value >= 3
            and value == VALUE[b.piece_type_at(q.to_square)]
            and old.get(q, 0) <= 0
            and threat.get(q, 0) >= value
        }
        major &= any(value >= 5 for value in free.values())
        equal &= any(old.get(q) == 0 for q in free)
        caps = list(b.generate_legal_captures())
        promotion &= any(q.promotion and exchange(b, q) > 9 for q in caps)
        if mate:
            mate = mate_in_one(b)
        if queen:
            attacks = [q for q in caps if b.piece_type_at(q.to_square) == chess.QUEEN]
            queen = bool(attacks)
            clean_queen |= any(q.to_square != target and exchange(b, q) >= 9 for q in attacks)
        b.pop()
    return dict(
        ways17=len(takes),
        major17=int(major),
        equal17=int(equal),
        promotion17=int(promotion),
        mate17=int(mate),
        queen17=int(queen and clean_queen),
    )


def screen17(x):
    return (
        passes(x)
        and not x["hang_age"]
        and x["hang_is_moved"]
        and not x["promo"]
        and x["mat_total"] >= 30
        and x["matdiff"] <= 1
        and -25 <= x["e_played"] < 9000
        and x["e_alt"] < 9000
    )


def propose(x, expert):
    if not x["t_take_recap"]:
        if x["major17"]:
            return "exposed major piece"
        if (
            x["equal17"]
            and x["z_safe_escape"] > 0
            and x["cap_val"] > 0
            and (x["ways17"] == 1 or (x["e_played"] >= x["e_alt"] and x["j_p"] >= x["j_a"]))
        ):
            return "broken exchange"
        if (
            not x["gives_check"]
            and 200 <= x["e_played"] < x["e_alt"]
            and 200 <= x["j_p"] < x["j_a"]
        ):
            if x["promotion17"]:
                return "promotion after acceptance"
            if (
                x["mat_total"] >= 40
                and x["cap_val"] > 0
                and x["s"] >= 0.5
                and (x["z_safe_escape"] > 0 or x["cap_val"] >= 3)
                and expert() >= 0.90
            ):
                return "winning countercapture"
        if x["mate17"] and x["e_played"] > max(0, x["e_alt"]) and x["j_p"] > max(0, x["j_a"]):
            return "all captures allow mate"
    elif (
        x["queen17"]
        and x["z_safe_escape"] > 0
        and x["s"] >= 0.5
        and min(x["e_played"], x["j_p"]) >= 100
        and x["e_played"] > x["e_alt"]
        and x["j_p"] > x["j_a"]
    ):
        return "queen exposed on every capture"


def refine(award, reason, x, expert, enrich):
    if award or reason != "base" or not screen17(x):
        return award, reason
    enrich(True)
    if x["t_take_payback"] != 2 or veto(x["fen_before"], x["uci"]):
        return award, reason
    x.update(motifs(x["fen_before"], x["uci"]))
    if not any(x[k] for k in ("major17", "equal17", "promotion17", "mate17", "queen17")) and not (
        not x["t_take_recap"]
        and not x["gives_check"]
        and x["mat_total"] >= 40
        and x["cap_val"] > 0
        and x["s"] >= 0.5
        and 200 <= x["e_played"] < x["e_alt"]
    ):
        return award, reason
    if "j_p" not in x:
        x.update(derive(search_pair(x["fen_before"], x["uci"])))
    if -25 <= x["j_p"] < 9000 and x["j_a"] < 9000:
        result = propose(x, expert)
        if result:
            return True, result
    return award, reason
