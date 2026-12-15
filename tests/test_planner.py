import json
from random import Random
from pathlib import Path
import pytest
from robonav.grid import parse_map, load_map
from robonav.planner import plan, compare, path_cost
from robonav.__main__ import main


def test_weighted_detour():
    grid=parse_map("S~~G\n....")
    bfs=plan(grid,"bfs")
    dijkstra=plan(grid,"dijkstra")
    astar=plan(grid,"astar")
    assert bfs.cost==7 and len(bfs.path)==4
    assert dijkstra.cost==astar.cost==5
    assert len(astar.path)==6
    for result in (bfs,dijkstra,astar):
        assert result.path[0]==grid.start and result.path[-1]==grid.goal
        assert path_cost(grid,result.path)==result.cost


def test_unreachable_and_trivial():
    grid=parse_map("S#G")
    for algorithm in ("bfs","dijkstra","astar"):
        result=plan(grid,algorithm)
        assert not result.found and result.path==() and result.cost is None
        assert result.expanded==1
        same=plan(grid,algorithm,start=grid.start,goal=grid.start)
        assert same.found and same.cost==0 and same.path==(grid.start,)
    with pytest.raises(ValueError):
        plan(grid,start=(0,1))
    with pytest.raises(ValueError):
        path_cost(grid,((0,0),(0,2)))


def test_randomized_weighted_reference():
    rng=Random(9)
    # Independent Bellman-Ford relaxation provides a simple reference.
    for _ in range(30):
        rows=[[rng.choices([".","~","#"],[6,3,2])[0] for _ in range(8)] for _ in range(6)]
        rows[0][0]="S";rows[-1][-1]="G"
        grid=parse_map("\n".join("".join(row) for row in rows))
        cells=[(r,c) for r in range(grid.height) for c in range(grid.width) if grid.passable((r,c))]
        distance={grid.start:0}
        for _ in cells:
            for cell in cells:
                if cell in distance:
                    for neighbor in grid.neighbors(cell):
                        d=distance[cell]+grid.cost(neighbor)
                        distance[neighbor]=min(distance.get(neighbor,d),d)
        expect=distance.get(grid.goal)
        for algorithm in ("dijkstra","astar"):
            result=plan(grid,algorithm)
            assert result.cost==expect
            if result.found:
                assert path_cost(grid,result.path)==expect


def test_demo_determinism_and_cli(capsys):
    p=Path(__file__).parents[1]/"maps/demo.txt"
    grid=load_map(p)
    summary=compare(grid)
    assert summary==compare(grid)
    assert summary["astar"]["found"] and summary["astar"]["cost"]==summary["dijkstra"]["cost"]
    assert main(["plan",str(p),"--algorithm","astar"])==0
    assert json.loads(capsys.readouterr().out)==summary["astar"]
