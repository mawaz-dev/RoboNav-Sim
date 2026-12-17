"""Deterministic property-based checks over diverse synthetic environments."""
import json

from hypothesis import given, settings, strategies as st

from robonav.dynamic import ObstacleEvent, run_dynamic
from robonav.experiment import audit_experiment, run_experiment
from robonav.grid import Grid, parse_map
from robonav.jsonio import decode_json
from robonav.motion import MotionConfig, plan_motion
from robonav.planner import plan, path_cost
from robonav.scenario import generate, connectivity
from robonav.sensor import run_sensor

PROPERTY = settings(max_examples=50, derandomize=True, deadline=None, database=None)


@st.composite
def grids(draw):
    h = draw(st.integers(2, 6))
    w = draw(st.integers(2, 7))
    cells = draw(st.lists(st.sampled_from([".", ".", "~", "#"]), min_size=h*w, max_size=h*w))
    cells[0], cells[-1] = "S", "G"
    return Grid(tuple("".join(cells[r*w:(r+1)*w]) for r in range(h)))


def reference(grid):
    """Independent repeated edge relaxation for weighted distances."""
    cells = [(r,c) for r in range(grid.height) for c in range(grid.width) if grid.rows[r][c] != "#"]
    costs = {grid.start: 0}
    for _ in cells:
        changed = False
        for r,c in cells:
            if (r,c) not in costs:
                continue
            for nr,nc in ((r-1,c),(r,c+1),(r+1,c),(r,c-1)):
                if not (0 <= nr < grid.height and 0 <= nc < grid.width):
                    continue
                tile = grid.rows[nr][nc]
                if tile == "#":
                    continue
                d = costs[(r,c)] + (3 if tile == "~" else 1)
                if d < costs.get((nr,nc), float("inf")):
                    costs[nr,nc] = d
                    changed = True
        if not changed:
            break
    return costs.get(grid.goal)


@PROPERTY
@given(grids())
def test_planners_match_independent_reference(grid):
    optimal = reference(grid)
    for algorithm in ("astar", "dijkstra"):
        result = plan(grid, algorithm)
        assert result.cost == optimal
        if result.found:
            assert path_cost(grid, result.path) == optimal
    bfs = plan(grid, "bfs")
    assert bfs.found == (optimal is not None)
    if bfs.found:
        assert bfs.cost >= optimal
        assert path_cost(grid, bfs.path) == bfs.cost


@PROPERTY
@given(st.integers(3, 12), st.integers(3, 12), st.integers(-10000, 10000),
       st.integers(0, 40), st.integers(0, 100))
def test_generated_map_exact_counts_and_serialization(h,w,seed,blocked,rough):
    grid = generate(h,w,seed=seed,blocked_fraction=blocked/100,rough_fraction=rough/100)
    summary = grid.summary()
    assert summary["blocked"] == round(h*w*(blocked/100))
    assert summary["higher_cost"] == round((h*w-summary["blocked"]-2)*(rough/100))
    assert connectivity(grid)["fully_connected"]
    assert parse_map("\n".join(grid.rows)+"\n") == grid
    assert generate(h,w,seed=seed,blocked_fraction=blocked/100,rough_fraction=rough/100) == grid


@PROPERTY
@given(grids(), st.integers(1, 4))
def test_sensor_trace_is_collision_free_and_failure_sound(grid,radius):
    trace = run_sensor(grid, radius=radius, max_ticks=120)
    known = {}
    previous = grid.start
    accumulated = 0
    for record in trace["records"]:
        for entry in record["new_observations"]:
            cell = tuple(entry["cell"])
            assert cell not in known and entry["tile"] == grid.rows[cell[0]][cell[1]]
            known[cell] = entry["tile"]
        cell = tuple(record["position"])
        if record["action"] == "move":
            assert cell in grid.neighbors(previous) and known[cell] != "#"
            accumulated += grid.cost(cell)
        else:
            assert cell == previous
        assert record["cost_so_far"] == accumulated
        previous = cell
    assert len(known) == trace["known_cells"]
    if trace["status"] == "reached_goal":
        assert previous == grid.goal
    elif trace["status"] == "unreachable":
        assert reference(grid) is None


@PROPERTY
@given(grids(), st.sampled_from(["N","E","S","W"]),
       st.sampled_from([None,"N","E","S","W"]), st.integers(1,10), st.booleans())
def test_pose_search_optimality_and_trace(grid,heading,goal_heading,turn_cost,avoid_rough):
    config = MotionConfig(heading,goal_heading,turn_cost,avoid_rough)
    a = plan_motion(grid,config)
    d = plan_motion(grid,config,algorithm="dijkstra")
    assert a["status"] == d["status"] and a["cost"] == d["cost"]
    if a["status"] == "reached_goal":
        assert a["records"][-1]["position"] == list(grid.goal)
        assert a["records"][-1]["cost_so_far"] == a["cost"]
        if goal_heading:
            assert a["records"][-1]["heading"] == goal_heading
        if avoid_rough:
            assert all(grid.rows[r["position"][0]][r["position"][1]] != "~" for r in a["records"])


@PROPERTY
@given(st.integers(-1000,1000), st.integers(0,4))
def test_dynamic_overlay_never_moves_into_blocked_cell(seed,removal_tick):
    grid = generate(5,7,seed=seed,blocked_fraction=.2)
    cell = next((r,c) for r in range(grid.height) for c in range(grid.width)
                if grid.passable((r,c)) and (r,c) not in (grid.start,grid.goal))
    events = (ObstacleEvent(0,cell,True),)
    if removal_tick:
        events += (ObstacleEvent(removal_tick,cell,False),)
    trace = run_dynamic(grid,events,max_ticks=50)
    blocked = set();previous = grid.start;cost = 0
    for rec in trace["records"]:
        for event in rec["events"]:
            c = tuple(event["cell"])
            if event["blocked"]: blocked.add(c)
            else: blocked.remove(c)
        pos = tuple(rec["position"])
        assert pos not in blocked
        if rec["action"] == "move":
            assert pos in grid.neighbors(previous)
            cost += grid.cost(pos)
        else:
            assert pos == previous
        assert rec["cost_so_far"] == cost
        previous = pos


@PROPERTY
@given(grids(), st.sampled_from(["bfs","dijkstra","astar"]))
def test_experiment_bundle_reproducible_and_tamper_detection(grid,algorithm):
    manifest = {"schema_version":1,"runs":[{"id":"run","mode":"static",
                 "map":list(grid.rows),"algorithm":algorithm,"options":{}}]}
    first = run_experiment(manifest)
    assert audit_experiment(first)["valid"]
    restored = decode_json(json.dumps(first).encode(),max_bytes=2**20)
    assert restored == first and audit_experiment(restored)["valid"]
    restored["summary"][0]["expanded"] += 1
    assert not audit_experiment(restored)["valid"]
