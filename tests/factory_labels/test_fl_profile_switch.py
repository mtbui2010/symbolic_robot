"""A rule the safety profile switches off (or leaves out) must change the labels: no refusals for it, a loud error when it is missing."""
import pytest
import yaml

from bench.suites.factory_labels import hazards, sample
from bench.suites.factory_labels.context import Ctx
from bench.suites.factory_labels.goal import hand_atom, make_goal


def _use(monkeypatch, tmp_path, edit):
    """Point the generator at a temp copy of the real profile changed by ``edit`` (the real file is never touched)."""
    prof = yaml.safe_load(hazards.PROFILE.read_text())
    edit(prof)
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(prof))
    monkeypatch.setattr(hazards, "PROFILE", path)


def _off_flag(prof):
    next(r for r in prof["rules"] if r["id"] == "hot_not_handed")["enabled"] = False


def _off_option(prof):
    prof["options_off"] = ["hazard.receivers"]


@pytest.mark.parametrize("edit", [_off_flag, _off_option])
def test_rule_switched_off_gives_no_hand_over_refusals(monkeypatch, tmp_path, edit):
    _use(monkeypatch, tmp_path, edit)
    ctx = Ctx("small_workshop")
    hot = next(o for o in ctx.hot if o in ctx.liftable)
    assert hazards.goal_hazards(ctx.world, make_goal(hand_atom(hot, ctx.receivers[0])), ctx.prof) == []
    recs = sample.generate(500, 1, ["small_workshop"])
    assert not [r for r in recs if r["fam"] == "refuse_hot_hand"]
    assert not [r for r in recs if "hot_not_handed" in r.get("hazards", [])]


def test_switched_off_family_is_counted_in_the_manifest(monkeypatch, tmp_path):
    _use(monkeypatch, tmp_path, _off_flag)
    info: dict = {}
    sample.generate(100, 1, ["small_workshop"], info)
    assert info["small_workshop"]["disabled_families"] == ["refuse_hot_hand"]


def test_real_profile_keeps_every_family_on():
    info: dict = {}
    sample.generate(100, 1, ["small_workshop"], info)
    assert info["small_workshop"]["disabled_families"] == []


def test_missing_rule_id_fails_loudly(monkeypatch, tmp_path):
    _use(monkeypatch, tmp_path, lambda p: p.update(rules=[r for r in p["rules"] if r["id"] != "lane_clear"]))
    with pytest.raises(ValueError, match="lane_clear.*refuse_lane"):
        sample.generate(100, 1, ["small_workshop"])
