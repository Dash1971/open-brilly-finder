# SPDX-License-Identifier: AGPL-3.0-only
import chess
from extract_moves import VAL, offers

def base_feats(r):
    """board-only part of features.build"""
    f = {}
    hang = [o for o in r['offers'] if o[3] > 0]; top = max(hang, key=lambda o: (o[3], o[1]))
    bo = {o[0]: o for o in (r['before_offers'] or [])}
    mover = chess.WHITE if r['color'] == 'w' else chess.BLACK
    f['net'] = r['cap_val'] - top[3]; f['hang_see'] = top[3]; f['hang_type'] = top[1]; f['hang_attacker'] = top[2]
    f['hang_is_moved'] = int(top[0] == r['to_sq'])
    f['hang_already_attacked'] = int(top[0] != r['to_sq'] and top[0] in bo)
    f['hang_already_hanging'] = int(top[0] != r['to_sq'] and top[0] in bo and bo[top[0]][3] > 0)
    f['before_hang_max'] = max([o[3] for o in bo.values()], default=0) if r['before_offers'] is not None else -1
    f['n_hang'] = len(hang); f['hang_sum'] = sum(o[3] for o in hang); f['n_capturable'] = len(r['offers'])
    f['moved_type'] = r['moved_type']; f['cap_val'] = r['cap_val']; f['gives_check'] = int(r['gives_check']); f['in_check'] = int(r['in_check_before'])
    f['promo'] = r['promo'] or 0; f['matdiff'] = r['mat_own'] - r['mat_opp']; f['mat_total'] = r['mat_own'] + r['mat_opp']; f['mat_own'] = r['mat_own']
    f['opp_prev_cap'] = r['opp_prev_cap_val']; f['recapture'] = int(r['recapture']); f['n_legal'] = r['n_legal']; f['n_replies'] = r['n_replies']
    b = chess.Board(r['fen_before']); played = chess.Move.from_uci(r['uci']); alt = []
    for m in list(b.legal_moves):
        if m == played: continue
        cv = VAL[b.piece_type_at(m.to_square)] if b.piece_at(m.to_square) else (1 if b.is_en_passant(m) else 0)
        b.push(m)
        alt.append(99 if b.is_checkmate() else cv - max([o[3] for o in offers(b, mover)], default=0))
        b.pop()
    f['alt_best_net'] = max(alt, default=-99); f['alt_safe_frac'] = (sum(1 for v in alt if v >= 0) / len(alt)) if alt else 0
    f['alt_n_better_net'] = sum(1 for v in alt if v > f['net'])
    return f
