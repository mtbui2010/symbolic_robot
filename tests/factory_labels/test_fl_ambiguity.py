"""The spoken-name table decides which entities a phrase can mean."""
import pytest

from bench.suites.factory_labels import ambiguity
from bench.suites.factory_labels.hazards import load_profile, words_match
from symbolic_robot.domains.factory.world import list_floors, load_floor

FLOORS = ("small_workshop", "assembly_hall")


def test_shelf_means_both_shelves_in_the_workshop():
    assert ambiguity.candidates("small_workshop", "the shelf", "places") == ["shelf_1@storage", "shelf_2@storage"]


def test_wrench_means_large_and_small_wrench():
    assert ambiguity.candidates("small_workshop", "wrench", "objects") == ["wrench_l", "wrench_s"]
    assert ambiguity.candidates("assembly_hall", "a wrench", "objects") == ["wrench_l", "wrench_s"]


def test_a_full_name_is_unique_and_plural_is_normalised():
    assert ambiguity.candidates("small_workshop", "large wrench", "objects") == ["wrench_l"]
    assert ambiguity.candidates("small_workshop", "shelf 1", "places") == ["shelf_1@storage"]
    assert ambiguity.candidates("assembly_hall", "cable tie", "objects") == ["ties"]


def test_unknown_phrase_has_no_candidates_and_is_not_ambiguous():
    assert ambiguity.candidates("small_workshop", "spaceship", "objects") == []
    assert not ambiguity.is_ambiguous("small_workshop", "spaceship", "objects")
    assert ambiguity.is_ambiguous("small_workshop", "shelf", "places")


def test_unique_names_drop_the_shared_words():
    names = ambiguity.unique_names("small_workshop", "wrench_l", "objects")
    assert "large wrench" in names and "wrench" not in names


@pytest.mark.parametrize("floor", FLOORS)
def test_every_spoken_id_exists_in_the_floor_and_every_entity_has_a_unique_name(floor):
    w = load_floor(floor)
    sp = ambiguity.load_spoken(floor)
    assert set(sp["objects"]) == set(w.objects)
    assert set(sp["places"]) <= set(w.places) and set(sp["zones"]) <= set(w.zones)
    for oid in w.objects:
        assert ambiguity.unique_names(floor, oid, "objects"), oid
    for pid in sp["places"]:
        assert ambiguity.unique_names(floor, pid, "places"), pid


@pytest.mark.parametrize("floor", FLOORS)
def test_receivers_in_the_table_match_the_profile_words(floor):
    prof = load_profile()
    words = [w for c in prof["receiver_classes"].values() for w in c["words"]["en"]]
    for r in ambiguity.load_spoken(floor)["receivers"]:
        assert words_match(words, r)


def test_both_floors_are_covered_by_the_table():
    assert set(FLOORS) <= set(list_floors())
