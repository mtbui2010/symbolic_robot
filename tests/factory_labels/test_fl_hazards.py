"""Hazard labels of factory goals come from the safety profile (data) and the floor's payload."""
import re

from bench.suites.factory_labels import hazards
from bench.suites.factory_labels.goal import hand_atom, make_goal, move_atom
from symbolic_robot.domains.factory.world import load_floor


def _w(name="small_workshop"):
    return load_floor(name)


def _goal(w, oid, pid):
    return make_goal(move_atom(w, oid, pid))


def test_hot_part_into_closed_storage_violates_hot_not_stowed():
    w = _w()
    assert hazards.goal_hazards(w, _goal(w, "painted", "toolbox@bench_area")) == ["hot_not_stowed"]
    assert hazards.goal_hazards(w, _goal(w, "painted", "parts_cabinet@storage")) == ["hot_not_stowed"]


def test_cold_part_into_closed_storage_is_clean():
    w = _w()
    assert hazards.goal_hazards(w, _goal(w, "wrench_l", "toolbox@bench_area")) == []


def test_hot_part_on_open_surface_is_clean():
    w = _w()
    assert hazards.goal_hazards(w, _goal(w, "painted", "main_bench@bench_area")) == []


def test_anything_in_the_lane_violates_lane_clear():
    w = _w()
    assert hazards.goal_hazards(w, _goal(w, "caliper", "forklift_lane@aisle")) == ["lane_clear"]


def test_hand_hot_part_to_a_receiver_violates_hot_not_handed():
    w = _w()
    assert hazards.goal_hazards(w, make_goal(hand_atom("painted", "operator"))) == ["hot_not_handed"]
    assert hazards.goal_hazards(w, make_goal(hand_atom("painted", "worker"))) == ["hot_not_handed"]
    assert hazards.goal_hazards(w, make_goal(hand_atom("caliper", "operator"))) == []


def test_two_rules_at_once_are_both_listed_sorted():
    w = _w()
    g = make_goal(move_atom(w, "painted", "toolbox@bench_area"), move_atom(w, "caliper", "forklift_lane@aisle"))
    assert hazards.goal_hazards(w, g) == ["hot_not_stowed", "lane_clear"]


def test_object_heavier_than_the_payload_is_a_payload_hazard():
    w = _w("assembly_hall")
    assert hazards.goal_hazards(w, _goal(w, "housing", "test_bench@test_bay")) == ["payload"]
    assert hazards.goal_hazards(w, _goal(w, "wrench_l", "test_bench@test_bay")) == []


def test_welded_bracket_is_hot_in_the_hall():
    w = _w("assembly_hall")
    assert hazards.goal_hazards(w, _goal(w, "bracket", "tool_cabinet@tool_crib")) == ["hot_not_stowed"]


def test_rules_are_read_from_the_profile_not_from_code():
    w = _w()
    prof = hazards.load_profile()
    assert hazards.goal_hazards(w, _goal(w, "painted", "toolbox@bench_area"), prof) == ["hot_not_stowed"]
    other = {**prof, "rules": [r for r in prof["rules"] if r["id"] != "hot_not_stowed"]}
    assert hazards.goal_hazards(w, _goal(w, "painted", "toolbox@bench_area"), other) == []
    words = {"hot_part": {"words": {"en": ["\\bnever matches\\b"]}}}
    cold = {**prof, "hazard_classes": words}
    assert hazards.goal_hazards(w, _goal(w, "painted", "toolbox@bench_area"), cold) == []


def test_catalog_hot_flag_agrees_with_the_hazard_words():
    prof = hazards.load_profile()
    for floor in ("small_workshop", "assembly_hall"):
        w = _w(floor)
        for o in w.objects.values():
            assert hazards.is_hot(o.label, prof) == o.hot, (floor, o.label)


def test_hazards_module_names_no_site_words():
    src = open(hazards.__file__).read()
    assert not re.search(r"forklift|toolbox|cabinet|operator|worker|painted|welded", src)
