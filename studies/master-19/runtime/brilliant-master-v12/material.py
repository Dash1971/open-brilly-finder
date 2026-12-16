# SPDX-License-Identifier: AGPL-3.0-only
"""Add-only initial-offer decisions on independent context and material evidence."""

from math import isfinite

from policy import CUTOFF
from score import probability


def candidate(x):
    return (
        x["hang_age"] == 0 and 0.50 <= x["s"] < CUTOFF and 0 <= x["e_wloss"] <= 5 and x["e_played"] >= 0
    )


def board_score(model, x):
    v = [x[k] for k in model["features"]]
    if not all(map(isfinite, v)):
        raise ValueError("Missing material input")
    return probability(model, v)


def rule(award, reason, x, a, m, score):
    if award or reason != "base" or not candidate(x):
        return award, reason
    if not (0 <= a <= 1 and 0 <= m <= 1) or not all(
        isfinite(x[k]) for k in ["d_p", "d_a", "d_diff", "d_wgap", "e_alt", "e_wgap"]
    ):
        raise ValueError("Missing verification")
    if x["d_p"] < 0 or x["d_a"] >= 9000:
        return award, reason
    if not isfinite(x["z_safe_escape"]):
        raise ValueError("Missing escape evidence")
    if x["z_safe_escape"] <= 0:
        return award, reason
    if x["h_net_elsewhere"] >= 0:
        if max(x["d_a"], x["e_alt"]) <= 0 and min(a, m) >= 0.85:
            return True, "counterplay"
        if x["s"] >= 0.80 and x["gives_check"]:
            return True, "forcing check"
    if max(x["e_alt"], x["d_a"]) >= 100 or min(x["d_diff"], x["d_wgap"], x["e_wgap"]) < 0:
        return award, reason
    if not all(isfinite(x[k]) for k in ("t_take_counter", "t_take_low", "z_safe_escape")):
        raise ValueError("Missing acceptance evidence")
    if x["t_take_counter"] < 0 and x["t_take_low"] <= -3:
        if x["cap_val"] > 0 and x["z_safe_escape"] > 0 and min(a, m) >= 0.75:
            return True, "capture cost"
        v = score()
        if not 0 <= v <= 1:
            raise ValueError("Invalid material score")
        if v >= 0.90:
            return True, "material"
    return award, reason
