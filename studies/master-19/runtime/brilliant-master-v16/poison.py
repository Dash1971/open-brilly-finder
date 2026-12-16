# SPDX-License-Identifier: AGPL-3.0-only
"""Quietly leave an endangered piece when acceptance permits forced mate."""


def poisoned(x, board):
    if not (
        x["hang_age"] == 0
        and not x["hang_is_moved"]
        and 0.5 <= x["s"] < 0.8473998878508194
        and x["mat_total"] >= 20
    ):
        return False
    if x["cap_val"] or x["gives_check"] or not (9000 < x["e_acc"] < 10000):
        return False
    if not (
        0 <= x["e_wloss"] <= 10
        and x["e_played"] >= 0
        and x["d_p"] >= 0
        and max(x["e_alt"], x["d_a"]) < 9000
    ):
        return False
    # The opponent could already exchange on the target without losing material.
    # The piece can move and there is a way to avoid giving up material.
    if not (
        x["hang_see_before"] >= 0
        and x["hang_could_escape"]
        and x["z_safe_choices"] > 0
        and (x["hang_see_before"] == 0 or x["z_safe_escape"] > 0)
    ):
        return False
    # Demand a full piece unless both searches show limited alternatives.
    return (
        x["h_net_elsewhere"] < 0
        and (x["net"] <= -3 or max(x["e_alt"], x["d_a"]) < 100)
        and 0.5 <= board() <= 1
    )


def delayed(x, enrich):
    """A quiet move from a material deficit. Taking allows a longer forced mate."""
    return (
        not x["hang_is_moved"]
        and not x["cap_val"]
        and not x["gives_check"]
        and x["matdiff"] <= -3
        and x["s"] >= 0.40
        and x["e_played"] >= 0
        and x["e_alt"] < 9000
        and 9000 < x["e_acc"] < 9980
        and x["h_net_elsewhere"] < 0
        and enrich(False)["z_safe_escape"] > 0
    )


def major(x, enrich):
    """Strong counterplay despite a standing rook or queen offer."""
    if (
        not x["cap_val"]
        and not x["gives_check"]
        and x["hang_age"] == 0
        and x["s"] >= 0.4
        and x["matdiff"] <= 0
        and x["net"] <= -4
        and 9000 < x["e_acc"] < 10000
        and x["e_played"] < x["e_alt"] < 9000
    ):
        enrich(True)
        return x["z_safe_escape"] > 0 and x["t_take_payback"] > 2
    return False
