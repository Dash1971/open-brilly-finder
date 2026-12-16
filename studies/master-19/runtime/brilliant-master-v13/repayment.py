# SPDX-License-Identifier: AGPL-3.0-only
"""Detect costly indirect offers after testing short forced material recovery."""

import sys
from pathlib import Path

import chess

V7 = Path(__file__).resolve().parents[1] / "brilliant-master-v7"
sys.path.insert(0, str(V7))
from history import VALUE, exchange, offers


def gain(board, move):
    return (
        VALUE[board.piece_type_at(move.to_square) or 0]
        + int(board.is_en_passant(move))
        + (VALUE[move.promotion] - 1 if move.promotion else 0)
    )


def can_collect(board, cost):
    """Can the mover cover the remaining debt with a legal same-square exchange?"""
    return cost <= 0 or any(
        gain(board, m) >= cost and exchange(board, m) >= cost for m in board.generate_legal_captures()
    )


def covers(board, cost, capture):
    """The mover just replied to acceptance. Can the opponent avoid repayment?"""
    if board.is_check():
        # A mating line earns no material credit.
        counters = list(board.legal_moves)
        if not counters:
            return False
    elif capture:
        # The opponent can keep the current balance or start another exchange.
        if cost > 0:
            return False
        counters = board.generate_legal_captures()
    else:
        # A quiet move must create a winning material threat even against a pass,
        # and keep that threat after every legal defense.
        board.push(chess.Move.null())
        threat = can_collect(board, cost)
        board.pop()
        if not threat:
            return False
        counters = list(board.legal_moves)
        if not counters:
            return False
    for counter in counters:
        deficit = cost + gain(board, counter)
        if deficit <= 0:
            continue
        board.push(counter)
        paid = can_collect(board, deficit)
        board.pop()
        if not paid:
            return False
    return True


def repayment(board, cost):
    if cost <= 0:
        return True
    for answer in board.legal_moves:
        taken = gain(board, answer)
        board.push(answer)
        paid = covers(board, cost - taken, taken > 0)
        board.pop()
        if paid:
            return True
    return False


def unpaid(fen, uci):
    """At least one profitable acceptance lacks a short forced material recovery."""
    b = chess.Board(fen)
    move = b.parse_uci(uci)
    credit = gain(b, move)
    b.push(move)
    for ways in offers(b).values():
        for _, take in ways:
            cost = gain(b, take) - credit
            b.push(take)
            recovered = repayment(b, cost)
            b.pop()
            if not recovered:
                return True
    return False
