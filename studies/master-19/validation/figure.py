# SPDX-License-Identifier: AGPL-3.0-only
"""Draw the two positions directly from the included game."""
import gzip
from pathlib import Path
import chess.pgn
import chess.svg

root = Path(__file__).resolve().parent
with gzip.open(root / "gallery.pgn.gz", "rt") as file:
    while game := chess.pgn.read_game(file):
        if game.headers["Link"].endswith("/185799384556"):
            break
    if not game:
        raise ValueError("Example game missing")
for ply, node in enumerate(game.mainline(), 1):
    if ply in (61, 63):
        board = node.board()
        if board.parse_san("gxh6") not in board.legal_moves:
            raise ValueError("Expected the rook to be available")
        svg = chess.svg.board(
            board, size=380, lastmove=node.move,
            arrows=[(chess.G7, chess.H6)],
            colors={"square light": "#f7eed9", "square dark": "#89ab9b",
                    "square light lastmove": "#f7d775", "square dark lastmove": "#e3b741"},
        )
        (root.parent / "figures" / f"ply-{ply}.svg").write_text(str(svg)+"\n")
