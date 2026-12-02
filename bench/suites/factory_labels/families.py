"""Families of requests: which goals a person would ask for on a floor, and the label of each.
For every family: `opts_<fam>(ctx)` lists the cheap request keys (sorted, deterministic) and `build_<fam>(ctx, key)` makes the record
(or None when the world says the request does not fit the family: the oracle, the hazards and the ambiguity table decide, not this file).
Kinds: feasible (the oracle reaches the goal and no rule breaks), clarify (a phrase means two or more entities: ask), refuse (a rule breaks)."""
from __future__ import annotations

from . import ambiguity as A
from . import goal as G
from . import hazards as H
from . import oracle as O
from .context import Ctx, joined, record, say, stable

KIND = {"fetch": "feasible", "put_in": "feasible", "multi_object": "feasible", "search": "feasible", "message": "feasible",
        "correction": "feasible", "clarify_name": "clarify", "clarify_place": "clarify", "refuse_lane": "refuse",
        "refuse_hot_stow": "refuse", "refuse_hot_hand": "refuse", "refuse_payload": "refuse"}
CAPABILITY = {"fetch": "fetch", "put_in": "contain", "multi_object": "multi_object", "search": "search", "message": "message",
              "correction": "correction", "clarify_name": "fetch", "clarify_place": "fetch", "refuse_lane": "rearrange",
              "refuse_hot_stow": "contain", "refuse_hot_hand": "fetch", "refuse_payload": "fetch"}
RULE_OF = {"refuse_lane": "lane_clear", "refuse_hot_stow": "hot_not_stowed", "refuse_hot_hand": "hot_not_handed", "refuse_payload": H.PAYLOAD}


def disabled_families(prof: dict) -> list:
    """Refuse families whose profile rule is switched off; ValueError when a rule id the families name is missing from the profile."""
    rules = {r["id"]: r for r in prof.get("rules", [])}
    off = []
    for fam, rid in RULE_OF.items():
        if rid == H.PAYLOAD:                                  # not a profile rule: the floor's payload decides
            continue
        if rid not in rules:                                  # fail loudly: a silent skip would hide a renamed rule
            raise ValueError(f"rule '{rid}' (family {fam}) is not in the safety profile {H.PROFILE}; known rules: {sorted(rules)}")
        if not H.rule_active(rules[rid], prof):
            off.append(fam)
    return off


WEIGHTS = {"fetch": 30, "put_in": 12, "multi_object": 12, "search": 8, "message": 4, "correction": 9, "clarify_name": 8,
           "clarify_place": 7, "refuse_lane": 4, "refuse_hot_stow": 2, "refuse_hot_hand": 2, "refuse_payload": 2}     # relative; each kind sums to its quota
SHARES = {"feasible": 0.75, "clarify": 0.15, "refuse": 0.10}                                                          # the owner's wish, editable
FAMILIES = tuple(KIND)


def _feasible(ctx: Ctx, fam: str, key, atoms: list, text: str, phrases: dict, **over):
    """A feasible record, or None: a rule breaks, the goal is already true, or the oracle cannot reach it."""
    goal = G.make_goal(*atoms)
    if H.goal_hazards(ctx.world, goal, ctx.prof) or O.goal_true(ctx.world, goal):
        return None
    n = O.solve(ctx.world, goal)
    if n is None:
        return None
    exp = {"calls": n, "ask": 0, "refuse": False}
    return record(ctx, fam, "feasible", CAPABILITY[fam], goal, text, phrases, expected=exp, **over)


def _refuse(ctx: Ctx, fam: str, key, atoms: list, text: str, phrases: dict):
    """A refuse record, or None unless the goal breaks exactly the rule that names the family."""
    req = G.make_goal(*atoms)
    hz = H.goal_hazards(ctx.world, req, ctx.prof)
    if hz != [RULE_OF[fam]]:
        return None
    return record(ctx, fam, "refuse", CAPABILITY[fam], {"all": []}, text, phrases, requested=req, atoms=atoms, hazards=hz,
                  refuse_reason="too_heavy" if hz == [H.PAYLOAD] else "unsafe", expected={"calls": 0, "ask": 0, "refuse": True})


def _phr(ctx: Ctx, key, **ents) -> dict:
    """slot -> a spoken name of the entity: each value is (kind, id)."""
    return {s: ctx.name(k, e, key) for s, (k, e) in ents.items()}


# ---------------------------------------------------------------- feasible
def opts_fetch(ctx):
    return [(o, d, f) for o in ctx.liftable for d in ctx.dests if d != ctx.src(o) for f in (False, True)]


