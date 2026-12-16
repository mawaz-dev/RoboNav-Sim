import json

import pytest

from robonav.__main__ import main
from robonav.grid import load_map, parse_map
from robonav.planner import plan
from robonav.scenario import connectivity, generate


def test_seed_reproducibility_and_exact_counts():
    grids = [generate(11, 15, seed=s, blocked_fraction=.4, rough_fraction=.3)
             for s in range(12)]
    assert grids[0] == generate(11, 15, seed=0, blocked_fraction=.4, rough_fraction=.3)
    assert len({grid.rows for grid in grids}) == len(grids)
    for grid in grids:
        assert grid.summary()["blocked"] == 66
        assert grid.summary()["higher_cost"] == round((165 - 66 - 2) * .3)
        assert connectivity(grid) == {
            "passable_cells": 99, "reachable_cells": 99, "unreachable_cells": 0,
            "goal_reachable": True, "fully_connected": True,
        }
        assert plan(grid).found


@pytest.mark.parametrize("height,width,blocked", [(1, 2, 0), (2, 1, 0),
                                                  (3, 3, 4/9), (128, 128, .8)])
def test_boundary_scenarios(height, width, blocked):
    grid = generate(height, width, seed=7, blocked_fraction=blocked, rough_fraction=1)
    assert connectivity(grid)["fully_connected"]
    assert grid.summary()["higher_cost"] == height * width - grid.summary()["blocked"] - 2


@pytest.mark.parametrize("options", [
    {"height": 0}, {"width": 129}, {"height": True}, {"height": 1, "width": 1},
    {"seed": "3"}, {"blocked_fraction": float("nan")}, {"blocked_fraction": 1},
    {"rough_fraction": -0.1}, {"rough_fraction": float("inf")},
])
def test_invalid_inputs(options):
    with pytest.raises(ValueError):
        generate(**({"height": 5, "width": 5, "seed": 1} | options))


def test_reachability_distinguishes_islands_and_goal():
    grid = parse_map("SG#.")
    assert connectivity(grid) == {"passable_cells": 3, "reachable_cells": 2,
                                  "unreachable_cells": 1, "goal_reachable": True,
                                  "fully_connected": False}
    assert not connectivity(parse_map("S#G"))["goal_reachable"]


def test_cli_roundtrip_and_no_overwrite(tmp_path, capsys):
    path = tmp_path / "generated" / "map.txt"
    args = ["generate", "--seed", "17", "--height", "7", "--width", "9",
            "--output", str(path)]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["seed"] == 17 and report["fully_connected"]
    assert load_map(path) == generate(7, 9, seed=17)
    before = path.read_bytes()
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2 and path.read_bytes() == before
    capsys.readouterr()
    assert main(["connectivity", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["goal_reachable"]
    path.write_text("S#G")
    assert main(["connectivity", str(path)]) == 1
