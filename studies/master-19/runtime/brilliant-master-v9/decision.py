# SPDX-License-Identifier: AGPL-3.0-only
"""Refine first-time offers. Keep the raw score for the player's next turn."""

import math

CUTOFF = 0.8473998878508194


def eligible(x):
    return x["hang_age"] == 0 and 0.50 <= x["s"] < 0.90


def decide(x, a, m):
    if not eligible(x):
        raise ValueError("Requires an eligible offer")
    if not all(math.isfinite(v) for v in (a, m)):
        raise ValueError("Missing context score")
    if not math.isfinite(x["d_wgap"]):
        raise ValueError("Missing alternative search")
    if x["s"] >= CUTOFF:
        if max(a, m) < 0.70 and x["d_wgap"] <= 0:
            return False, "alternative"
        return True, "base"
    moved = x["hang_is_moved"] == 1
    if min(a, m) < (0.85 if moved else 0.88):
        return False, "base"
    if not all(math.isfinite(x[k]) for k in ("z_safe_escape", "d_p", "d_a", "d_diff", "e_wgap")):
        raise ValueError("Missing comparison evidence")
    if x["z_safe_escape"] <= 0 or x["d_a"] >= 9000:
        return False, "base"
    clear = x["d_wgap"] >= 0 and x["d_diff"] >= 0
    if x["cap_val"] == 0 and x["gives_check"] == 0 and (clear or x["d_p"] >= 300):
        return True, "quiet"
    if min(a, m) >= 0.88 and x["h_net_elsewhere"] < 0:
        best = moved and clear and x["e_wgap"] >= 0 and x["d_p"] >= 0
        winning = x["d_p"] >= 300 and (x["cap_val"] == 0 or x["d_p"] >= 400 or x["d_wgap"] >= 0)
        if best or winning:
            return True, "verified"
    return False, "base"
