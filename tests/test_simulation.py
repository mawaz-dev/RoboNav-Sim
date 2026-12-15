from dataclasses import replace
import json
from PIL import Image
import pytest
from robonav.grid import parse_map
from robonav.planner import plan
from robonav.simulation import simulate
from robonav.render import export_playback, MAX_FRAMES
from robonav.__main__ import main


def test_stepwise_cost_and_collision_validation():
    grid=parse_map("S~G\n...")
    result=plan(grid,"astar")
    states=simulate(grid,result)
    assert states[0].step==0 and states[0].cost_so_far==0
    assert states[-1].position==grid.goal and states[-1].cost_so_far==result.cost
    for a,b in zip(states,states[1:]):
        assert b.position in grid.neighbors(a.position)
        assert b.cost_so_far-a.cost_so_far==grid.cost(b.position)
    with pytest.raises(ValueError):
        simulate(grid,replace(result,cost=result.cost+1))
    with pytest.raises(ValueError):
        simulate(grid,replace(result,path=(grid.start,grid.goal)))
    with pytest.raises(ValueError):
        simulate(parse_map("S#G"),plan(parse_map("S#G")))


def test_trace_and_real_frame_export(tmp_path):
    grid=parse_map("S..\n.#G")
    trace=export_playback(grid,plan(grid),tmp_path)
    assert json.loads((tmp_path/"trace.json").read_text())==trace
    with Image.open(tmp_path/"route.png") as image:
        image.verify()
    with Image.open(tmp_path/"route.gif") as video:
        assert video.n_frames==len(trace["states"])
        assert video.n_frames<=MAX_FRAMES
    assert trace["states"][-1]["position"]==list(grid.goal)


def test_simulate_cli_unreachable(tmp_path,capsys):
    path=tmp_path/"blocked.txt";path.write_text("S#G")
    output=tmp_path/"out"
    assert main(["simulate",str(path),"--output",str(output)])==1
    assert json.loads(capsys.readouterr().out)["found"] is False
    assert not output.exists()
