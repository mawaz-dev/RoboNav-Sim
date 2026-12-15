from pathlib import Path
import pytest
from robonav.grid import Grid, InvalidMap, MAX_BYTES, load_map, parse_map
from robonav.__main__ import main
import json


def test_map_and_motion_contract():
    grid = parse_map("S~.\n.#G\n")
    assert grid.height == 2 and grid.width == 3
    assert grid.start == (0, 0) and grid.goal == (1, 2)
    assert grid.neighbors((0, 0)) == ((0, 1), (1, 0))
    assert grid.cost((0, 1)) == 3 and grid.cost(grid.goal) == 1
    assert not grid.passable((-1, 0))
    with pytest.raises(ValueError):
        grid.cost((1, 1))
    with pytest.raises(ValueError):
        grid.neighbors((1, 1))
    assert parse_map("S~.\r\n.#G\r\n") == grid


@pytest.mark.parametrize("text", ["", "S", "SSG", "SG\n.", "S G", "S?G", "S\n\nG", "S\rG", "S"+"."*128+"G"])
def test_invalid_maps(text):
    with pytest.raises(InvalidMap):
        parse_map(text)


def test_file_limit_and_missing(tmp_path):
    path = tmp_path / "huge.txt"
    path.write_bytes(b"." * (MAX_BYTES + 1))
    with pytest.raises(InvalidMap):
        load_map(path)
    with pytest.raises(InvalidMap):
        load_map(tmp_path / "missing.txt")


def test_immutable_grid_and_demo_cli(capsys):
    grid = load_map(Path(__file__).parents[1] / "maps/demo.txt")
    assert grid.start == (1,1)
    assert grid.goal == (9,16)
    assert main(["inspect",str(Path(__file__).parents[1] / "maps/demo.txt")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["width"] == 18 and result["height"] == 12
    assert result["blocked"] > 0
    with pytest.raises(InvalidMap):
        Grid(["SG"])
