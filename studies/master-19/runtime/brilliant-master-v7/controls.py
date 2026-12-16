# SPDX-License-Identifier: AGPL-3.0-only
"""Fixed-depth search adapter for the master study."""

import sys
from pathlib import Path
import chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-exchange-2026-11-22/code"))
import v6ref


def search(engine, b, color):
    # python-chess sends position startpos moves ... using the full pre-move stack.
    lines = engine.analyse(b, chess.engine.Limit(depth=12, time=0.5), multipv=2, game=object())
    out = []
    for line in lines:
        s = line["score"].pov(color)
        out.append((line["pv"][0].uci(), v6ref.score_cp(s.score(), s.mate())))
    return out, min(line["depth"] for line in lines)
