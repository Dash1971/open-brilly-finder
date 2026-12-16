# SPDX-License-Identifier: AGPL-3.0-only
"""Add-only decision after the master classifier. Earlier badges never propagate."""

from math import isfinite


def consider(x, p):
    if x["h_net_elsewhere"] >= 0:
        return False
    loss = x.get("e_wloss")
    if loss is None or not isfinite(loss) or not 0 <= loss <= 5:
        return False
    if x["hang_age"] == 1:
        return (
            x["h_age"] in (1, 2)
            and bool(p)
            and x.get("game_id") not in (None, "")
            and p["game_id"] == x["game_id"]
            and p["ply"] == x["ply"] - 2
        )
    return (
        x["hang_age"] == 0
        and 0.5 <= x["s"] < 0.90
        and x["cap_val"] == 0
        and x["gives_check"] == 0
        and x["e_wgap"] >= 0
        and x["e_played"] >= 0
    )


def refine(award, reason, x, p, context, board_facts, settlement):
    """Lazy inputs allow the existing reviewer to reuse all engine work."""
    if award or reason != "base" or not consider(x, p):
        return award, reason
    a, m = context()
    if not (0 <= a <= 1 and 0 <= m <= 1):
        raise ValueError("Missing context scores")
    if min(a, m) < 0.60:
        return award, reason
    escape = board_facts()["z_safe_escape"]
    if not isfinite(escape):
        raise ValueError("Missing safe alternatives")
    if escape <= 0:
        return award, reason
    if x["hang_age"] == 1:
        if 0 <= p["s"] < 0.25 and x["cap_val"] == 0 and x["e_alt"] < 400:
            return True, "renewed"
        if x["s"] >= 0.5 and p["hang_is_moved"] == 1 and min(a, m) >= 0.75 and (a + m) / 2 >= 0.80:
            return True, "sustained"
    elif min(a, m) >= 0.75 and x["d_wgap"] >= 0 and x["d_diff"] >= 0:
        line = settlement()
        if not all(isfinite(line[k]) for k in ("t_take_best6", "t_take_payback")):
            raise ValueError("Missing acceptance line")
        if line["t_take_best6"] < 0 and line["t_take_payback"] > 6:
            return True, "delayed return"
    return award, reason
