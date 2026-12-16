"""Causal board-only facts about outstanding exchanges, new targets and compensation."""

import csv
import gzip
import io
import sys
from collections import defaultdict
from pathlib import Path

import chess
import chess.pgn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brilliant-master-v7"))
from history import VALUE, exchange, offers, tasks


def gain(b, m):
    return (
        VALUE[b.piece_type_at(m.to_square) or 0]
        + int(b.is_en_passant(m))
        + (VALUE[m.promotion] - 1 if m.promotion else 0)
    )


def threats(b):
    return {
        (m.from_square, m.to_square): v for m in b.generate_legal_captures() if (v := exchange(b, m)) > 0
    }


def position(b):
    return {s: VALUE[b.piece_type_at(s)] for s in chess.scan_forward(b.occupied)}


def facts(boards, moves):
    b, prev = boards[-1], boards[-2]
    move = moves[-1]
    cap = gain(prev, move)
    now = offers(b)
    sq = max(now, key=lambda t: (max(v for v, m in now[t]), b.piece_type_at(t)))
    v = max(g for g, m in now[sq])
    ml = cap - v
    moved = sq == move.to_square
    origin = move.from_square if moved else sq
    orig = prev.piece_type_at(origin)
    x = {}
    # Value the whole recent exchange rather than only the last capture.
    delta = 0
    active = True
    chain = cap
    seq = cap
    last = move.to_square
    captures = 0
    for n in range(1, 7):
        ok = len(moves) > n
        m = moves[-1 - n] if ok else None
        old = boards[-2 - n] if ok else None
        cv = gain(old, m) if m else 0
        g = cv * (-1 if n % 2 else 1)
        delta += g
        if active and cv:
            chain += g
            captures += 1
        else:
            active = False
        if m and m.to_square == last and cv:
            seq += g
        else:
            last = -1
        if n <= 4:
            x[f"d{n}"] = delta
            x[f"net{n}"] = ml + delta
            x[f"cap{n}"] = cv
            x[f"check{n}"] = int(ok and boards[-1 - n].is_check())
        if n == 2:
            x["previous_moved"] = int(m is not None and m.to_square == origin)
    x.update(run=captures, run_net=chain - v, run_gained=chain, chain_net=seq - v, chain=seq)
    # Compare every payoff after acceptance against captures available before the offer.
    own = threats(prev)
    prior = max(own.values(), default=0)
    if b.is_check():
        passed = {}
    else:
        b.push(chess.Move.null())
        passed = threats(b)
        b.pop()
    on = max(passed.values(), default=0)
    x["offered_cost"] = v
    x["old_available"] = ml - prior
    x["pass_net"] = ml + on
    x["other_pass"] = max((g for (a, t), g in passed.items() if a != sq), default=0) + ml
    x["threat_num"] = len(passed)
    x["piece_at_risk"] = VALUE[orig]
    x["pre_take_offered"] = max((g for (a, t), g in own.items() if a == origin), default=0)
    x["hung_attack"] = len(
        set(b.attacks(sq)) & set(chess.scan_forward(b.occupied_co[b.turn] & ~b.pawns))
    )
    x["attacker_pinned"] = int(any(b.is_pinned(b.turn, m.from_square) for _, m in now[sq]))
    x["loose"] = int(not b.is_attacked_by(not b.turn, sq))
    x["from_king"] = chess.square_distance(sq, b.king(not b.turn))
    x["mover_cover"] = int(sq in b.attacks(move.to_square))
    x["piece_protected"] = int(bool(b.attackers(not b.turn, sq)))
    x["defender_left"] = int(sq in prev.attacks(move.from_square))
    x["enemy_before"] = len(prev.attackers(b.turn, origin))
    x["friendly_before"] = len(prev.attackers(not b.turn, origin))
    x["hung_captured"] = int(b.piece_type_at(sq) == prev.piece_type_at(move.to_square))
    # Is a saving move possible that neither concedes the target nor exposes another piece?
    best = -100
    n = 0
    safe_origin = 0
    same = 0
    for m in prev.legal_moves:
        if m == move:
            continue
        take = gain(prev, m)
        prev.push(m)
        other = offers(prev)
        loss = take - max([g for moveset in other.values() for g, _ in moveset] + [0])
        prev.pop()
        best = max(best, loss)
        if loss >= 0:
            n += 1
            if m.from_square == origin:
                safe_origin += 1
            if m.to_square == move.to_square:
                same += 1
    x.update(safe_choices=n, safe_escape=safe_origin, safe_capture=same, opportunity=best - ml)
    results = []
    for g, m in now[sq]:
        take = gain(b, m)
        acceptor = VALUE[b.piece_type_at(m.from_square)]
        covered = bool(b.attackers(b.turn, m.from_square))
        b.push(m)
        replies = threats(b)
        recover = max(replies.values(), default=0)
        elsewhere = max((u for (a, t), u in replies.items() if t != sq), default=0)
        before = max(
            (u for (a, t), u in replies.items() if t != sq and any(k[1] == t for k in own)), default=0
        )
        threat = max(
            (u for (a, t), u in replies.items() if t != sq and any(k[1] == t for k in passed)), default=0
        )
        won = max((u for (a, t), u in replies.items() if t != sq and a == move.to_square), default=0)
        rec = max((u for (a, t), u in replies.items() if t == sq), default=0)
        check = max(
            (
                u
                for (a, t), u in replies.items()
                if b.gives_check(chess.Move(a, t)) and b.piece_type_at(a) != 1
            ),
            default=0,
        )
        net = cap - take + recover
        results.append(
            {
                "payoff": net,
                "trade": net - prior,
                "run_pay": net + chain - cap,
                "chain_pay": net + seq - cap,
                "obvious": cap - take + threat,
                "next": cap - take + before,
                "uncovered": cap - take + elsewhere,
                "by_mover": cap - take + won,
                "recapture": cap - take + rec,
                "rec_gain": rec,
                "check_gain": cap - take + check,
                "checking": int(b.is_check()),
                "accepted_by": acceptor,
                "covered": int(covered),
                "new_gain": recover - on,
                "excess": elsewhere - rec,
                "compensation": elsewhere - g,
                "reply_count": len(replies),
                "same_as_threat": int(threat > 0 and threat == recover),
                "same_as_before": int(before > 0 and before == recover),
            }
        )
        b.pop()
    x.update(min(results, key=lambda r: r["payoff"]))
    x["best_payoff"] = max(r["payoff"] for r in results)
    return {"z_" + k: val for k, val in x.items()}


def generate(pgn, source):
    selected = defaultdict(dict)
    with open(source) as f:
        for r in csv.DictReader(f):
            if float(r["net"]) < 0 and float(r["played_cp"]) >= -150 and float(r["wc_loss"]) < 20:
                selected[r["game_id"]][int(r["ply"])] = r
    for gid, text, entries in tasks(Path(pgn), selected):
        game = chess.pgn.read_game(io.StringIO(text))
        boards, moves = [game.board()], []
        for i, m in enumerate(game.mainline_moves(), 1):
            b = boards[-1].copy(stack=False)
            if i in entries:
                assert b.fen() == entries[i]["fen_before"] and m.uci() == entries[i]["uci"]
            b.push(m)
            boards.append(b)
            moves.append(m)
            if i in entries:
                yield dict(game_id=gid, ply=i, **facts(boards, moves))
            if i == max(entries):
                break
    assert not selected
