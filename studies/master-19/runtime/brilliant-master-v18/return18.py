# SPDX-License-Identifier: AGPL-3.0-only
"""Second offers and defensive sacrifices with immediate returns on another square."""

from pathlib import Path
import sys
import chess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brilliant-master-v17"))
from repay17 import VALUE, exchange, passes, veto, derive, search_pair

from history import offers
from forcing import mate_in_one


def proof(fen, uci):
    b = chess.Board(fen)
    b.push_uci(uci)
    squares = set(offers(b))
    captures = [m for m in b.legal_moves if m.to_square in squares]
    if not captures:
        return False
    for r in captures:
        b.push(r)
        ok = mate_in_one(b)
        b.pop()
        if not ok:
            return False
    return True


def returns(fen, uci):
    """Test all legal captures of the offered piece, including unfavorable ones."""
    b = chess.Board(fen)
    profitable = {r.to_square for r in b.generate_legal_captures() if exchange(b, r) > 0}
    m = b.push_uci(uci)
    takes = list(b.generate_legal_captures(to_mask=1 << m.to_square))
    rook = minor = queen = bool(takes)
    for take in takes:
        b.push(take)
        clean = [
            r
            for r in b.generate_legal_captures()
            if r.to_square != m.to_square
            and not r.promotion
            and exchange(b, r) == VALUE[b.piece_type_at(r.to_square) or 1]
        ]
        queen &= any(
            b.piece_type_at(r.to_square) == chess.QUEEN
            and b.piece_type_at(r.from_square) == chess.QUEEN
            for r in clean
        )
        quiet = [q for q in clean if not b.gives_check(q)]
        rook &= any(b.piece_type_at(q.to_square) == chess.ROOK for q in quiet)
        minor &= any(
            b.piece_type_at(q.to_square) in (chess.BISHOP, chess.KNIGHT)
            and not (chess.between(q.from_square, q.to_square) & chess.BB_SQUARES[m.from_square])
            and q.to_square not in profitable
            for q in quiet
        )
        b.pop()
    return dict(rook18=int(rook), minor18=int(minor), queen18=int(queen))


def eligible(x, p):
    if not passes(x) or not (-25 <= x["e_played"] and x["e_alt"] < 9000):
        return False
    if x["hang_age"] == 1:
        return (
            x["e_played"] < 9000
            and p is not None
            and x.get("game_id") not in (None, "")
            and p["game_id"] == x["game_id"]
            and p["ply"] == x["ply"] - 2
            and x["s"] >= 0.1
        )
    return (
        x["hang_age"] == 0
        and x["hang_is_moved"]
        and x["matdiff"] <= 1
        and not x["promo"]
        and x["net"] <= -2
    )


def continuing(x, p):
    played = x["e_played"]
    both = played >= 0 and played > x["e_alt"] and x["j_p"] >= x["j_a"]
    if both:
        if (
            p["cap_val"] >= 3
            and x["h_age"] <= 3
            and x["s"] >= 0.5
            and not x["cap_val"]
            and x["net"] <= -2
            and x["matdiff"] <= 2
            and (x["matdiff"] <= 1 or x["opp_last_cap"] >= 3)
        ):
            return "offer after a trade"
        if (
            9000 < x["e_acc"] < 10000
            and (x["s"] >= 0.2 or x["cap_val"] >= 3)
            and x["cap_val"] > 0
            and max(x["opp_last_cap"], p["cap_val"]) >= 3
            and x["z_safe_escape"] > 0
            and p["s"] < 0.25
        ):
            return "new mating reply"
        if (
            x["s"] >= 0.2
            and p["s"] < 0.5
            and p["net"] < 0
            and x["h_new_attackers"] > 0
            and x["net"] <= -2
            and x["h_age"] == 1
            and x["t_take_payback"] > 2
            and (x["cap_val"] >= 3 or x["e_acc"] > 9000)
        ):
            return "different attacker"
    if (
        x["h_age"] == 1
        and (9000 < p.get("e_acc", 0) < 10000 or x["prior18"])
        and x["net"] <= min(p["net"], -2)
        and x["s"] >= 0.25
    ):
        if (
            x["e_acc"] < 9000
            and (played >= x["e_alt"] or x["j_p"] >= x["j_a"] + 100)
            and (not x["e_accept_best"] or x["matdiff"] < 0)
        ):
            return "mate no longer forced"
        if (
            9000 < x["e_acc"] < 10000
            and not x["cap_val"]
            and x["moved_type"] > 1
            and played > x["e_alt"]
            and x["s"] >= 0.4
            and x["z_safe_escape"] > 0
        ):
            return "maintained mating threat"
    if (
        x["s"] >= 0.2
        and max(x["e_alt"], x["j_a"]) <= -50
        and p["s"] < 0.25
        and x["net"] <= -2
        and x["h_age"] <= 2
        and x["matdiff"] <= 1
        and max(played, x["j_p"]) <= 100
    ):
        return "defensive renewal"
    if (
        x["h_age"] == 1
        and p["hang_is_moved"]
        and p["h_net_elsewhere"] <= -2
        and not x["e_accept_best"]
        and x["matdiff"] <= 0
        and max(played, x["j_p"], x["e_alt"], x["j_a"]) <= 100
        and x["z_safe_escape"] > 0
        and x["t_take_payback"] > 6
        and x["h_net_elsewhere"] <= -2
        and not x["cap_val"]
    ):
        return "sustained deficit"