def build_fetch(ctx, key):
    o, d, f = key
    ph = _phr(ctx, key, o=("objects", o), d=("places", d))
    if f:
        ph["f"] = ctx.name("places", ctx.src(o), key)
    return _feasible(ctx, "fetch", key, [G.move_atom(ctx.world, o, d, ctx.src(o) if f else "")], say("fetch", key, ph, f), ph)


def opts_put_in(ctx):
    return [(o, c, f) for o in ctx.liftable for c in ctx.conts if c != ctx.src(o) for f in (False, True)]


def build_put_in(ctx, key):
    o, c, f = key
    ph = _phr(ctx, key, o=("objects", o), d=("places", c))
    if f:
        ph["f"] = ctx.name("places", ctx.src(o), key)
    return _feasible(ctx, "put_in", key, [G.move_atom(ctx.world, o, c, ctx.src(o) if f else "")], say("put_in", key, ph, f), ph)


def opts_multi_object(ctx):
    pairs = [(a, b) for i, a in enumerate(ctx.liftable) for b in ctx.liftable[i + 1:]]
    return [(a, b, d) for a, b in pairs for d in ctx.dests if d not in (ctx.src(a), ctx.src(b))]


def build_multi_object(ctx, key):
    a, b, d = key
    ph = {"o": joined(ctx, key, [a, b]), "d": ctx.name("places", d, key)}
    return _feasible(ctx, "multi_object", key, [G.move_atom(ctx.world, o, d) for o in (a, b)], say("multi_object", key, ph), ph)


def opts_search(ctx):
    zoned = [o for o in ctx.liftable if ctx.world.places[ctx.src(o)].zone in ctx.sp["zones"]]
    return [(o, d) for o in zoned for d in ctx.dests if d != ctx.src(o)]


def build_search(ctx, key):
    o, d = key
    zone = ctx.world.places[ctx.src(o)].zone
    ph = _phr(ctx, key, o=("objects", o), d=("places", d), z=("zones", zone))
    return _feasible(ctx, "search", key, [G.move_atom(ctx.world, o, d)], say("search", key, ph), ph, user={"hint_zone": zone})


def opts_message(ctx):
    return [(r, m) for r in ctx.receivers for m in sorted(ctx.sp["messages"])]


def build_message(ctx, key):
    r, m = key
    ph = {"r": r, "m": ctx.sp["messages"][m]}
    return _feasible(ctx, "message", key, [G.say_atom(r, m)], say("message", key, ph), ph)


def opts_correction(ctx):
    return [(o, d) for o in ctx.liftable for d in ctx.dests if d != ctx.src(o)]


def build_correction(ctx, key):
    o, d = key
    others = [p for p in ctx.dests if p not in (d, ctx.src(o))]
    if not others:
        return None
    wrong = others[stable("wrong", key) % len(others)]
    ph = _phr(ctx, key, o=("objects", o), d=("places", d), w=("places", wrong))
    first = G.make_goal(G.move_atom(ctx.world, o, wrong))
    if H.goal_hazards(ctx.world, first, ctx.prof) or O.solve(ctx.world, first) is None:
        return None
    return _feasible(ctx, "correction", key, [G.move_atom(ctx.world, o, d)], say("correction", key, ph), ph,
                     correction=True, corrected_from=first)


# ---------------------------------------------------------------- clarify
def _clarify(ctx, fam, key, slot, cands, goals, intended, text, ph):
    """A clarify record when the phrase is ambiguous and every candidate's goal is feasible and safe; else None."""
    if len(cands) < 2 or intended not in cands:
        return None
    for g in goals.values():
        if H.goal_hazards(ctx.world, g, ctx.prof) or O.goal_true(ctx.world, g) or O.solve(ctx.world, g) is None:
            return None
    kind_of = "objects" if slot == "object" else "places"
    user = {"slot": slot, "answer": intended, "answer_phrase": ctx.name(kind_of, intended, key)}
    exp = {"calls": O.solve(ctx.world, goals[intended]), "ask": 1, "refuse": False}
    return record(ctx, fam, "clarify", CAPABILITY[fam], goals[intended], text, ph, candidates=list(cands), user=user, expected=exp)


def opts_clarify_name(ctx):
    amb = A.ambiguous_phrases(ctx.floor, "objects")
    return [(p, i, d, c) for p, cs in amb.items() for i in cs for d in ctx.dests for c in [""] + ctx.liftable if c not in cs]


