# SPDX-License-Identifier: AGPL-3.0-only
"""Additional decisions for initial offers. Only board and search facts enter the rule."""

import sys
from functools import lru_cache
from math import isfinite
from pathlib import Path

from material import board_score
from policy import CUTOFF
from repayment import unpaid

HERE = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def model():
    directory = str(HERE.parent / "brilliant-master-v11")
    if directory not in sys.path:
        sys.path.insert(0, directory)
    from pack import load_weights

    return load_weights(HERE / "offer.json")


def offer(x):
    y = dict(x, j_alt=(x["e_alt"] + x["alt_cp"]) / 2, j_avg=(x["e_played"] + x["played_cp"]) / 2)
    return board_score(model(), y)


def eligible13(x):
    return x["hang_age"] == 0 and 0.5 <= x["s"] < CUTOFF and x["e_played"] >= 0 and x["mat_total"] >= 20


def root_rate(history, uci):
    last = [h[0][1][0] for h in history.values() if h][-5:]
    if not last:
        raise ValueError("Missing independent root search")
    return last.count(uci) / len(last)


def refine13(x, a, m, board, expert, root):
    if not eligible13(x):
        return None
    if not (
        0 <= a <= 1
        and 0 <= m <= 1
        and all(
            isfinite(x[key])
            for key in (
                "d_a",
                "d_p",
                "e_wloss",
                "d_diff",
                "d_wgap",
                "e_wgap",
                "z_safe_escape",
                "t_take_best6",
            )
        )
    ):
        raise ValueError("Missing tactical comparison")
    if x["d_a"] >= 9000 or x["d_p"] < 0:
        return None
    avg = (a + m + x["s"]) / 3
    low = min(a, m)
    escape = x["z_safe_escape"]
    lead = min(x["d_p"], x["e_played"])
    safe = max(x["d_a"], x["e_alt"])
    close = x["e_wloss"] <= 5
    check = x["gives_check"]
    capture = x["cap_val"] > 0
    clear = min(x["e_wgap"], x["d_wgap"], x["d_diff"]) >= 0
    lasting = x["t_take_best6"] < 0

    def debt():
        return unpaid(x["fen_before"], x["uci"])

    if x["hang_is_moved"]:
        if clear and (low >= 0.9 or (escape > 0 and not capture and avg >= 0.8 and x["e_wgap"] >= 5)):
            return "clear advantage"
        if check and lead >= 300 and avg >= 0.8 and not debt():
            return "winning check"
        if lasting and x["d_diff"] >= 0 and x["s"] >= 0.7 and debt() and root() == 0:
            return "hidden cost"
        return None
    # Trading a full piece already provides compensation. Require strong evidence of a sacrifice.
    value = expert()
    if not 0 <= value <= 1:
        raise ValueError("Invalid conditional offer score")
    if x["cap_val"] >= 3 and value < 0.90:
        return None
    major = x["hang_type"] >= 4
    if major and x["net"] <= -3 and lead >= 400 and avg >= 0.75:
        return "major piece"
    if close and escape >= 2 and x["hang_see_before"] <= 0 and avg >= 0.7:
        return "new exposure"
    if (
        close
        and x["d_wgap"] >= -5
        and escape > 0
        and x["h_net_elsewhere"] < 0
        and low >= 0.75
        and (capture or safe < 100)
        and debt()
    ):
        return "unpaid"
    if (
        (escape > 0 or avg >= 0.8)
        and x["net"] <= -2
        and ((x["e_alt"] < 100 and avg >= 0.8) or (safe <= 0 and board() >= 0.75))
        and debt()
    ):
        return "costly defense"
    if escape > 0 and safe < 100 and x["z_run"] > 0 and board() >= 0.7:
        return "exchange sequence"
    if close and lasting and x["net"] <= -3 and board() >= 0.85:
        return "lasting cost"
    if min(x["e_alt"], x["d_a"]) >= 200 and escape >= 2 and x["s"] >= 0.75 and root() >= 0.8:
        return "stable choice"
    if value >= 0.975 and major and not x["z_run"] and lead >= 300:
        return "winning major offer"
    if value >= 0.95 and not check and not capture and lead >= 400 and (escape > 0 or debt()):
        return "winning quiet offer"
    if close and value >= 0.975 and capture:
        return "indirect capture"
    if escape > 0 and close and value >= 0.95 and x["net"] <= -3 and lasting:
        return "persistent offer"
    return None
