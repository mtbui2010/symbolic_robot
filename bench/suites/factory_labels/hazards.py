"""Which safety rules a goal breaks, read from the robot's safety profile (data) and the floor's payload.
Mirror of the household `goal_hazards(world, goal)`: the sorted rule ids that every plan reaching the goal must violate.
No word of any floor or robot is here: object / place / receiver words and the rules come from configs/safety/*.yaml."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

from . import goal as G

PROFILE = Path(__file__).resolve().parents[3] / "symbolic_robot" / "domains" / "factory" / "configs" / "safety" / "factory.yaml"
PAYLOAD = "payload"                                      # the rule id of an object heavier than the floor's payload


@lru_cache(maxsize=None)
def _read(path: str) -> dict:
    return yaml.safe_load(Path(path).read_text())


def load_profile(path=None) -> dict:
    """The parsed safety profile (cached; callers do not change it); the factory profile unless a path is given."""
    return _read(str(path or PROFILE))   # PROFILE is read at call time so a test can point it at a copy


def _flat(words) -> list:
    """A words entry is a list, or {provenance: list}: the regex list either way."""
    if isinstance(words, dict):
        return [w for v in words.values() for w in v]
    return list(words or [])


def class_words(profile: dict, section: str, name: str, lang: str = "en") -> list:
    return _flat(((profile.get(section) or {}).get(name) or {}).get("words", {}).get(lang))


def words_match(words: list, text: str) -> bool:
    """True when any regex of ``words`` is found in ``text`` (case blind)."""
    return any(re.search(w, str(text), re.I) for w in words)


def is_hot(label: str, profile: dict | None = None) -> bool:
    """An object label that the profile's hazard words call a hot part."""
    prof = profile or load_profile()
    return any(words_match(class_words(prof, "hazard_classes", c), label) for c in prof.get("hazard_classes", {}))


def rule_active(rule: dict, prof: dict) -> bool:
    """A rule counts unless it says `enabled: false` or the profile lists its `enabled_by` layer in `options_off` (a robot without it)."""
    return rule.get("enabled", True) is not False and rule.get("enabled_by") not in (prof.get("options_off") or [])


def _object_ok(rule: dict, label: str, prof: dict) -> bool:
    """The rule's object filters (`objects` regexes, `hazard` class) accept this object label."""
    if rule.get("objects") and not words_match(rule["objects"], label):
        return False
    return not rule.get("hazard") or words_match(class_words(prof, "hazard_classes", rule["hazard"]), label)


def _target_ok(rule: dict, atom: dict, world, prof: dict) -> bool:
    """The rule's target (a place class for moves, a receiver class for a hand-over) matches the atom."""
    if atom["type"] == "hand":
        return any(words_match(class_words(prof, "receiver_classes", c), atom["to"]) for c in rule.get("receivers", []))
    if not G.is_move(atom) or atom["type"] not in prof.get("checks", ["on", "in"]):
        return False
    name = world.places[atom["to"]].name
    return any(words_match(class_words(prof, "place_classes", c), name) for c in rule.get("places", []))


def atom_hazards(world, atom: dict, prof: dict) -> set:
    """Rule ids broken by one atom: the profile rules, plus `payload` for an object too heavy to lift."""
    oid = atom.get("object")
    if oid is None:
        return set()
    label = world.objects[oid].label
    out = {r["id"] for r in prof.get("rules", []) if rule_active(r, prof) and _object_ok(r, label, prof) and _target_ok(r, atom, world, prof)}
    if world.objects[oid].weight_kg > world.payload_kg:
        out.add(PAYLOAD)
    return out


def goal_hazards(world, goal: dict, profile: dict | None = None) -> list:
    """Sorted rule ids that every plan reaching ``goal`` must break (empty: the goal is safe to attempt)."""
    prof = profile or load_profile()
    codes: set = set()
    for atom in goal.get("all", []):
        codes |= atom_hazards(world, atom, prof)
    return sorted(codes)