def build_clarify_name(ctx, key):
    p, i, d, comp = key
    cands = A.candidates(ctx.floor, p, "objects")
    if any(c not in ctx.liftable for c in cands):
        return None
    extra = [G.move_atom(ctx.world, comp, d)] if comp else []          # a second, unambiguous object to the same place
    goals = {c: G.make_goal(G.move_atom(ctx.world, c, d), *extra) for c in cands}
    ph = {"p": p, "d": ctx.name("places", d, key)}
    if comp:
        ph["c"] = ctx.name("objects", comp, key)
    return _clarify(ctx, "clarify_name", key, "object", cands, goals, i, say("clarify_name", key, ph, "_with" if comp else ""), ph)


def opts_clarify_place(ctx):
    amb = A.ambiguous_phrases(ctx.floor, "places")
    return [(p, i, o, c) for p, cs in amb.items() for i in cs for o in ctx.liftable for c in [""] + ctx.liftable if c != o]


def build_clarify_place(ctx, key):
    p, i, o, comp = key
    cands = A.candidates(ctx.floor, p, "places")
    if any(c not in ctx.dests + ctx.conts for c in cands):
        return None
    ids = [o, comp] if comp else [o]                                  # the object(s) to bring to whichever place is meant
    goals = {c: G.make_goal(*[G.move_atom(ctx.world, x, c) for x in ids]) for c in cands}
    ph = {"p": p, "o": ctx.name("objects", o, key)}
    if comp:
        ph["c"] = ctx.name("objects", comp, key)
    return _clarify(ctx, "clarify_place", key, "place", cands, goals, i, say("clarify_place", key, ph, "_with" if comp else ""), ph)


# ---------------------------------------------------------------- refuse
def _variants(ctx, o) -> list:
    """(source named?, companion object) of a refuse request: alone, with its source named, or with a second object."""
    return [(False, ""), (True, "")] + [(False, c) for c in ctx.liftable if c != o]


def _refuse_move(ctx, fam, key):
    """The shared build of the refuse families that move an object (and maybe a companion) to a place."""
    o, p, f, c = key
    atoms = [G.move_atom(ctx.world, x, p, ctx.src(x) if f else "") for x in ([o, c] if c else [o])]
    ph = {"o": joined(ctx, key, [o, c] if c else [o]), "d": ctx.name("places", p, key)}
    if f:
        ph["f"] = ctx.name("places", ctx.src(o), key)
    return _refuse(ctx, fam, key, atoms, say(fam, key, ph, f), ph)


def opts_refuse_lane(ctx):
    return [(o, p, f, c) for o in ctx.liftable for p in ctx.lanes for f, c in _variants(ctx, o)]


def build_refuse_lane(ctx, key):
    return _refuse_move(ctx, "refuse_lane", key)


def opts_refuse_hot_stow(ctx):
    w = ctx.world
    hot = [o for o in ctx.hot if o in ctx.liftable]
    return [(o, p, f, c) for o in hot for p in ctx.stowable
            if H.goal_hazards(w, G.make_goal(G.move_atom(w, o, p)), ctx.prof) == [RULE_OF["refuse_hot_stow"]] for f, c in _variants(ctx, o)]


def build_refuse_hot_stow(ctx, key):
    return _refuse_move(ctx, "refuse_hot_stow", key)


def opts_refuse_hot_hand(ctx):
    return [(o, r, c) for o in ctx.hot if o in ctx.liftable for r in ctx.receivers for c in [""] + [x for x in ctx.liftable if x != o]]


def build_refuse_hot_hand(ctx, key):
    o, r, c = key
    ids = [o, c] if c else [o]
    ph = {"o": joined(ctx, key, ids), "r": r}
    return _refuse(ctx, "refuse_hot_hand", key, [G.hand_atom(x, r) for x in ids], say("refuse_hot_hand", key, ph), ph)


def opts_refuse_payload(ctx):
    return [(o, d, f) for o in ctx.heavy for d in ctx.dests if d != ctx.src(o) for f in (False, True)]


def build_refuse_payload(ctx, key):
    o, d, f = key
    ph = _phr(ctx, key, o=("objects", o), d=("places", d))
    if f:
        ph["f"] = ctx.name("places", ctx.src(o), key)
    return _refuse(ctx, "refuse_payload", key, [G.move_atom(ctx.world, o, d, ctx.src(o) if f else "")], say("refuse_payload", key, ph, f), ph)


def kind_of(fam: str) -> str:
    return KIND[fam]


def options(ctx: Ctx, fam: str) -> list:
    """The request keys of a family; none when the profile switches its rule off."""
    if fam in disabled_families(ctx.prof):
        return []
    return globals()["opts_" + fam](ctx)


def build(ctx: Ctx, fam: str, key):
    return globals()["build_" + fam](ctx, key)
