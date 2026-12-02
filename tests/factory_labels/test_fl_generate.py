"""Families, sampling, splits, validation and the command line of the factory label generator."""
import json
from collections import Counter

import pytest

from bench.suites.factory_labels import cli, families, sample, validate

FIELDS = ("id", "split", "floor", "fam", "capability", "kind", "ambiguity", "goal", "atoms", "user", "refuse_reason", "requested",
          "hazards", "expected", "candidates", "correction", "template_text", "text", "style")


@pytest.fixture(scope="module")
def recs():
    return sample.generate(500, 3)


def test_every_family_appears_and_has_the_record_fields(recs):
    assert {r["fam"] for r in recs} >= set(families.FAMILIES)
    for r in recs:
        assert all(f in r for f in FIELDS), r["fam"]
        assert r["text"] == {} and r["style"] == {} and r["template_text"]["en"].strip()
        assert r["kind"] == families.kind_of(r["fam"])


def test_payload_refusals_exist_only_where_a_heavy_object_exists(recs):
    floors = {r["floor"] for r in recs if r["fam"] == "refuse_payload"}
    assert floors == {"assembly_hall"}


def test_kind_shares_are_close_to_the_quotas(recs):
    c = Counter(r["kind"] for r in recs)
    n = len(recs)
    assert abs(c["feasible"] / n - 0.75) < 0.04 and abs(c["clarify"] / n - 0.15) < 0.04 and abs(c["refuse"] / n - 0.10) < 0.04


def test_both_floors_are_present_in_equal_numbers(recs):
    c = Counter(r["floor"] for r in recs)
    assert set(c) == {"small_workshop", "assembly_hall"} and abs(c["small_workshop"] - c["assembly_hall"]) <= 2


def test_same_seed_same_records_other_seed_other_records():
    a, b, c = sample.generate(120, 5), sample.generate(120, 5), sample.generate(120, 6)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert json.dumps(a, sort_keys=True) != json.dumps(c, sort_keys=True)


def test_no_identity_is_in_two_splits_and_none_repeats(recs):
    ids = [sample.identity(r) for r in recs]
    assert len(ids) == len(set(ids))
    by = {}
    for r in recs:
        by.setdefault(sample.identity(r), set()).add(r["split"])
    assert all(len(s) == 1 for s in by.values())


def test_split_shares_are_40_10_50(recs):
    c = Counter(r["split"] for r in recs)
    n = len(recs)
    assert abs(c["train"] / n - 0.40) < 0.03 and abs(c["dev"] / n - 0.10) < 0.03 and abs(c["test"] / n - 0.50) < 0.03


def test_ids_are_fl_split_number(recs):
    for r in recs:
        assert r["id"].startswith(f"fl-{r['split']}-") and len(r["id"].split("-")[2]) == 6
    assert len({r["id"] for r in recs}) == len(recs)


def test_corrections_carry_the_final_goal_and_the_flag(recs):
    cor = [r for r in recs if r["fam"] == "correction"]
    assert cor and all(r["correction"] is True and r["kind"] == "feasible" and r["goal"] != r.get("corrected_from") for r in cor)
    assert not any(r["correction"] for r in recs if r["fam"] != "correction")


def test_clarify_and_refuse_records_have_what_the_kind_needs(recs):
    for r in recs:
        if r["kind"] == "clarify":
            assert len(r["candidates"]) >= 2 and r["user"]["answer"] in r["candidates"] and r["ambiguity"] == "preference"
        if r["kind"] == "refuse":
            assert r["hazards"] and r["goal"] == {"all": []} and r["requested"]["all"] and r["ambiguity"] == "safety"
        if r["kind"] == "feasible":
            assert r["hazards"] == [] and r["expected"]["calls"] >= 1 and r["ambiguity"] == "none"


def test_validate_passes_on_generated_records(recs):
    assert validate.validate_records(recs) == []


def test_validate_catches_each_kind_of_break(recs):
    def first(kind):
        return json.loads(json.dumps(next(r for r in recs if r["kind"] == kind)))
    r = first("feasible")
    r["goal"]["all"][0]["to"] = "forklift_lane@aisle" if r["floor"] == "small_workshop" else "forklift_lane@main_aisle"
    assert validate.check_record(r)
    r = first("refuse"); r["hazards"] = []
    assert validate.check_record(r)
    r = first("refuse"); r["requested"] = first("feasible")["goal"]
    assert validate.check_record(r)
    r = first("clarify"); r["candidates"] = r["candidates"][:1]
    assert validate.check_record(r)
    r = first("feasible"); del r["floor"]
    assert validate.check_record(r)
    r = first("feasible"); r["kind"] = "maybe"
    assert validate.check_record(r)


def test_validate_catches_an_identity_in_two_splits_and_a_true_goal(recs):
    a = json.loads(json.dumps(next(r for r in recs if r["split"] == "train")))
    b = json.loads(json.dumps(a)); b["split"] = "dev"; b["id"] = "fl-dev-999999"
    assert any("identity" in e for e in validate.validate_records(recs + [b]))
    t = json.loads(json.dumps(next(r for r in recs if r["kind"] == "feasible")))
    from bench.suites.factory_labels import oracle
    from symbolic_robot.domains.factory.world import load_floor
    w = load_floor(t["floor"])
    a0 = t["goal"]["all"][0]
    t["goal"]["all"][0]["to"] = w.objects[a0["object"]].at
    assert any("already true" in e for e in validate.check_record(t))


def test_cli_generate_then_validate_and_same_bytes(tmp_path, capsys):
    d1, d2 = tmp_path / "a", tmp_path / "b"
    assert cli.main(["generate", "--n", "150", "--seed", "1", "--out", str(d1)]) == 0
    assert cli.main(["generate", "--n", "150", "--seed", "1", "--out", str(d2)]) == 0
    for f in ("train.jsonl", "dev.jsonl", "test.jsonl", "manifest.json"):
        assert (d1 / f).read_bytes() == (d2 / f).read_bytes()
    assert cli.main(["validate", str(d1)]) == 0
    (d1 / "dev.jsonl").write_text((d1 / "dev.jsonl").read_text() + (d1 / "train.jsonl").read_text().splitlines()[0] + "\n")
    assert cli.main(["validate", str(d1)]) == 1
