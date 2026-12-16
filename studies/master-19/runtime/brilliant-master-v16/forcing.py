# SPDX-License-Identifier: AGPL-3.0-only
"""Prove a checking sacrifice mates in exactly three, against every first reply."""

import chess


def mate_in_one(b):
    for move in b.legal_moves:
        if b.gives_check(move):
            b.push(move)
            mate = b.is_checkmate()
            b.pop()
            if mate:
                return True
    return False


def forced_mate_in_two(b):
    # Allow quiet threats as well as checks. A trivial mate in one here is excluded.
    if mate_in_one(b):
        return False
    for m in b.legal_moves:
        b.push(m)
        works = not b.is_game_over()
        for answer in b.legal_moves:
            b.push(answer)
            wins = mate_in_one(b)
            b.pop()
            if not wins:
                works = False
                break
        b.pop()
        if works:
            return True
    return False


def uniform(fen, uci):
    b = chess.Board(fen)
    move = b.parse_uci(uci)
    b.push(move)
    if not b.is_check():
        return False
    taken = False
    for r in b.legal_moves:
        taken |= r.to_square == move.to_square
        b.push(r)
        works = forced_mate_in_two(b)
        b.pop()
        if not works:
            return False
    return taken


def candidate(x):
    return (
        x["hang_age"] == 0
        and x["hang_is_moved"] == 1
        and x["gives_check"] == 1
        and x["played_cp"] == x.get("e_played") == 9980
        and x["e_alt"] < 9000
        and uniform(x["fen_before"], x["uci"])
    )
