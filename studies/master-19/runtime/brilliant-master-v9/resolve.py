"""Compare a move with the best alternative under separate fixed-node searches."""

import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-master-v7"))
import search


def analyze(args):
    fen, uci = args
    board = chess.Board(fen)
    alt = [m.uci() for m in board.legal_moves if m.uci() != uci]
    board.push_uci(uci)
    if not hasattr(search, "engine"):
        search.init()
    played, other = search.engine.batch(
        (board.fen(), 1, None, 285000),
        (fen, 1, tuple(alt), 165000) if alt else None,
    )
    return [fen, uci, played, other]
