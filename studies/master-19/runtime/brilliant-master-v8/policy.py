# SPDX-License-Identifier: AGPL-3.0-only
"""Use only the current offer and the same player's immediately preceding turn."""

import math

CUTOFF = 0.8473998878508194


def decide(current, previous=None):
    """Return (award, reason). Both inputs use the original combined score, never adjusted awards."""
    s = current["s"]
    if not math.isfinite(s):
        raise ValueError("Missing combined score")
    base = bool(s >= CUTOFF)
    if (
        current["hang_age"] == 1
        and previous is not None
        and current.get("game_id") not in (None, "")
        and current["game_id"] == previous.get("game_id")
        and previous["ply"] == current["ply"] - 2
        and previous["n_hang"] == 1
    ):
        if (
            base
            and current["n_hang"] == 1
            and previous["hang_is_moved"] == 0
            and previous["s"] >= 0.5
            and previous["hang_see_before"] >= 2
        ):
            return False, "veto"
        loss = current.get("e_wloss")
        if (
            not base
            and current["h_net_elsewhere"] <= 0
            and previous["hang_is_moved"] == 1
            and previous["s"] >= CUTOFF
            and current["h_age"] == 1
            and current["hang_could_escape"] == 1
            and loss is not None
            and math.isfinite(loss)
            and loss <= 5
            and s >= 0.5
        ):
            return True, "add"
    return base, "base"


def classify(current, previous, experts):
    """Use lazy context scores. Do not reverse a veto or propagate adjusted scores."""
    award, reason = decide(current, previous)
    if (
        not award
        and reason == "base"
        and current["hang_age"] == 1
        and current["s"] >= 0.5
        and current["h_net_elsewhere"] <= 0
        and not (
            previous
            and previous["game_id"] == current["game_id"]
            and previous["ply"] == current["ply"] - 2
            and previous["hang_is_moved"] == 0
            and previous["s"] >= 0.5
            and previous["hang_see_before"] >= 2
        )
    ):
        a, m = experts()
        if a >= 0.95 and m >= 0.95:
            return True, "consensus"
    return award, reason
