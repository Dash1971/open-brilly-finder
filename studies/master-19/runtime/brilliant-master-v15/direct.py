# SPDX-License-Identifier: AGPL-3.0-only
"""Re-evaluate direct offers after the established master detector."""

import sys
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-master-v13"))
from math import isfinite

from desperado import veto
from duel import derive, search_pair
from mating import direct, refine
from score import probability

HERE = Path(__file__).resolve().parent


@cache
def model():
    directory = str(HERE.parent / "brilliant-master-v11")
    if directory not in sys.path:
        sys.path.insert(0, directory)
    from pack import load_weights

    return load_weights(HERE / "direct.json")


def need(award, reason, x):
    return (
        not award
        and reason == "base"
        and direct(x)
        and 0.5 <= x["s"] < 0.8473998878508194
        and x["mat_total"] >= 20
        and x["e_played"] >= 0
        and x["e_alt"] < 9000
    )


def learned(x):
    m = model()
    if "j_p" in m["features"] and "j_p" not in x:
        x.update(derive(search_pair(x["fen_before"], x["uci"])))
    values = [x[k] for k in m["features"]]
    if not all(map(isfinite, values)):
        raise ValueError("Missing direct sacrifice evidence")
    return probability(m, values)


def rescore(award, reason, x, pair, board, expert):
    if reason != "base" or not direct(x):
        return award, reason
    if (award or need(award, reason, x)) and veto(x["fen_before"], x["uci"]):
        return (False, "trapped piece") if award else (award, reason)
    if not need(award, reason, x):
        return refine(award, reason, x)
    if x["d_p"] < 0 or x["d_a"] >= 9000:
        return award, reason
    if (
        x["matdiff"] <= 1
        and x["mat_total"] >= 40
        and x["t_take_payback"] > 2
        and min(x["d_p"], x["e_played"]) >= 250
        and x["e_played"] < x["e_alt"]
        and x["d_p"] < x["d_a"]
        and board() >= 0.8
        and expert() >= 0.95
        and (x["z_safe_escape"] > 0 or board() >= 0.9)
    ):
        return True, "winning alternative"
    if (
        x["mat_total"] >= 40
        and x["matdiff"] <= 0
        and x["s"] >= 0.70
        and board() >= 0.70
        and x["cap_val"] > 0
        and (x["e_played"] >= x["e_alt"] or x["d_p"] >= x["d_a"] or x["t_take_payback"] > 6)
        and pair() >= 0.8
    ):
        return True, "matched sacrifice"
    return award, reason
