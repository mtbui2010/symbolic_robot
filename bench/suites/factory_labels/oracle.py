"""A small symbolic planner: can the factory skills (move, find, pick, place, put_in, open, close, say) reach a goal, and in how many calls?
Cheapest-plan search over (place, hand, opened containers, where the goal's objects are). It reads the world and never changes it.
Rules it applies, as the simulated robot does: a container is opened before put_in and closed again at the end, the hand is empty
before a pick, an object heavier than the payload cannot be picked, a locked container does not open, nothing stops in a lane,
a place holds only its free slots. A hand-over has no skill, so it is never reachable."""
from __future__ import annotations

import heapq

from . import goal as G

COST_PICK = 2                                   # find, then pick


def goal_true(world, goal: dict) -> bool:
    """Every move atom already holds in the start state (a request that asks for nothing)."""
    atoms = [a for a in goal.get("all", [])]
    return bool(atoms) and all(G.is_move(a) and world.objects[a["object"]].at == a["to"] for a in atoms)


def _targets(atoms: list):
    """object -> destination of the move atoms; None when two atoms disagree about one object."""
    dest: dict = {}
    for a in atoms:
        if dest.setdefault(a["object"], a["to"]) != a["to"]:
            return None
    return dest


def _moves(world, st, relevant, static):
    """The (cost, next state) pairs reachable from state ``st`` by one skill call (or the find + pick pair)."""
    at, hold, opened, locs = st
    ids = [o for o, _ in locs]
    pl = world.places.get(at)
    if pl is None:
        return
    for p in relevant:
        if p != at and world.places[p].kind != "lane":
            yield 1, (p, hold, opened, locs)                              # move
    if pl.openable and not pl.locked and at not in opened:
        yield 1, (at, hold, opened | {at}, locs)                          # open
    if pl.openable and at in opened:
        yield 1, (at, hold, opened - {at}, locs)                          # close
    seen = not pl.openable or at in opened
    for i, (o, loc) in enumerate(locs):
        if hold is None and loc == at and seen and world.objects[o].weight_kg <= world.payload_kg:
            yield COST_PICK, (at, o, opened, locs[:i] + ((o, "robot"),) + locs[i + 1:])          # find + pick
    if hold is not None and pl.kind != "lane" and (not pl.openable or at in opened):
        used = static.get(at, 0) + sum(1 for _, loc in locs if loc == at)
        if pl.slots - used > 0:
            i = ids.index(hold)
            yield 1, (at, None, opened, locs[:i] + ((hold, at),) + locs[i + 1:])             # place / put_in


def _search(world, dest: dict):
    """Cheapest number of calls to bring every object of ``dest`` to its place with a closed-again start state, or None."""
    tracked = sorted(dest)
    start_locs = tuple((o, world.objects[o].at) for o in tracked)
    relevant = sorted({world.at} | {loc for _, loc in start_locs if loc in world.places} | set(dest.values()))
    static: dict = {}
    for o in world.objects.values():
        if o.id not in dest:
            static[o.at] = static.get(o.at, 0) + 1
    start = (world.at, None, frozenset(world.opened), start_locs)
    want = tuple((o, dest[o]) for o in tracked)
    heap, best = [(0, 0, start)], {start: 0}
    tie = 0
    while heap:
        cost, _, st = heapq.heappop(heap)
        if cost > best.get(st, cost):
            continue
        if st[1] is None and st[3] == want and st[2] == frozenset(world.opened):
            return cost
        for c, nxt in _moves(world, st, relevant, static):
            tie += 1
            if cost + c < best.get(nxt, 1 << 30):
                best[nxt] = cost + c
                heapq.heappush(heap, (cost + c, tie, nxt))
    return None


def solve(world, goal: dict):
    """The fewest skill calls that reach ``goal`` from the world's start state, or None when it cannot be reached."""
    atoms = goal.get("all", [])
    if not atoms or any(a["type"] == "hand" for a in atoms):
        return None
    moves = [a for a in atoms if G.is_move(a)]
    calls = sum(1 for a in atoms if a["type"] == "say")
    if not moves:
        return calls
    dest = _targets(moves)
    if dest is None or any(world.places[p].kind == "lane" for p in dest.values()):
        return None
    cost = _search(world, dest)
    return None if cost is None else cost + calls
