# SPDX-License-Identifier: AGPL-3.0-only
"""Assessment of material at risk and whether the offer has changed."""


def context(x, prior):
    def q(k):
        return x[k]

    z = {}
    # Material still at risk after a recapture and the previous exchange.
    for k in ("net", "qs_net2", "qs_net4", "qs_net6", "z_payoff", "t_take_secure2", "t_take_best6"):
        v = q(k)
        z[k + "_trade"] = v + q("z_run_gained") - q("cap_val")
        z[k + "_balance"] = v + q("matdiff")
        z[k + "_cost"] = v - q("qs_own_before6")
    z["sac_change"] = q("net") + q("origin_offered_prev_see")
    z["new_loss"] = q("net") + q("hang_see_prev")
    z["debt"] = min(0, q("matdiff")) + q("net")
    z["take_return"] = max(q("t_take_secure2"), q("qs_net4"), q("z_payoff"))
    z["recapture_gap"] = q("z_payoff") - q("z_recapture")
    z["free_move"] = q("z_payoff") - q("qs_net2")
    z["alternate_cost"] = q("net") - q("alt_net")
    z["accept_cost"] = q("e_acc") - q("e_alt")
    z["decline_cost"] = q("e_dec") - q("e_alt")
    z["safe_value"] = max(q("e_alt"), q("played_cp_before")) if q("e_alt_net") >= 0 else -10000
    z["top_margin"] = q("e_best") - q("e_alt")
    z["played_floor"] = min(
        q("played_cp_before") if q("rank") != 3 else q("played_cp"), q("played_cp")
    )
    z["score_consensus"] = q("played_cp_before") - q("played_cp") if q("rank") != 3 else -10000
    z["safe_concession"] = q("e_alt") if q("e_alt_net") >= 0 else -10000
    z["accept_mate"] = int(9000 < q("e_acc") < 10000)
    z["already_won"] = int(q("e_alt") >= 400)
    z["forced_sac"] = int(q("z_safe_choices") == 0)
    z["changed_target"] = int(q("h_new_attackers") > 0 and q("h_age") > 0)
    # Never pass a future move or an award as input.
    z["prior"] = int(prior is not None)
    for k in (
        "net",
        "cap_val",
        "hang_is_moved",
        "gives_check",
        "h_age",
        "qs_net4",
        "z_payoff",
        "e_acc",
        "e_dec",
        "e_played",
        "e_alt",
        "e_wloss",
        "e_first_rate",
        "e_accept_best",
        "t_take_payback",
        "t_take_secure2",
    ):
        z["last_" + k] = prior[k] if prior else 0
        z["delta_" + k] = q(k) - prior[k] if prior else 0
    return {"c_" + k: v for k, v in z.items()}
