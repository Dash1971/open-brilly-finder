# SPDX-License-Identifier: AGPL-3.0-only
"""Compare forced mates after normalizing their perspectives to the same turn."""


def direct(x):
    return x["hang_age"] == 0 and x["hang_is_moved"] == 1


def slower(x):
    return direct(x) and x.get("e_alt", 0) > 9000 and x["e_played"] <= x["e_alt"]


def forcing(x):
    """The played move spends one mating move before the after-position search.

    A mate score of 9990 after the move means mate-in-two before playing it.
    Alternatives start at the original position. A one-step difference is a tie.
    """
    if not (direct(x) and 0.5 <= x["s"] < 0.8473998878508194 and x["mat_total"] >= 20):
        return False
    if not (x["gives_check"] or x["threat_mate1"]):
        return False
    played, alt = x["e_played"], x["e_alt"]
    if not (9000 < alt < played <= 9990 and played == x.get("d_p") and alt == x.get("d_a")):
        return False
    if x["t_take_late"] >= 0:
        return False
    # Require a safer mating route or a sacrifice despite being down material.
    if min(x["e_alt_net"], x["d_anet"]) < 0 and x["matdiff"] >= 0:
        return False
    # Discount elementary mate-in-two ties except when offering the queen.
    return played < 9990 or played - 10 > alt or x["hang_type"] == 5


def refine(award, reason, x):
    if award and slower(x):
        return False, "slower mate"
    if not award and reason == "base" and forcing(x):
        return True, "forcing mate"
    return award, reason
