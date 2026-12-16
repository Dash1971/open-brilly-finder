"""Offline second pass. Store only searches from the board, never labels or game continuations."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import csv
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import chess

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent / "brilliant-exchange-2026-11-22/code")
)
from engine_pass import NODES, SF
from extract_moves import offers


def search_one(args):
    fen, u = args
    b = chess.Board(fen)
    b.push_uci(u)
    targets = {o[0] for o in offers(b, not b.turn) if o[3] >= 2}
    take = []
    skip = []
    for m in b.legal_moves:
        (take if m.to_square in targets else skip).append(m.uci())
    after = b.fen()
    before, acc, dec = engine.batch(
        (fen, 2, None, 100000),
        (after, 1, tuple(take), 45000) if take else None,
        (after, 1, tuple(skip), 65000) if skip else None,
    )
    assert before and acc, (fen, u)
    return [fen, u, before, acc, dec]


class ReviewEngine(SF):
    """Keep the game cache on the calling thread. Each UCI process has one owner."""

    _results = None
    _pool = None
    _helper = None

    def __init__(self, workers=1):
        if workers not in (1, 2):
            raise ValueError("Use one or two engines")
        super().__init__()
        if workers == 2:
            self._pool = ThreadPoolExecutor(max_workers=1)

    def _other(self, key):
        if self._helper is None:
            self._helper = SF()
        return self._helper.search(*key)

    def batch(self, first, *others):
        """Overlap independent searches without changing any budget or engine setting."""
        cache = self._results
        if (
            self._pool is None
            or cache is None
            or first in cache
            or not any(k and k != first and k not in cache for k in others)
        ):
            return [self.search(*k) if k else {} for k in (first, *others)]
        future = self._pool.submit(self._other, first)
        try:
            rest = [self.search(*k) if k and k != first else {} for k in others]
        finally:
            cache[first] = future.result()
        return [cache[first]] + [cache[first] if k == first else x for k, x in zip(others, rest)]

    def close(self):
        if self._pool is not None:
            self._pool.shutdown(wait=True)
            self._pool = None
        for worker in (self._helper, self):
            if worker is not None and worker.p.poll() is None:
                worker.cmd("quit")
                worker.p.wait(timeout=5)

    @contextmanager
    def game_cache(self):
        if self._results is not None:
            raise RuntimeError("This worker already has an active game")
        self._results = {}
        try:
            yield
        finally:
            self._results = None

    def search(self, fen, multipv=1, searchmoves=None, nodes=NODES):
        if self._results is None:
            return super().search(fen, multipv, searchmoves, nodes)
        # SF resets its state before every search. Preserve the complete FEN,
        # original root order, MultiPV and node limit, even on transpositions.
        moves = None if searchmoves is None else tuple(searchmoves)
        key = (fen, multipv, moves, nodes)
        if key not in self._results:
            self._results[key] = super().search(fen, multipv, moves, nodes)
        return self._results[key]


def init(workers=1):
    global engine
    engine = ReviewEngine(workers)


def shutdown():
    global engine
    if "engine" in globals():
        engine.close()
        del engine


def eligible(r):
    return float(r["net"]) < 0 and float(r["played_cp"]) >= -150 and float(r["wc_loss"]) < 20
