# SPDX-License-Identifier: AGPL-3.0-only
"""Build evidence from the board, the move and prior positions only."""

from master18 import controls, history, derive, search, facts, settlement
from evidence import cp
from sequence import gain
import chess


def eligible(boards, moves, cache):
    i = len(moves)
    b = boards[-1]
    cache[i] = history.offers(b)
    return max((v for a in cache[i].values() for v, r in a), default=0) > gain(
        boards[-2], moves[-1]
    )


def features(boards, moves, cache, record):
    i = len(moves)
    fen, u, roots, take, skip = record
    lines = max(roots.items(), key=lambda kv: (len(kv[1]), int(kv[0])))[1]
    before = [(v[1][0], cp(v[0])) for v in lines]
    after = min(
        (-cp(s[max(s, key=int)][0][0]), s[max(s, key=int)][0][1][0]) for s in [take, skip] if s
    )
    x = controls.v6ref.v6_features(boards[-3].fen() if i >= 2 else None, fen, u, before, after)
    x.update(history.features(boards, moves, cache, i))
    x.update(facts(boards, moves))
    x.update(derive(record))
    x.update(settlement(record))
    return x
