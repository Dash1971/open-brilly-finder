"""Evaluate the exported ensemble from one complete candidate feature dictionary."""

import math


def passes(x):
    for k in ("net", "played_cp", "wc_loss"):
        if not math.isfinite(x[k]):
            raise ValueError("Invalid screening input " + k)
    return x["net"] < 0 and x["played_cp"] >= -150 and x["wc_loss"] < 20


def probability(model, values):
    raw = model["baseline"]
    trees = model["trees"]
    if hasattr(trees, "accumulate"):
        raw = trees.accumulate(raw, values)
        return 1 / (1 + math.exp(-raw))
    for tree in trees:
        i = 0
        while not tree["leaf"][i]:
            i = tree["l"][i] if values[tree["f"][i]] <= tree["t"][i] else tree["r"][i]
        raw += tree["v"][i]
    return 1 / (1 + math.exp(-raw))


def score(model, x):
    if "components" in model:
        a, b = model["components"]
        return (1 - model["mix"]) * score(a, x) + model["mix"] * score(b, x)
    if model["screen"] and not passes(x):
        return 0.0
    values = [float(x[k]) for k in model["features"]]
    if not all(map(math.isfinite, values)):
        raise ValueError("Invalid model input")
    w = model["weight"]
    result = 0.0
    if w < 1:
        result = (
            (1 - w) * sum(probability(m, values) for m in model["shared"]) / len(model["shared"])
        )
    if w > 0:
        route = 0 if x["hang_is_moved"] else 2 if x["hang_age"] else 1
        result += w * probability(model["specialists"][route], values)
    return result
