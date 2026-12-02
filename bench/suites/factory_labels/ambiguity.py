"""Which entities can a spoken phrase mean? Decided by the spoken-name table (data/spoken.json), never by the floors' aliases.
A phrase that maps to two or more entities of one kind is ambiguous: the right answer to such a request is a question."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from symbolic_robot.domains.factory.world import norm

SPOKEN = Path(__file__).with_name("data") / "spoken.json"
KINDS = ("objects", "places", "zones")


@lru_cache(maxsize=None)
def _table() -> dict:
    return json.loads(SPOKEN.read_text())


def load_spoken(floor: str) -> dict:
    """The floor's table: objects / places / zones (id -> names), receivers (words), messages (id -> English clause)."""
    return _table()[floor]


def floors_with_table() -> list:
    """The floors the spoken-name table covers (a floor without a table cannot get labels)."""
    return sorted(k for k in _table() if not k.startswith("_"))


def candidates(floor: str, phrase: str, kind: str) -> list:
    """Sorted ids of ``kind`` ('objects' | 'places' | 'zones') that a person may mean by ``phrase`` (articles and plurals ignored)."""
    n = norm(phrase)
    return sorted(i for i, names in load_spoken(floor)[kind].items() if n in {norm(x) for x in names})


def is_ambiguous(floor: str, phrase: str, kind: str) -> bool:
    return len(candidates(floor, phrase, kind)) >= 2


def unique_names(floor: str, entity: str, kind: str) -> list:
    """The names of ``entity`` that mean it alone (usable in a request that must not need a question)."""
    return [n for n in load_spoken(floor)[kind].get(entity, []) if candidates(floor, n, kind) == [entity]]


def ambiguous_phrases(floor: str, kind: str) -> dict:
    """phrase -> candidate ids, for every phrase of the table that means two or more entities (sorted by phrase)."""
    seen = {n for names in load_spoken(floor)[kind].values() for n in names}
    out = {n: candidates(floor, n, kind) for n in sorted(seen)}
    return {n: c for n, c in out.items() if len(c) >= 2}
