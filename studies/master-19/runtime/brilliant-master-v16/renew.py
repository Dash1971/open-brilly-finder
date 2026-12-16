# SPDX-License-Identifier: AGPL-3.0-only
"""The piece placed at risk last turn is voluntarily left there again."""


def renewed(x, p, facts):
    if not (
        x["hang_age"] == 1
        and x["h_age"] == 1
        and not x["hang_is_moved"]
        and 0.5 <= x["s"] < 0.8473998878508194
        and x["mat_total"] >= 20
        and p is not None
        and x.get("game_id") not in (None, "")
        and p["game_id"] == x["game_id"]
        and p["ply"] == x["ply"] - 2
        and p["n_hang"] == 1
        and x["h_net_elsewhere"] <= -2
    ):
        return False
    if not (
        0 <= x["e_wloss"] <= 10
        and x["e_played"] >= 0
        and x["e_alt"] < 9000
        and facts()["z_safe_escape"] > 0
    ):
        return False
    # After a direct sacrifice, declining the same piece is still best.
    if p["hang_is_moved"]:
        return x["e_accept_best"] == 0
    # For a stationary major piece require a new cost or a new mating threat on acceptance.
    return (
        p["s"] < 0.5
        and x["hang_type"] >= 4
        and not x["cap_val"]
        and (p["h_net_elsewhere"] >= 0 or (9000 < x["e_acc"] < 10000 and p.get("e_acc", 10000) <= 9000))
    )
