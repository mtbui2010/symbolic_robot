"""The goal grammar of a factory request: {"all": [atom, ...]}, an atom is one of
  {"type": "on"|"in", "object": id, "to": place id, "from": place id (optional)}   move an object (in = into a container)
  {"type": "hand", "object": id, "to": receiver word}                              give an object to a person
  {"type": "say", "to": receiver word, "msg": message id}                          tell a person something"""
from __future__ import annotations


def move_atom(world, oid: str, pid: str, frm: str = "") -> dict:
    """The atom that puts object ``oid`` at place ``pid`` (type by the place kind: a container takes `in`)."""
    atom = {"type": "in" if world.places[pid].openable else "on", "object": oid, "to": pid}
    if frm:
        atom["from"] = frm                                  # the source named in the request (the wording mentions it)
    return atom


def hand_atom(oid: str, receiver: str) -> dict:
    return {"type": "hand", "object": oid, "to": receiver}


def say_atom(receiver: str, msg: str) -> dict:
    return {"type": "say", "to": receiver, "msg": msg}


def make_goal(*atoms: dict) -> dict:
    return {"all": list(atoms)}


def is_move(atom: dict) -> bool:
    return atom["type"] in ("on", "in")
