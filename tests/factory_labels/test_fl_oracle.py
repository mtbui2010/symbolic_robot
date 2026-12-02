"""The oracle: can the factory skills reach a goal, and in how many calls."""
from bench.suites.factory_labels import oracle
from bench.suites.factory_labels.goal import hand_atom, make_goal, move_atom, say_atom
from symbolic_robot.domains.factory.world import load_floor


def _solve(w, *moves):
    return oracle.solve(w, make_goal(*[move_atom(w, o, p) for o, p in moves]))


def test_surface_to_surface_is_move_find_pick_move_place():
    w = load_floor("small_workshop")
    assert _solve(w, ("caliper", "main_bench@bench_area")) == 5


def test_put_in_opens_and_closes_the_container():
    w = load_floor("small_workshop")
    # move, find, pick, move, open, put_in, close
    assert _solve(w, ("wrench_l", "toolbox@bench_area")) == 7


def test_object_inside_a_closed_container_needs_open_and_close():
    w = load_floor("small_workshop")
    # move toolbox, open, find, pick, close, move bench, place
    assert _solve(w, ("wrench_s", "main_bench@bench_area")) == 7


def test_two_objects_with_one_hand_take_two_trips():
    w = load_floor("small_workshop")
    one = _solve(w, ("caliper", "entry_table@entry"))
    two = _solve(w, ("caliper", "entry_table@entry"), ("marker", "entry_table@entry"))
    assert two > one


def test_too_heavy_locked_lane_and_hand_are_impossible():
    h = load_floor("assembly_hall")
    assert _solve(h, ("housing", "test_bench@test_bay")) is None
    assert _solve(h, ("cal_gauge", "test_bench@test_bay")) is None          # inside a locked cabinet
    assert _solve(h, ("wrench_l", "forklift_lane@main_aisle")) is None
    assert oracle.solve(h, make_goal(hand_atom("wrench_l", "operator"))) is None


def test_no_room_at_the_destination_is_impossible():
    w = load_floor("small_workshop")
    assert w.places["entry_table@entry"].slots == 4
    goal = make_goal(*[move_atom(w, o, "entry_table@entry") for o in ("caliper", "marker", "bearing", "gasket", "bolt_box")])
    assert oracle.solve(w, goal) is None


def test_say_costs_one_call():
    w = load_floor("small_workshop")
    assert oracle.solve(w, make_goal(say_atom("operator", "delivery_arrived"))) == 1


def test_goal_true_detects_an_object_already_there_and_the_oracle_does_not_change_the_world():
    w = load_floor("small_workshop")
    before = {k: v.at for k, v in w.objects.items()}
    assert oracle.goal_true(w, make_goal(move_atom(w, "caliper", "vise_bench@bench_area")))
    assert not oracle.goal_true(w, make_goal(move_atom(w, "caliper", "main_bench@bench_area")))
    _solve(w, ("caliper", "main_bench@bench_area"))
    assert before == {k: v.at for k, v in w.objects.items()} and w.at == w.dock and not w.opened
