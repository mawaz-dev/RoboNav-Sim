import json

import pytest

from robonav.__main__ import main
from robonav.dynamic import ObstacleEvent, load_events, run_dynamic
from robonav.grid import parse_map


def test_mid_route_obstacle_replans_without_collision():
    grid = parse_map("S..G\n....")
    trace = run_dynamic(grid, (ObstacleEvent(1, (0, 2), True),))
    assert trace["status"] == "reached_goal"
    assert trace["moves"] == trace["cost"] == 5
    assert trace["planning_calls"] == 2
    assert trace["records"][0]["position"] == [0, 1]
    assert trace["records"][1]["replanned"]
    assert all(r["position"] != [0, 2] for r in trace["records"])
    assert grid.rows == ("S..G", "....")


def test_wait_for_removal_preserves_original_terrain():
    trace = run_dynamic(parse_map("S~G"), (ObstacleEvent(0, (0, 1), True),
                                         ObstacleEvent(2, (0, 1), False)))
    assert trace["status"] == "reached_goal"
    assert trace["waits"] == 2 and trace["cost"] == 4
    assert trace["planning_calls"] == 2
    assert [r["action"] for r in trace["records"]] == ["wait", "wait", "move", "move"]


def test_unreachable_and_tick_limit_are_distinct():
    grid = parse_map("S.G")
    assert run_dynamic(grid, (ObstacleEvent(0, (0, 1), True),))["status"] == "unreachable"
    assert run_dynamic(grid, (), max_ticks=1)["status"] == "tick_limit"


@pytest.mark.parametrize("events", [
    (ObstacleEvent(-1, (0, 1), True),),
    (ObstacleEvent(0, (0, 0), True),),
    (ObstacleEvent(0, (0, 1), False),),
    (ObstacleEvent(0, (0, 1), True), ObstacleEvent(0, (0, 1), False)),
    (ObstacleEvent(0, (0, 1), 1),),
    (ObstacleEvent(0, (0, 10), True),),
    (ObstacleEvent(0, (1, 1), True),),
    (ObstacleEvent(0, (0, 1), True), ObstacleEvent(1, (0, 1), True)),
])
def test_invalid_schedules(events):
    with pytest.raises(ValueError):
        run_dynamic(parse_map("S.G\n.#."), events)


def test_event_on_occupied_cell_is_rejected():
    with pytest.raises(ValueError, match="robot at tick 1"):
        run_dynamic(parse_map("S..G"), (ObstacleEvent(1, (0, 1), True),))


def test_simultaneous_events_and_determinism():
    grid = parse_map("S...G\n.....\n.....")
    events = (ObstacleEvent(1, (0, 2), True), ObstacleEvent(1, (1, 1), True),
              ObstacleEvent(3, (0, 2), False))
    trace = run_dynamic(grid, events)
    assert trace == run_dynamic(grid, events)
    active = set()
    for rec in trace["records"]:
        for event in rec["events"]:
            cell = tuple(event["cell"])
            if event["blocked"]:
                active.add(cell)
            else:
                active.remove(cell)
        assert tuple(rec["position"]) not in active
        if rec["action"] == "move":
            assert tuple(rec["position"]) in grid.neighbors(tuple(rec["from"]))
    assert trace["status"] == "reached_goal"


def test_cli_trace_and_input_validation(tmp_path, capsys):
    grid = tmp_path / "map.txt"
    grid.write_text("S..G\n....")
    events = tmp_path / "events.json"
    events.write_text('[{"tick":1,"cell":[0,2],"blocked":true}]')
    out = tmp_path / "trace.json"
    assert main(["dynamic", str(grid), "--events", str(events), "--output", str(out)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "reached_goal"
    assert json.loads(out.read_text())["moves"] == 5
    events.write_text('[{"tick":1,"cell":"02","blocked":true}]')
    with pytest.raises(ValueError):
        load_events(events)
    events.write_bytes(b" " * 32769)
    with pytest.raises(ValueError, match="byte limit"):
        load_events(events)
