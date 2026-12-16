import json

from PIL import Image
import pytest

from robonav.__main__ import main
from robonav.grid import load_map, parse_map
from robonav.sensor import belief_grid, observe, run_sensor
from robonav.sensor_render import export_sensor


def test_rays_stop_at_first_wall_and_radius():
    grid = parse_map("S.#.G\n.....\n.....")
    assert observe(grid, grid.start, 4) == {
        (0, 0): "S", (0, 1): ".", (0, 2): "#",
        (1, 0): ".", (2, 0): ".",
    }
    assert observe(grid, grid.start, 1) == {(0, 0): "S", (0, 1): ".", (1, 0): "."}


def test_unseen_ground_truth_cannot_change_belief():
    a = parse_map("S..G\n....")
    b = parse_map("S.#G\n..~.")
    obs_a, obs_b = observe(a, a.start, 1), observe(b, b.start, 1)
    assert obs_a == obs_b
    assert belief_grid(a.height, a.width, a.start, a.goal, obs_a) == a
    assert belief_grid(b.height, b.width, b.start, b.goal, obs_b) == a
    assert run_sensor(a, radius=1)["records"][0] == run_sensor(b, radius=1)["records"][0]


def test_discovery_detour_and_auditable_observations():
    grid = load_map("maps/sensor-discovery.txt")
    trace = run_sensor(grid, radius=2)
    assert trace == run_sensor(grid, radius=2)
    assert trace["status"] == "reached_goal"
    known = {}
    previous = grid.start
    cost = 0
    for record in trace["records"]:
        observed = observe(grid, previous, 2)
        for entry in record["new_observations"]:
            cell = tuple(entry["cell"])
            assert cell not in known and observed[cell] == entry["tile"]
            known[cell] = entry["tile"]
        assert len(known) == record["known_cells"]
        assert all(known[cell] == tile for cell, tile in observed.items())
        cell = tuple(record["position"])
        assert cell in known and known[cell] != "#"
        assert cell in grid.neighbors(previous)
        cost += grid.cost(cell)
        assert record["cost_so_far"] == cost
        previous = cell
    assert previous == grid.goal and trace["cost"] == cost
    assert trace["planning_calls"] > 1
    assert trace["known_cells"] < trace["total_cells"]


def test_unreachable_and_tick_limit():
    assert run_sensor(parse_map("S#G"), radius=1)["status"] == "unreachable"
    assert run_sensor(parse_map("S..G"), radius=1, max_ticks=1)["status"] == "tick_limit"


@pytest.mark.parametrize("radius", [0, 17, True, 1.1])
def test_invalid_radius(radius):
    with pytest.raises(ValueError):
        run_sensor(parse_map("SG"), radius=radius)


@pytest.mark.parametrize("ticks", [0, 1025, True])
def test_invalid_horizon(ticks):
    with pytest.raises(ValueError):
        run_sensor(parse_map("SG"), max_ticks=ticks)


def test_cli_real_media_and_trace(tmp_path, capsys):
    path = tmp_path / "map.txt"
    path.write_text("S..G\n....")
    out = tmp_path / "sensor"
    assert main(["sensor", str(path), "--radius", "1", "--output", str(out)]) == 0
    report = json.loads(capsys.readouterr().out)
    trace = json.loads((out / "sensor-trace.json").read_text())
    assert report["status"] == trace["status"] == "reached_goal"
    with Image.open(out / "sensor.png") as im:
        im.verify()
    with Image.open(out / "sensor.gif") as im:
        assert im.n_frames == trace["ticks"]
        for frame in range(im.n_frames):
            im.seek(frame)
            im.load()
    with pytest.raises(FileExistsError):
        export_sensor(trace, out)


def test_rough_cells_observed_before_entry():
    trace = run_sensor(parse_map("S~G"), radius=1)
    assert trace["cost"] == 4
    assert trace["records"][0]["cost_so_far"] == 3
    assert {"cell": [0, 1], "tile": "~"} in trace["records"][0]["new_observations"]
