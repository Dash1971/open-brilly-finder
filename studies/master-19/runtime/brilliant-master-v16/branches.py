# SPDX-License-Identifier: AGPL-3.0-only
"""Inspect alternative ways to accept, decline, or repeat a sacrifice."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / f"brilliant-master-v{i}") for i in (15, 13, 7)]
from clearance import clearance, eligible
from desperado import veto
from duel import derive, search_pair
from forcing import candidate
from poison import delayed, major, poisoned
from promotion import deferred_promotion
from renew import renewed
from score import passes


def secondary(x):
    if x["mat_total"] < 40 or x["e_alt"] >= 9000:
        return None
    if (
        9000 < x["e_acc"] < 10000
        and x["e_played"] < 9000
        and x["e_alt"] - x["e_played"] <= 100
        and (x["e_alt"] <= 0 or x["e_played"] >= 150)
    ):
        return "mate on acceptance"
    if x["moved_type"] == 2 and x["matdiff"] <= 1 and 200 <= x["e_played"] < x["e_alt"]:
        return "winning knight"
    if (
        x["net"] <= -3
        and x["matdiff"] + x["net"] <= 0
        and x["e_accept_best"]
        and 200 <= x["e_played"] < x["e_alt"]
    ):
        return "lasting deficit"
    if x["matdiff"] == 0 and abs(x["e_played"]) <= 50:
        return "balanced offer"


def refine(award, reason, x, p, board, expert, pair, enrich):
    if award or reason != "base" or not passes(x):
        return award, reason
    if delayed(x, enrich):
        return True, "delayed mate"
    if x["hang_age"] > 0:
        if renewed(x, p, lambda: enrich(False)):
            return True, "renewed offer"
        return award, reason
    if not x["hang_is_moved"]:
        if major(x, enrich):
            return True, "major piece counterplay"
        if poisoned(x, board):
            return True, "poisoned piece"
        if (
            x["s"] >= 0.50
            and x["mat_total"] >= 40
            and x["h_net_elsewhere"] < 0
            and 0 <= x["e_played"] < x["e_alt"] < 9000
            and x["e_accept_best"]
            and 200 <= x["d_p"] < x["d_a"]
            and (x["z_safe_escape"] > 0 or (x["cap_val"] > 0 and x["z_trade"] < x["z_payoff"]))
            and (x["matdiff"] + x["net"] < 0 or x["cap_val"] > 0)
        ):
            enrich(True)
            if expert() >= 0.90:
                return True, "winning indirect"
        return award, reason
    if deferred_promotion(x):
        return True, "promotion cost"
    extra = secondary(x)
    mate = candidate(x)
    if not (mate or eligible(x) or extra) or veto(x["fen_before"], x["uci"]):
        return award, reason
    if mate:
        return True, "uniform mate in three"
    if eligible(x):
        if x["z_payoff"] <= -2 and x["z_best_payoff"] >= 0 and x["z_safe_escape"] > 0:
            return True, "different acceptances"
        if clearance(x["fen_before"], x["uci"]):
            return True, "queen clearance"
    if extra:
        enrich(True)
        if extra == "lasting deficit":
            if x["t_take_payback"] > 6:
                if "j_p" not in x:
                    x.update(derive(search_pair(x["fen_before"], x["uci"])))
                if 200 <= x["j_p"] < x["j_a"] < 9000 and (
                    x["j_actual_delta"] <= -3
                    or (
                        x["j_actual_delta"] <= 0
                        and not x["promo"]
                        and x["h_net_elsewhere"] <= -3
                        and x["matdiff"] + x["net"] < 0
                    )
                ):
                    return True, extra
            return award, reason
        if x["t_take_payback"] > 2 and x["z_safe_escape"] > 0 and expert() >= 0.95:
            if "j_p" not in x:
                x.update(derive(search_pair(x["fen_before"], x["uci"])))
            if x["j_a"] < 9000:
                if (
                    extra == "mate on acceptance"
                    and x["j_a"] - x["j_p"] <= 100
                    and (
                        (x["e_alt"] <= 0 and x["j_a"] <= 0 and x["j_p"] >= -25)
                        or min(x["e_played"], x["j_p"]) >= 150
                    )
                ):
                    return True, extra
                if extra == "winning knight" and x["j_p"] >= 200:
                    return True, extra
                if (
                    extra == "balanced offer"
                    and x["j_p"] >= -25
                    and x["j_p"] > x["j_a"]
                    and board() >= 0.65
                    and pair() >= 0.70
                ):
                    return True, extra
    return award, reason
