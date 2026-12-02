"""Command line: python -m bench.suites.factory_labels.cli generate --n 3000 --seed 1 --out DIR | validate DIR
`n` is records per floor. Output: train.jsonl, dev.jsonl, test.jsonl (one JSON record per line, sorted keys) and manifest.json (counts only)."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from . import sample, validate
from .sample import SPLIT_SHARES


def _write(out: Path, records: list, info: dict, args) -> None:
    """Write the three split files and the manifest (counts, no record content)."""
    out.mkdir(parents=True, exist_ok=True)
    for s, _ in SPLIT_SHARES:
        lines = [json.dumps(r, sort_keys=True, ensure_ascii=False) for r in records if r["split"] == s]
        (out / f"{s}.jsonl").write_text("".join(x + "\n" for x in lines))
    man = {"n_per_floor": args.n, "seed": args.seed, "floors": info, "total": len(records),
           "by_split": dict(sorted(Counter(r["split"] for r in records).items())),
           "by_kind": dict(sorted(Counter(r["kind"] for r in records).items())),
           "by_family": dict(sorted(Counter(r["fam"] for r in records).items())),
           "by_floor": dict(sorted(Counter(r["floor"] for r in records).items()))}
    (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")


def _generate(args) -> int:
    info: dict = {}
    recs = sample.generate(args.n, args.seed, args.floor or None, info)
    _write(Path(args.out), recs, info, args)
    print(f"wrote {len(recs)} records to {args.out}; limited floors: {[f for f, i in info.items() if i['limited']] or 'none'}")
    return 0


def _validate(args) -> int:
    errs = validate.validate_dir(args.dir)
    for e in errs[:50]:
        print("FAIL", e)
    print(f"{'PASS' if not errs else 'FAIL'}: {len(validate.read_dir(args.dir))} records, {len(errs)} problems")
    return 1 if errs else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="factory_labels")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--n", type=int, default=3000, help="records per floor")
    g.add_argument("--seed", type=int, default=1)
    g.add_argument("--out", required=True)
    g.add_argument("--floor", action="append", help="only this floor (repeatable)")
    v = sub.add_parser("validate")
    v.add_argument("dir")
    args = ap.parse_args(argv)
    return {"generate": _generate, "validate": _validate}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
