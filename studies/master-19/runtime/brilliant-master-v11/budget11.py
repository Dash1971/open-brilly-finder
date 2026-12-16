# SPDX-License-Identifier: AGPL-3.0-only
"""Eliminate comparisons that cannot affect either detector."""

from math import isfinite


def needs_deep(x, scores, cutoff):
    # Called only for an eligible first offer. The policy before V9 is the raw cutoff here.
    a, m = scores
    if not all(isfinite(v) and 0 <= v <= 1 for v in scores):
        raise ValueError("Invalid context scores")
    if x["s"] >= cutoff:
        return max(a, m) < 0.70
    if min(a, m) >= (0.85 if x["hang_is_moved"] else 0.88):
        return True
    return (
        min(a, m) >= 0.75
        and x["h_net_elsewhere"] < 0
        and 0 <= x["e_wloss"] <= 5
        and x["e_played"] >= 0
        and x["e_alt"] < 100
        and x["e_wgap"] >= 0
    )