def direct(x):
    preferred = x["e_played"] > x["e_alt"] and x["j_p"] > x["j_a"]
    level = max(x["e_played"], x["j_p"]) <= 50
    if (
        x["s"] >= 0.5
        and x["rook18"]
        and x["moved_type"] == 4
        and x["cap_val"] > 0
        and preferred
        and (x["gives_check"] or level or (x["net"] <= -4 and not x["e_accept_best"]))
    ):
        return "rook countercapture"
    if (
        x["s"] >= 0.5
        and x["minor18"]
        and x["gives_check"]
        and x["z_safe_escape"] > 0
        and x["moved_type"] in (2, 3)
        and x["e_accept_best"]
    ):
        return "check and deflection"
    if (
        x["z_safe_escape"] > 0
        and x["cap_val"] > 0
        and level
        and x["t_take_secure4"] > 0
        and 0 <= x["t_take_net2"] <= 3
        and max(x["e_alt"], x["j_a"]) <= (-50 if x["s"] >= 0.5 else -100)
    ):
        return "drawing countercapture"
    if (
        x["queen18"]
        and x["gives_check"]
        and x["cap_val"] >= 3
        and x["z_safe_escape"] > 0
        and preferred
    ):
        return "queen deflection"


def longer(x):
    if (
        x["s"] < 0.6
        or x["z_safe_escape"] <= 0
        or x["h_net_elsewhere"] >= 0
        or x["t_take_payback"] <= 2
        or x["mat_total"] < 30
    ):
        return
    if (
        9000 < x["e_played"] < 10000
        and 9000 < x["j_p"] < 10000
        and 9000 < x["e_acc"] < 10000
        and x["j_a"] < 9000
    ):
        return "forced mate instead of material"
    if x["mat_total"] < 40 or not (-25 <= x["j_p"] < 9000 and x["j_a"] < 9000):
        return
    if x["s"] >= 0.8 and max(abs(x[k]) for k in ("e_played", "e_alt", "j_p", "j_a")) <= 50:
        return "balanced long sacrifice"
    if (
        x["moved_type"] in (4, 5)
        and x["cap_val"] > 0
        and 200 <= x["e_played"] < x["e_alt"]
        and 200 <= x["j_p"] < x["j_a"]
    ):
        return "winning major piece offer"


def refine(award, reason, x, p, enrich):
    if award or reason != "base" or not eligible(x, p):
        return award, reason
    enrich(True)
    if not x["hang_age"]:
        if x["t_take_payback"] == 2:
            if x["t_take_recap"]:
                return award, reason
        elif not (
            x["s"] >= 0.6
            and x["z_safe_escape"] > 0
            and x["h_net_elsewhere"] < 0
            and x["mat_total"] >= 30
        ):
            return award, reason
        if veto(x["fen_before"], x["uci"]):
            return award, reason
        if x["t_take_payback"] == 2:
            x.update(returns(x["fen_before"], x["uci"]))
    else:
        x["prior18"] = int(proof(p["fen_before"], p["uci"]))
    if "j_p" not in x:
        x.update(derive(search_pair(x["fen_before"], x["uci"])))
    extra = None
    if not x["hang_age"] and x["t_take_payback"] > 2:
        extra = longer(x)
    elif -25 <= x["j_p"] < 9000 and x["j_a"] < 9000 and x["e_played"] < 9000:
        extra = continuing(x, p) if x["hang_age"] else direct(x)
    return (True, extra) if extra else (award, reason)
