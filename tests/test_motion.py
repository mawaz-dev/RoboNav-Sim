import json

import pytest

from robonav.__main__ import main
from robonav.grid import parse_map
from robonav.motion import MotionConfig, plan_motion, replay, transition
from robonav.scenario import generate


def test_required_initial_and_terminal_heading():
    trace = plan_motion(parse_map("SG"), MotionConfig("W", "N", 2))
    assert trace["status"] == "reached_goal"
    assert trace["forward_moves"] == 1 and trace["turns"] == 3 and trace["cost"] == 7
    assert trace["records"][-1]["heading"] == "N"
    assert trace["records"][-1]["position"] == [0, 1]


def test_turn_cost_changes_route_and_terrain_constraint():
    grid = parse_map("S~~~G\n.....")
    low = plan_motion(grid, MotionConfig(turn_cost=1))
    high = plan_motion(grid, MotionConfig(turn_cost=4))
    assert low["forward_moves"] == 6 and low["turns"] == 3 and low["cost"] == 9
    assert high["forward_moves"] == 4 and high["turns"] == 0 and high["cost"] == 10
    restricted = plan_motion(grid, MotionConfig(turn_cost=4, avoid_rough=True))
    assert restricted["cost"] == 18
    assert restricted["forward_moves"] == 6


def test_transition_and_replay_reject_illegal_actions():
    grid = parse_map("S#G\n...")
    config = MotionConfig()
    with pytest.raises(ValueError):
        transition(grid, (0, 0, 1), "forward", config)
    with pytest.raises(ValueError):
        replay(grid, ("left",), config)
    with pytest.raises(ValueError):
        transition(grid, (0, 0, 1), "backward", config)
    assert transition(grid, (0, 0, 1), "right", config) == ((0, 0, 2), 2)


def test_unreachable_due_to_terrain():
    result = plan_motion(parse_map("S~G"), MotionConfig(avoid_rough=True))
    assert result["status"] == "unreachable" and result["cost"] is None
    assert result["records"] == []


@pytest.mark.parametrize("kwargs", [{"heading": "X"}, {"goal_heading": "P"},
                                    {"turn_cost": 0}, {"turn_cost": 101},
                                    {"turn_cost": True}, {"avoid_rough": 1}])
def test_invalid_config(kwargs):
    with pytest.raises(ValueError):
        MotionConfig(**kwargs)


def test_randomized_a_star_matches_dijkstra_and_independent_replay():
    directions = {"N": (-1, 0), "E": (0, 1), "S": (1, 0), "W": (0, -1)}
    headings = tuple(directions)
    for seed in range(10):
        grid = generate(5, 8, seed=seed)
        config = MotionConfig(headings[seed % 4], headings[(seed+1) % 4],
                              turn_cost=1+seed, avoid_rough=seed % 2 == 0)
        a = plan_motion(grid, config)
        d = plan_motion(grid, config, algorithm="dijkstra")
        assert a["cost"] == d["cost"]
        if a["status"] == "unreachable":
            continue
        for previous, current in zip(a["records"], a["records"][1:]):
            old = tuple(previous["position"])
            pos = tuple(current["position"])
            if current["action"] == "forward":
                dr, dc = directions[previous["heading"]]
                assert pos == (old[0]+dr, old[1]+dc)
                assert grid.passable(pos) and current["heading"] == previous["heading"]
                if config.avoid_rough:
                    assert grid.rows[pos[0]][pos[1]] != "~"
                delta = grid.cost(pos)
            else:
                assert pos == old
                shift = -1 if current["action"] == "left" else 1
                assert current["heading"] == headings[(headings.index(previous["heading"])+shift)%4]
                delta = config.turn_cost
            assert current["cost_so_far"] - previous["cost_so_far"] == delta
        assert tuple(a["records"][-1]["position"]) == grid.goal
        assert a["records"][-1]["heading"] == config.goal_heading


def test_cli_exports_trace_and_does_not_overwrite(tmp_path, capsys):
    path = tmp_path / "map.txt"
    path.write_text("SG")
    out = tmp_path / "motion.json"
    args = ["motion", str(path), "--heading", "E", "--goal-heading", "S", "--output", str(out)]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["cost"] == 3
    trace = json.loads(out.read_text())
    assert trace["records"][-1]["heading"] == "S"
    with pytest.raises(SystemExit):
        main(args)
    assert json.loads(out.read_text()) == trace
