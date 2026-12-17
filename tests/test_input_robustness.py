import pytest

from robonav.dynamic import load_events
from robonav.experiment import load_json
from robonav.grid import parse_map
from robonav.jsonio import decode_json
from robonav.motion import MotionConfig, transition
from robonav.scenario import generate


@pytest.mark.parametrize("raw", [
    b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}', b'{"a":1e309}',
    b'\xff', b'['*40+b'0'+b']'*40, b'', b'{"a":',
])
def test_strict_json_decoder(raw):
    with pytest.raises(ValueError):
        decode_json(raw,max_bytes=1024)


def test_strict_json_valid_and_byte_limit():
    assert decode_json(b'{"a":[1,2.5,true,null]}',max_bytes=64) == {"a":[1,2.5,True,None]}
    with pytest.raises(ValueError):
        decode_json(b'{"x":1}',max_bytes=3)


@pytest.mark.parametrize("raw", [
    b'[{"tick":0,"tick":1,"cell":[0,1],"blocked":true}]',
    b'[{"tick":NaN,"cell":[0,1],"blocked":true}]',
])
def test_event_loader_rejects_ambiguous_json(tmp_path,raw):
    p = tmp_path / "events.json";p.write_bytes(raw)
    with pytest.raises(ValueError):
        load_events(p)


def test_experiment_rejects_nonfinite_json(tmp_path):
    p = tmp_path / "experiment.json";p.write_text('{"schema_version":1,"runs":[],"extra":1e309}')
    with pytest.raises(ValueError,match="Non-finite"):
        load_json(p)


@pytest.mark.parametrize("cell", [(True,0), (0.5,1), (0,), [0,0], None, ("0",1)])
def test_grid_invalid_coordinates_are_not_passable(cell):
    grid = parse_map("SG")
    assert not grid.contains(cell) and not grid.passable(cell)
    with pytest.raises(ValueError):
        grid.neighbors(cell)


@pytest.mark.parametrize("pose", [(True,0,0), (0,0,True), (0,0), [0,0,1], None])
def test_motion_invalid_pose_is_rejected(pose):
    with pytest.raises(ValueError):
        transition(parse_map("SG"),pose,"forward",MotionConfig())


def test_huge_fraction_rejected_without_overflow():
    with pytest.raises(ValueError):
        generate(3,3,seed=0,blocked_fraction=10**400)
