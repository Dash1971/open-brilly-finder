#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Replay selected candidates and export causal offer history and tactical features.

Usage: python history.py games.pgn master.csv history.csv.gz --workers 2
Only game_id, ply, uci and fen_before are read from candidate rows. Annotations,
ratings, results and future moves are never used in feature computation.
"""

import argparse
import csv
import gzip
import io
import multiprocessing as mp
import re
from collections import defaultdict
from pathlib import Path

import chess
import chess.pgn

VALUE = (0, 1, 3, 3, 5, 9, 100)


def exchange(b, m):
    """Same-square static exchange with the least valuable legal recapturer."""
    sq = m.to_square
    gain = VALUE[b.piece_type_at(sq) or 1]
    if m.promotion:
        gain += VALUE[m.promotion] - 1
    b.push(m)
    try:
        reply = min(
            b.generate_legal_moves(to_mask=chess.BB_SQUARES[sq]),
            key=lambda x: VALUE[b.piece_type_at(x.from_square)],
            default=None,
        )
        return gain - (max(0, exchange(b, reply)) if reply else 0)
    finally:
        b.pop()


def offers(b):
    """Keep each legal way to win at least two points on a non-pawn."""
    result = defaultdict(list)
    for m in b.generate_legal_moves(to_mask=b.occupied_co[not b.turn] & ~b.pawns):
        gain = exchange(b, m)
        if gain >= 2:
            result[m.to_square].append((gain, m))
    return result


def threats(b):
    """List profitable captures by target and attacker."""
    return [
        (m.to_square, m.from_square, gain)
        for m in b.generate_legal_captures()
        if (gain := exchange(b, m)) > 0
    ]


def acceptance(b, sq, ways):
    """Quantify compensation after each acceptance. Fork counts are geometric."""
    results = []
    for _, m in ways:
        b.push(m)
        try:
            caps = threats(b)
            regain = max((g for _, _, g in caps), default=0)
            other = max((g for t, _, g in caps if t != sq), default=0)
            checks, fewest, fork = 0, 20, 0
            targets = b.occupied_co[not b.turn] & ~b.pawns
            for reply in b.legal_moves:
                pt = b.piece_type_at(reply.from_square)
                b.push(reply)
                if b.is_check():
                    checks += 1
                    fewest = min(fewest, b.legal_moves.count())
                if pt in (chess.PAWN, chess.KNIGHT):
                    hit = b.attacks_mask(reply.to_square) & targets
                    if hit.bit_count() >= 2:
                        fork = max(fork, 2 if pt == chess.PAWN else 1)
                b.pop()
            results.append((regain, other, checks, fewest, fork, int(b.is_check())))
        finally:
            b.pop()
    # Include the least forcing acceptance rather than assuming a cooperative opponent.
    return (
        max(r[0] for r in results),
        max(r[1] for r in results),
        min(r[2] for r in results),
        max(r[3] for r in results),
        min(r[4] for r in results),
        max(r[5] for r in results),
    )


def features(boards, moves, cache, i):
    """boards[j] is the position after j plies. Only indices <= i are accessed."""

    def get(j):
        if j not in cache:
            cache[j] = offers(boards[j])
        return cache[j]

    b, prev, move = boards[i], boards[i - 1], moves[i - 1]
    offered = get(i)
    if not offered:
        raise ValueError(f"No qualifying offer at ply {i}: {b.fen()}")
    top = max(offered, key=lambda t: (max(g for g, _ in offered[t]), b.piece_type_at(t)))
    gain = max(g for g, _ in offered[top])
    cap = VALUE[prev.piece_type_at(move.to_square) or 0] + int(prev.is_en_passant(move))
    f = {}
    # Follow the piece through successive turns even when it changes squares.
    # A promotion begins a new history. Castling maps each rook back to its file.
    ages = {}
    for sq in offered:
        j, old, age = i, sq, 0
        while j >= 3:
            step = moves[j - 1]
            if step.to_square == old:
                if step.promotion:
                    break
                old = step.from_square
            elif boards[j - 1].is_castling(step) and old in (3, 5, 59, 61):
                target = (step.from_square + step.to_square) // 2
                if old == target:
                    old += 2 if old % 8 == 5 else -3
            j -= 2
            if old not in get(j):
                break
            age += 1
        ages[sq] = age
    f["age"] = ages[top]
    f["youngest"] = min(ages.values())
    f["new_count"] = sum(a == 0 for a in ages.values())
    f["new_loss"] = max((g - cap for t in offered if not ages[t] for g, _ in offered[t]), default=0)
    f["moved_loss"] = max((g - cap for g, _ in offered.get(move.to_square, [])), default=0)
    f["other_loss"] = max(
        (g - cap for t in offered if t != move.to_square for g, _ in offered[t]), default=0
    )
    prior = get(i - 2) if i >= 3 else {}
    f["removed_count"] = len(set(prior) - set(offered))
    f["prior_gain"] = max((g for t in prior for g, _ in prior[t]), default=0)
    ways = offered[top]
    now = acceptance(b, top, ways)
    old_sq = move.from_square if move.to_square == top else top
    if prev.is_castling(move) and top == (move.from_square + move.to_square) // 2:
        old_sq += 2 if top % 8 == 5 else -3
    if ages[top]:
        old = acceptance(boards[i - 2], old_sq, prior[old_sq])
        previous_attackers = {m.from_square for _, m in prior[old_sq]}
    else:
        old, previous_attackers = (0, 0, 0, 20, 0, 0), set()
    current = {m.from_square for _, m in ways}
    f["new_attackers"] = len(current - previous_attackers)
    f["lost_attackers"] = len(previous_attackers - current)
    f["acceptor_moved"] = int(i >= 2 and moves[i - 2].to_square in current)
    for name, new, earlier in zip(
        ("regain", "elsewhere", "checks", "min_replies", "fork", "in_check"), now, old
    ):
        f[name] = new
        f[name + "_change"] = new - earlier if ages[top] else 0
    f["new_mate"] = int(now[3] == 0 and old[3] > 0)
    f["net_after_regain"] = now[0] + cap - VALUE[b.piece_type_at(top)]
    f["net_elsewhere"] = now[1] + cap - gain

    # If the opponent passed, which material threats would be new?
    before = threats(prev)
    after = []
    if not b.is_check():
        b.push(chess.Move.null())
        after = threats(b)
        b.pop()
    prior_targets = {t for t, _, _ in before}
    f["new_threat"] = max((g for t, _, g in after if t not in prior_targets), default=0)
    f["mover_threat"] = max((g for t, a, g in after if a == move.to_square), default=0)
    f["offered_threat"] = max((g for t, a, g in after if a == top), default=0)
    f["threat_delta"] = max((g for _, _, g in after), default=0) - max(
        (g for _, _, g in before), default=0
    )
    f["threat_balance"] = cap + f["new_threat"] - gain
    f["attacked_acceptor"] = max((g for t, _, g in after if t in current), default=0)
    f["direct_counter"] = int(any(t in current and a == move.to_square for t, a, _ in after))
    f["prior_piece_gain"] = max((g for _, a, g in before if a == old_sq), default=0)
    f["attackers_delta"] = (
        b.attackers_mask(b.turn, top).bit_count() - prev.attackers_mask(b.turn, old_sq).bit_count()
    )
    f["defenders_delta"] = (
        b.attackers_mask(not b.turn, top).bit_count()
        - prev.attackers_mask(not b.turn, old_sq).bit_count()
    )
    return {"h_" + name: value for name, value in f.items()}


def replay(item):
    gid, text, selected = item
    game = chess.pgn.read_game(io.StringIO(text))
    if not game or game.errors:
        raise ValueError(f"Could not parse game {gid}")
    boards, moves, cache, rows = [game.board()], [], {}, []
    stop = max(selected)
    for i, move in enumerate(game.mainline_moves(), 1):
        board = boards[-1].copy(stack=False)
        if i in selected:
            uci, fen = selected[i]
            if board.fen() != fen or uci != move.uci():
                raise ValueError(f"PGN/candidate mismatch for {gid} ply {i}")
        moves.append(move)
        board.push(move)
        boards.append(board)
        if i in selected:
            rows.append(dict(game_id=gid, ply=i, **features(boards, moves, cache, i)))
        if i == stop:
            break
    return rows


def tasks(pgn, selected):
    text = pgn.read_text(encoding="utf-8-sig")
    for game in re.split(r"(?m)(?=^\[Event )", text):
        link = re.search(r'(?m)^\[Link ".*/(\d+)"\]', game)
        if link and (gid := link.group(1)) in selected:
            yield gid, game, selected.pop(gid)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pgn", type=Path)
    p.add_argument("candidates", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = p.parse_args()
    selected = defaultdict(dict)
    with args.candidates.open() as file:
        for row in csv.DictReader(file):
            group = selected[row["game_id"]]
            ply = int(row["ply"])
            if ply in group:
                raise ValueError("Duplicate game and ply in candidate file")
            group[ply] = row["uci"], row["fen_before"]
    total = sum(map(len, selected.values()))
    written = 0
    with mp.Pool(args.workers) as pool, gzip.open(args.output, "wt", newline="") as file:
        for n, rows in enumerate(pool.imap(replay, tasks(args.pgn, selected), chunksize=8), 1):
            if written == 0 and rows:
                writer = csv.DictWriter(file, fieldnames=list(rows[0]))
                writer.writeheader()
            if rows:
                writer.writerows(rows)
                written += len(rows)
            if n % 1000 == 0:
                print(n, "games,", written, "rows", flush=True)
    if not total or written != total:
        raise ValueError(f"Replayed {written} of {total} requested candidates")
    print(f"{written} rows exported to {args.output}")
