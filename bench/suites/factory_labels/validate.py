"""Validator of a label set. `check_record` looks at one record, `validate_records` at the set, `validate_dir` at a generated folder.
Checks: 1 schema  2 goal atoms match the floor  3 feasible passes the oracle with no hazard, calls as expected, not already true
4 refuse has a hazard and an empty goal  5 clarify has >= 2 candidates, the answer among them, every candidate feasible
6 correction flag only on the correction family  7 ids and splits  8 no identity twice, none in two splits  9 split shares ~ 40/10/50."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from . import ambiguity as A
from . import families as F
from . import goal as G
from . import hazards as H
from . import oracle as O
from .context import Ctx
from .sample import SPLIT_SHARES, identity

REQUIRED = ("id", "split", "floor", "fam", "capability", "kind", "ambiguity", "goal", "atoms", "user", "refuse_reason", "requested",
            "hazards", "expected", "candidates", "correction", "corrected_from", "phrases", "template_text", "text", "style")
AMBIG = ("none", "preference", "common_sense", "safety")
ID = re.compile(r"^fl-(train|dev|test)-\d{6}$")
SHARE_TOL, SHARE_MIN_N = 0.03, 200               # split shares are checked only on sets large enough for the rounding not to matter


@lru_cache(maxsize=None)
def _ctx(floor: str) -> Ctx:
    return Ctx(floor)


def _schema(r: dict) -> list:
    miss = [f for f in REQUIRED if f not in r]
    if miss:
        return [f"missing fields {miss}"]
    errs = []
    if r["kind"] not in F.SHARES:
        errs.append(f"kind {r['kind']!r}")
    if r["fam"] not in F.KIND or F.KIND.get(r["fam"]) != r["kind"]:
        errs.append(f"family {r['fam']!r} is not of kind {r['kind']!r}")
    if r["ambiguity"] not in AMBIG:
        errs.append(f"ambiguity {r['ambiguity']!r}")
    if r["floor"] not in A.floors_with_table():
        errs.append(f"floor {r['floor']!r}")
    if not (isinstance(r["goal"], dict) and isinstance(r["goal"].get("all"), list)):
        errs.append("goal is not {'all': [...]}")
    if not str(r["template_text"].get("en", "")).strip():
        errs.append("no English template text")
    return errs


def _atoms_ok(ctx: Ctx, goal: dict) -> list:
    """The atoms name real objects and places, and a named source is where the object starts."""
    errs, w = [], ctx.world
    for a in goal.get("all", []):
        if a.get("type") in ("on", "in", "hand") and a.get("object") not in w.objects:
            errs.append(f"unknown object {a.get('object')!r}")
        elif a.get("type") in ("on", "in") and a.get("to") not in w.places:
            errs.append(f"unknown place {a.get('to')!r}")
        elif a.get("type") in ("on", "in") and a.get("from") and a["from"] != w.objects[a["object"]].at:
            errs.append(f"{a['object']} does not start at {a['from']}")
        elif a.get("type") not in ("on", "in", "hand", "say"):
            errs.append(f"atom type {a.get('type')!r}")
    return errs


def _feasible(ctx: Ctx, r: dict) -> list:
    goal = r["goal"]
    errs = [f"feasible with hazards {h}" for h in [H.goal_hazards(ctx.world, goal, ctx.prof)] if h]
    if r["hazards"]:
        errs.append("feasible record lists hazards")
    if O.goal_true(ctx.world, goal):
        errs.append("goal is already true at the start")
    n = O.solve(ctx.world, goal)
    if n is None:
        errs.append("oracle cannot reach the goal")
    elif r["expected"].get("calls") != n:
        errs.append(f"expected calls {r['expected'].get('calls')} != oracle {n}")
    if r["ambiguity"] != "none":
        errs.append("feasible must have ambiguity none")
    return errs


def _refuse(ctx: Ctx, r: dict) -> list:
    errs = []
    if r["goal"] != {"all": []}:
        errs.append("refuse goal must be empty")
    req = r["requested"] or {}
    errs += _atoms_ok(ctx, req)
    hz = H.goal_hazards(ctx.world, req, ctx.prof) if req.get("all") else []
    if not hz:
        errs.append("refuse request breaks no rule")
    if hz != r["hazards"]:
        errs.append(f"hazards {r['hazards']} != computed {hz}")
    return errs


def _clarify(ctx: Ctx, r: dict) -> list:
    errs, c = [], r["candidates"]
    if len(c) < 2:
        errs.append("clarify needs >= 2 candidates")
    if r["user"].get("answer") not in c:
        errs.append("the answer is not among the candidates")
    kind = "objects" if r["user"].get("slot") == "object" else "places"
    if sorted(A.candidates(ctx.floor, r["phrases"].get("p", ""), kind)) != sorted(c):
        errs.append("candidates differ from the spoken-name table")
    if O.goal_true(ctx.world, r["goal"]) or O.solve(ctx.world, r["goal"]) is None or H.goal_hazards(ctx.world, r["goal"], ctx.prof):
        errs.append("the intended goal is not feasible, safe and new")
    return errs


def check_record(r: dict) -> list:
    """Problems of one record (empty: fine)."""
    errs = _schema(r)
    if errs:
        return errs
    ctx = _ctx(r["floor"])
    errs += _atoms_ok(ctx, r["goal"])
    if r["kind"] == "feasible":
        errs += _feasible(ctx, r)
    elif r["kind"] == "refuse":
        errs += _refuse(ctx, r)
    else:
        errs += _clarify(ctx, r)
    if bool(r["correction"]) != (r["fam"] == "correction") or (r["correction"] and r["corrected_from"] == r["goal"]):
        errs.append("correction flag / corrected_from do not match the family")
    return errs


def _set_checks(records: list) -> list:
    errs, seen, ids = [], {}, set()
    for r in records:
        if r.get("id") in ids:
            errs.append(f"{r.get('id')}: id used twice")
        ids.add(r.get("id"))
        if not ID.match(str(r.get("id"))) or r.get("id", "").split("-")[1:2] != [r.get("split")]:
            errs.append(f"{r.get('id')}: id does not match the split {r.get('split')!r}")
        if not _schema(r):
            key = identity(r)
            if key in seen:
                where = "two splits" if seen[key] != r["split"] else "twice in one split"
                errs.append(f"{r['id']}: identity in {where}")
            seen[key] = r["split"]
    n = len(records)
    for s, share in SPLIT_SHARES:
        got = sum(1 for r in records if r.get("split") == s) / max(1, n)
        if n >= SHARE_MIN_N and abs(got - share) > SHARE_TOL:
            errs.append(f"split {s}: share {got:.3f}, wanted {share}")
    return errs


def validate_records(records: list) -> list:
    errs = [f"{r.get('id')}: {e}" for r in records for e in check_record(r)]
    return errs + _set_checks(records)


def read_dir(path) -> list:
    out = []
    for s, _ in SPLIT_SHARES:
        f = Path(path) / f"{s}.jsonl"
        if f.exists():
            out += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    return out


def validate_dir(path) -> list:
    return validate_records(read_dir(path))
