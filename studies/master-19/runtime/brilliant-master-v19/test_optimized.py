# SPDX-License-Identifier: AGPL-3.0-only
"""Run with python runtime/brilliant-master-v19/test_optimized.py."""

import json
import unittest
from unittest.mock import patch, MagicMock
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import chess
import chess.engine
from master19 import dependencies, verdicts, search, HERE
from firstpass import AdjacentDepth
from pack import pack, unpack


class TestReview(unittest.TestCase):
    def test_verdict_boundaries(self):
        p = json.loads((HERE / "policy19.json").read_text())
        x = dict(net=-2, e_alt=150)
        self.assertEqual(verdicts(0.599999, p, x), (False, False))
        self.assertEqual(verdicts(0.60, p, x), (False, True))
        self.assertEqual(verdicts(0.85, p, x), (True, True))
        self.assertEqual(verdicts(0.85, p, dict(x, net=-1)), (False, True))
        self.assertEqual(verdicts(0.85, p, dict(x, e_alt=151)), (False, True))

    def test_previous_turns(self):
        offers = {i: True for i in (1, 4, 5, 7, 9, 10, 11, 12)}
        rows = [
            ([1], (False, False)),
            ([9], (False, True)),
            ([11], (True, True)),
            ([12], (False, True)),
        ]
        self.assertEqual(dependencies(rows, offers), {5, 7, 9, 10, 12})
        self.assertFalse(dependencies([([1], (True, True))], offers))

    def test_cache_isolation(self):
        eng = object.__new__(search.ReviewEngine)
        with patch.object(search.SF, "search", return_value={}) as native:
            with self.assertRaisesRegex(ValueError, "abort"):
                with eng.game_cache():
                    for _ in range(2):
                        eng.search("fen", 1, ["a", "b"], nodes=10)
                    eng.search("fen", 1, ["b", "a"], nodes=10)
                    eng.search("fen", 2, ["a", "b"], nodes=10)
                    eng.search("fen", 1, ["a", "b"], nodes=11)
                    eng.search("other", 1, ["a", "b"], nodes=10)
                    self.assertEqual(native.call_count, 5)
                    raise ValueError("abort")
            self.assertIsNone(eng._results)
            with eng.game_cache():
                eng.search("fen", 1, ["a", "b"], nodes=10)
            self.assertEqual(native.call_count, 6)

    def test_parallel(self):
        eng = object.__new__(search.ReviewEngine)
        eng._helper = MagicMock()
        gate = Barrier(2, timeout=5)

        def fake(*key):
            gate.wait()
            return key

        eng._helper.search.side_effect = fake
        a, b = ("a", 2, None, 100000), ("b", 1, ("e2e4",), 45000)
        with (
            ThreadPoolExecutor(max_workers=1) as pool,
            patch.object(search.SF, "search", side_effect=fake) as primary,
            eng.game_cache(),
        ):
            eng._pool = pool
            self.assertEqual(eng.batch(a, b, None, a), [a, b, {}, a])
            self.assertEqual(eng.batch(b, a), [b, a])
            self.assertEqual(eng.search(*a), a)
            self.assertEqual(primary.call_count, 1)
            eng._helper.search.assert_called_once_with(*a)
        self.assertIsNone(eng._results)

    def test_compact(self):
        from score import probability

        for index in [0, 256]:
            tree = dict(
                f=[index, 0, 0],
                t=[0.25, 0, 0],
                v=[42.0, 0.123456789123, -0.2],
                l=[1, 0, 0],
                r=[2, 0, 0],
                leaf=[0, 1, 1],
            )
            source = dict(baseline=0.1, trees=[tree, tree, tree])
            for full in [False, True]:
                packed = pack(source, full)
                compact = unpack(packed, compact=True)
                for value in (0.1, 0.25, 0.25001):
                    values = [value] * (index + 1)
                    self.assertEqual(probability(source, values), probability(compact, values))

    def test_repetition_history(self):
        b = chess.Board()
        for move in ["g1f3", "g8f6", "f3g1", "f6g8"]:
            b.push_uci(move)
        with patch("chess.engine.SimpleEngine.analyse") as raw:
            fast = AdjacentDepth(chess.engine.SimpleEngine.__new__(chess.engine.SimpleEngine))
            for board in [b, b.copy(), chess.Board(b.fen())]:
                fast.analyse(board, chess.engine.Limit(depth=12), multipv=2, game=object())
            self.assertEqual(raw.call_count, 2)

    def test_packing(self):
        for index in [0, 255, 256, 450]:
            tree = dict(
                f=[index, 0, 0],
                t=[1.234567890123456, 0, 0],
                v=[0, 0.712345678901234, -2.9],
                l=[1, 0, 0],
                r=[2, 0, 0],
                leaf=[0, 1, 1],
            )
            src = dict(trees=[tree])
            data = pack(src)
            self.assertEqual(data[:4], b"OBF2" if index > 255 else b"OBF1")
            self.assertEqual(unpack(data), src)
            with self.assertRaises(ValueError):
                unpack(data[:-1])


if __name__ == "__main__":
    unittest.main()
