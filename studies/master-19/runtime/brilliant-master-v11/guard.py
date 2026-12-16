# SPDX-License-Identifier: AGPL-3.0-only
"""Use the same engines and fitted trees. Decisions never feed into later raw scores."""

from math import isfinite

from followup import refine as prior_rules


def refine(award, reason, x, p, context, board_facts, settlement):
    if award or reason != "base" or not 0.5 <= x["s"] < 0.90:
        return award, reason
    if x["hang_age"] == 1:
        # Both continuation paths now require corroboration from the base score.
        return prior_rules(award, reason, x, p, context, board_facts, settlement)
    if x["hang_age"] != 0 or x["h_net_elsewhere"] >= 0:
        return award, reason
    if not all(
        isfinite(x[k]) for k in ("e_wloss", "e_wgap", "e_played", "e_alt", "d_a", "d_wgap", "d_diff")
    ):
        raise ValueError("Missing comparison evidence")
    if (
        not 0 <= x["e_wloss"] <= 5
        or x["e_played"] < 0
        or max(x["e_alt"], x["d_a"]) >= 100
        or min(x["e_wgap"], x["d_wgap"], x["d_diff"]) < 0
    ):
        return award, reason
    a, m = context()
    if not (0 <= a <= 1 and 0 <= m <= 1):
        raise ValueError("Missing context")
    if min(a, m) < 0.75:
        return award, reason
    escape = board_facts()["z_safe_escape"]
    if not isfinite(escape):
        raise ValueError("Missing safe alternatives")
    if escape > 0:
        t = settlement()
        if not all(isfinite(t[k]) for k in ("t_take_best6", "t_take_payback")):
            raise ValueError("Missing material line")
        if t["t_take_best6"] < 0 and t["t_take_payback"] > 6:
            return True, "lasting"
    return award, reason
