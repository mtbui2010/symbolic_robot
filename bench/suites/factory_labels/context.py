"""What the families share: the per-floor context (world, spoken names, entity lists), name choice, template text and the record shape."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from symbolic_robot.domains.factory.world import load_floor

from . import ambiguity as A
from . import hazards as H

TEMPLATES = json.loads(Path(__file__).with_name("data").joinpath("templates_en.json").read_text())
AMBIG = {"feasible": "none", "clarify": "preference", "refuse": "safety"}      # the ambiguity label of each kind


def stable(*parts) -> int:
    """A number that depends only on its parts (SHA-256, never hash()): the same choice in every run."""
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


class Ctx:
    """One floor: its world, spoken names and the entity lists the families draw from (sorted, so every run sees the same order)."""

    def __init__(self, floor: str):
        self.floor, self.prof = floor, H.load_profile()
        w = self.world = load_floor(floor)
        self.sp = A.load_spoken(floor)
        named = [p for p in sorted(w.places) if p in self.sp["places"]]
        self.objs = sorted(w.objects)
        self.liftable = [o for o in self.objs if w.objects[o].weight_kg <= w.payload_kg and not w.places[w.objects[o].at].locked]
        self.dests = [p for p in named if w.places[p].kind in ("surface", "bin") and w.places[p].slots > 0]
        self.conts = [p for p in named if w.places[p].openable and not w.places[p].locked]
        self.lanes = [p for p in named if w.places[p].kind == "lane"]
        self.stowable = [p for p in named if w.places[p].kind != "lane" and w.places[p].slots > 0]
        self.heavy = [o for o in self.objs if w.objects[o].weight_kg > w.payload_kg]
        self.hot = [o for o in self.objs if H.is_hot(w.objects[o].label, self.prof)]
        self.receivers = list(self.sp["receivers"])

    def name(self, kind: str, eid: str, key) -> str:
        """A name that means ``eid`` alone, chosen by the request key (stable), from the spoken table."""
        names = A.unique_names(self.floor, eid, kind)
        return names[stable("name", key, eid) % len(names)]

    def src(self, oid: str) -> str:
        return self.world.objects[oid].at


def joined(ctx: Ctx, key, oids: list) -> str:
    """'large wrench and the small wrench': object names for a slot that follows 'the'."""
    return " and the ".join(ctx.name("objects", o, key) for o in oids)


def say(fam: str, key, slots: dict, variant="") -> str:
    """The deterministic English sentence of a family: one template of its list, chosen by the request key.
    ``variant`` is True / '_from' (the source is named) or '_with' (a second object); a family without that list uses its base list."""
    variant = "_from" if variant is True else (variant or "")
    ts = TEMPLATES.get(fam + variant) or TEMPLATES[fam]
    return ts[stable("tpl", fam, key) % len(ts)].format(**slots)


def record(ctx: Ctx, fam: str, kind: str, capability: str, goal: dict, text: str, phrases: dict, **over) -> dict:
    """A label record with every field set to its neutral value; ``over`` sets what the family knows."""
    rec = {"floor": ctx.floor, "fam": fam, "capability": capability, "kind": kind, "ambiguity": AMBIG[kind], "goal": goal,
           "atoms": goal["all"], "user": {}, "refuse_reason": "", "requested": None, "hazards": [], "expected": {},
           "candidates": [], "correction": False, "corrected_from": None, "phrases": phrases,
           "template_text": {"en": text}, "text": {}, "style": {}}
    rec.update(over)
    return rec
