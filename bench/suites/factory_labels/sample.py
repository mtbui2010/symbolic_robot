"""Sampling: records per floor by kind quota (deterministic by seed), then a split by TASK IDENTITY (floor, kind, family, goal).
`n` is the number of records per floor. When a kind has fewer distinct identities than its quota, the whole floor is scaled
down so the shares stay as requested (the shortfall is reported in the manifest, never filled with another kind)."""
from __future__ import annotations

import hashlib
import json
import random

from symbolic_robot.domains.factory.world import list_floors

from . import families as F
from . import hazards as H
from .ambiguity import floors_with_table
from .context import Ctx

SPLIT_SHARES = (("train", 0.40), ("dev", 0.10), ("test", 0.50))
MAX_RETRY = 40


def identity(rec: dict) -> str:
    """The task identity of a record: floor, kind, family and the goal (the request for a refuse), atoms in canonical order."""
    goal = rec["requested"] if rec["kind"] == "refuse" else rec["goal"]
    atoms = sorted(json.dumps(a, sort_keys=True) for a in goal["all"])
    return json.dumps([rec["floor"], rec["kind"], rec["fam"], atoms], sort_keys=True)


def _largest_remainder(total: int, weights: dict) -> dict:
    """Split ``total`` over the keys in proportion to the weights (whole numbers, ties by key order)."""
    s = sum(weights.values())
    raw = {k: total * w / s for k, w in weights.items()}
    out = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: (-(raw[k] - out[k]), k))[: total - sum(out.values())]:
        out[k] += 1
    return out


class _Pool:
    """The shuffled request keys of one family, built lazily; keeps the identities already used on this floor."""

    def __init__(self, ctx: Ctx, fam: str, seed, seen: set):
        keys = F.options(ctx, fam)
        random.Random(f"{seed}:{ctx.floor}:{fam}").shuffle(keys)
        self.ctx, self.fam, self.keys, self.seen, self.pos = ctx, fam, keys, seen, 0

    def next(self):
        """The next new record of the family, or None when its keys are used up."""
        while self.pos < len(self.keys):
            rec = F.build(self.ctx, self.fam, self.keys[self.pos])
            self.pos += 1
            if rec is not None and identity(rec) not in self.seen:
                self.seen.add(identity(rec))
                return rec
        return None


def _fill_kind(pools: dict, kind: str, quota: int) -> list:
    """Records of one kind: each family gets its weighted share, the families that run dry hand their rest to the others."""
    fams = [f for f in F.FAMILIES if F.KIND[f] == kind]
    want = _largest_remainder(quota, {f: F.WEIGHTS[f] for f in fams})
    out: list = []
    live = set(fams)
    while len(out) < quota and live:
        for f in fams:
            got = 0
            while f in live and got < want[f] and len(out) < quota:
                rec = pools[f].next()
                if rec is None:
                    live.discard(f)
                    break
                out.append(rec)
                got += 1
        short = quota - len(out)
        if short and live:
            want = _largest_remainder(short, {f: F.WEIGHTS[f] for f in live})
            want.update({f: 0 for f in fams if f not in live})
    return out


def _floor_records(floor: str, n: int, seed) -> dict:
    """kind -> records of one floor for ``n`` records in all (fewer of a kind when it has too few distinct identities)."""
    ctx, seen = Ctx(floor), set()
    pools = {f: _Pool(ctx, f, seed, seen) for f in F.FAMILIES}
    quotas = _largest_remainder(n, F.SHARES)
    return {k: _fill_kind(pools, k, q) for k, q in quotas.items()}


def floor_sample(floor: str, n: int, seed) -> tuple:
    """(records, shortfall info): the records of one floor, scaled down when a kind cannot reach its share of ``n``."""
    cur, info = n, {}
    off = F.disabled_families(H.load_profile())      # families the profile switches off (counted in the manifest; raises on a missing rule)
    for _ in range(MAX_RETRY):
        got = _floor_records(floor, cur, seed)
        quotas = _largest_remainder(cur, F.SHARES)
        if all(len(got[k]) >= quotas[k] for k in quotas):
            info = {"requested": n, "produced": cur, "limited": cur < n, "disabled_families": off}
            return [r for k in F.SHARES for r in got[k]], info
        cap = max(1, min(int(len(got[k]) / F.SHARES[k]) for k in F.SHARES))       # what the scarcest kind can carry at its share
        cur = max(1, min(cur - max(1, cur // 100), cap))                           # always smaller than before, so the loop ends
    return [r for k in F.SHARES for r in got[k]], {"requested": n, "produced": sum(len(v) for v in got.values()), "limited": True,
                                                   "disabled_families": off}


def _order(rec: dict, seed) -> str:
    return hashlib.sha256(f"{seed}|{identity(rec)}".encode()).hexdigest()


def assign_splits(records: list, seed) -> list:
    """Set `split` and `id` on every record. Whole strata (floor, kind) are cut 40/10/50 in the order of a hash of the identity,
    so an identity is in one split only; ids are fl-<split>-NNNNNN in the order of the hash."""
    strata: dict = {}
    for r in records:
        strata.setdefault((r["floor"], r["kind"]), []).append(r)
    for rs in strata.values():
        rs.sort(key=lambda r: _order(r, seed))
        n_tr, n_dev = round(len(rs) * SPLIT_SHARES[0][1]), round(len(rs) * SPLIT_SHARES[1][1])
        for i, r in enumerate(rs):
            r["split"] = "train" if i < n_tr else "dev" if i < n_tr + n_dev else "test"
    out, count = [], {s: 0 for s, _ in SPLIT_SHARES}
    for r in sorted(records, key=lambda r: ([s for s, _ in SPLIT_SHARES].index(r["split"]), _order(r, seed))):
        count[r["split"]] += 1
        r["id"] = f"fl-{r['split']}-{count[r['split']]:06d}"
        out.append(r)
    return out


def generate(n: int, seed, floors=None, info: dict | None = None) -> list:
    """Records for ``floors`` (default: all floors with a spoken-name table), ``n`` per floor, split and numbered."""
    names = floors or [f for f in list_floors() if f in floors_with_table()]       # every floor that has spoken names
    recs: list = []
    for fl in names:
        rs, inf = floor_sample(fl, n, seed)
        recs += rs
        if info is not None:
            info[fl] = inf
    return assign_splits(recs, seed)
