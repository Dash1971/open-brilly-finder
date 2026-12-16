# SPDX-License-Identifier: AGPL-3.0-only
"""Load the earlier detector only when its verdict can change an award."""

import chess.engine
from master18 import HERE, V7, FixedDepth, candidates
from pack import load_weights, read_asset, unpack


class AdjacentDepth(FixedDepth):
    """The post-move board is the next pre-move board for consecutive candidates.

    Store raw UCI results. controls.search converts scores to the current mover.
    The board's repetition history is part of the key. Instances last one game.
    """

    last = None

    def analyse(self, board, limit, **kwargs):
        if kwargs.keys() != {"multipv", "game"}:
            return super().analyse(board, limit, **kwargs)
        key = (board.root().fen(), tuple(board.move_stack), limit.depth, kwargs["multipv"])
        if self.last is None or self.last[0] != key:
            self.last = key, super().analyse(board, limit, **kwargs)
        return self.last[1]


class FirstPass:
    def __init__(self):
        self.engine = None

    def evaluate(self, game, side, *, required=None):
        if required is not None and not required:
            return set()
        if self.engine is None:
            root = HERE.parent
            self.models = [
                unpack(read_asset(root / "brilliant-master-v11" / (name + ".obf")), compact=True)
                for name in ("combined", "continuation")
            ]
            self.material = load_weights(root / "brilliant-master-v12" / "material.json")
            self.engine = chess.engine.SimpleEngine.popen_uci(str(V7 / "sf19/sf19"))
        rows = candidates(
            game, AdjacentDepth(self.engine), *self.models, self.material, side, required=required
        )
        return {r["ply"] for r in rows if r["brilliant"]}

    def quit(self):
        if self.engine is not None:
            self.engine.quit()
            self.engine = None
