"""Use board and engine evidence from a player's previous turn and current alternatives."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brilliant-master-v7"))
import math

from evidence import w
from rescue import rescue
from score import passes, probability

PRIOR = [
    "net",
    "cap_val",
    "hang_is_moved",
    "hang_see",
    "hang_age",
    "hang_see_before",
    "hang_could_escape",
    "opp_prev_cap",
    "threat_gain",
    "threat_mate1",
    "pre_capture_gain",
    "acc_regain",
    "acc_net2_min",
    "qs_net6",
    "h_new_count",
    "h_age",
    "wc_alt",
    "wc_played",
    "wc_gain_vs_alt",
    "wc_loss",
    "rank",
    "e_acc",
    "e_dec",
    "e_wpenalty",
    "e_wgap",
    "e_played",
    "e_acc_net4",
    "e_alt_net",
    "r_cp",
]


def context(x, p):
    """p is exactly two plies earlier, or empty if there was no candidate there."""
    out = {}

    def val(key):
        v = p.get(key)
        return v if v is not None and math.isfinite(v) else -10001

    out["c_prior"] = int(bool(p))
    for k in PRIOR:
        out["c_prev_" + k] = val(k)
    out["c_net2"] = x["net"] + (p.get("cap_val", 0) - x["opp_prev_cap"] if p else 0)
    out["c_lost2"] = out["c_net2"] - p.get("opp_prev_cap", 0)
    out["c_recoup2"] = out["c_net2"] - x["net"] + x["qs_net6"]
    out["c_change2"] = out["c_net2"] - p.get("net", 0)
    out["c_increment"] = x["net"] + x["hang_see_prev"]
    out["c_recoup_change"] = x["qs_net6"] - p.get("qs_net6", 0)
    out["c_material_after"] = x["net"] + x["matdiff"]
    out["c_accept_delta"] = w(x["e_acc"]) - w(val("e_acc")) if val("e_acc") > -10001 else 0
    out["c_decline_delta"] = w(x["e_dec"]) - w(val("e_dec")) if val("e_dec") > -10001 else 0
    out["c_swing"] = x["wc_best"] - p.get("wc_played", x["wc_best"])
    out["c_gain"] = w(x["e_played"]) - w(x["r_cp"])
    out["c_fast_gain"] = x["wc_played"] - w(x["r_cp"])
    out["c_save_delta"] = w(x["r_cp"]) - w(val("r_cp")) if val("r_cp") > -10001 else 0
    out["c_change"] = x["wc_gain_vs_alt"] - p.get("wc_gain_vs_alt", 0)
    out["c_loss"] = max(x["wc_loss"], x["e_wloss"])
    out["c_advantage"] = min(x["wc_gain_vs_alt"], x["e_wgap"])
    out["c_avg_loss"] = (x["wc_loss"] + x["e_wloss"]) / 2
    out["c_avg_gain"] = (x["wc_gain_vs_alt"] + x["e_wgap"]) / 2
    out["c_avg_played"] = (x["wc_played"] + w(x["e_played"])) / 2
    out["c_avg_alt"] = (x["wc_alt"] + w(x["e_alt"])) / 2
    out["c_disagreement"] = abs(x["wc_played"] - w(x["e_played"]))
    out["c_acc_loss"] = min(x["e_acc_net2"], x["e_acc_net4"]) - x["net"]
    return out


def consensus(models, x, previous):
    """Compute both context scores, running missing safe-alternative searches lazily."""
    if not passes(x):
        return 0.0, 0.0
    p = (
        previous
        if previous and previous["game_id"] == x["game_id"] and previous["ply"] == x["ply"] - 2
        else {}
    )
    for row in (x, p):
        if row and passes(row) and not math.isfinite(row.get("r_cp", math.nan)):
            row.update(rescue(row["fen_before"], row["uci"]))
    features = {**x, **context(x, p)}
    result = []
    for tag in ("a", "m"):
        m = models[tag]
        v = [float(features[k]) for k in m["features"]]
        if not all(map(math.isfinite, v)):
            raise ValueError("Incomplete contextual features")
        result.append(probability(m["trees"], v))
    return tuple(result)
