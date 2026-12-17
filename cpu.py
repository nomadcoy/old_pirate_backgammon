# -*- coding: utf-8 -*-
"""OLD PIRATE GAMMON — CPU (Old Pirate Bot).

Heurística simples de posição: corrida por pips, blots expostos, pontos
fechados e capturas. Não conhece Flask/Socket.IO; trabalha só com o Game.
"""

from __future__ import annotations

import game as gm
from game import RuleError, _apply, _max_use, _single_moves, pip_count, sign_of


def _turn_moves(points, bar, player, remaining, used, best):
    moves = []
    seen_dice = set()
    max_die_only = None
    if best == 1 and used == 0:
        usable = {d for d in set(remaining) if _single_moves(points, bar, player, d)}
        if len(usable) > 1:
            max_die_only = max(usable)
    rem = remaining
    for i, die in enumerate(rem):
        if die in seen_dice:
            continue
        seen_dice.add(die)
        if max_die_only is not None and die != max_die_only:
            continue
        for frm, to in _single_moves(points, bar, player, die):
            np, nb = _apply(points, bar, player, frm, to)
            nd = tuple(sorted(rem[:i] + rem[i + 1:]))
            if used + 1 + _max_use(np, nb, player, nd) == best:
                moves.append((frm, to, die, np, nb, nd))
    return moves


def _sequences(points, bar, player, remaining, used, best):
    if used >= best or not remaining:
        return [((), points, bar)]
    moves = _turn_moves(points, bar, player, remaining, used, best)
    if not moves:
        return [((), points, bar)]
    out = []
    for frm, to, die, np, nb, nd in moves:
        for rest, fp, fb in _sequences(np, nb, player, nd, used + 1, best):
            out.append((((frm, to),) + rest, fp, fb))
    return out


def evaluate(points, own_bar: int, opp_bar: int, player: int) -> float:
    opp = 1 - player
    my_pips = pip_count(points, own_bar, player)
    opp_pips = pip_count(points, opp_bar, opp)
    s = sign_of(player)
    blots = 0
    made = 0
    for i in range(1, 25):
        v = points[i] * s
        if v == 1:
            blots += 1
            if i not in gm.HOME[player]:
                blots += 0.5
        elif v >= 2:
            made += 1
    return (opp_pips - my_pips) - 7.0 * blots + 1.0 * made


def choose_move(g):
    """Escolhe o próximo lance do jogador da vez (ou None)."""
    player = g.turn
    if g.phase != "moving" or not g._legal:
        return None
    opp_bar = g.bar[1 - player]
    base_points = tuple(g.points)
    base_bar = g.bar[player]
    best_val = None
    best_mv = None
    seen = set()
    for frm, to, die in g._legal:
        key = (frm, to)
        if key in seen:
            continue
        seen.add(key)
        np, nb = _apply(base_points, base_bar, player, frm, to)
        rem = list(g.remaining)
        rem.remove(die)
        rem = tuple(sorted(rem))
        rel = _max_use(np, nb, player, rem)
        for _seq, fp, fb in _sequences(np, nb, player, rem, 0, rel):
            val = evaluate(fp, fb, opp_bar, player)
            if best_val is None or val > best_val:
                best_val = val
                best_mv = (frm, to)
    return best_mv


def _pip_diff(g, player: int) -> int:
    opp = 1 - player
    my = pip_count(g.points, g.bar[player], player)
    op = pip_count(g.points, g.bar[opp], opp)
    return op - my


def should_double(g) -> bool:
    player = g.turn
    if g.phase != "to_roll" or g.crawford or g.game_over:
        return False
    if g.cube["owner"] not in (None, player) or g.cube["value"] >= 8:
        return False
    lead = _pip_diff(g, player)
    threshold = 20 if g.cube["value"] <= 2 else 30
    return lead >= threshold


def accept_double(g, player: int) -> bool:
    lead = _pip_diff(g, player)
    offered = g.cube["value"] * 2
    limit = 18 + offered * 3
    return lead >= -limit
