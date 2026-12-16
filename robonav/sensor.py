"""Idealized cardinal ray sensing and optimistic planning in a static world."""
from robonav.grid import Cell, DIRECTIONS, Grid
from robonav.planner import Algorithm, plan

MAX_RANGE = 16
MAX_SENSOR_TICKS = 1024


def observe(grid: Grid, position: Cell, radius: int) -> dict[Cell, str]:
    """Sense the occupied tile and four rays; a wall terminates its ray."""
    if type(radius) is not int or not 1 <= radius <= MAX_RANGE:
        raise ValueError("Sensor radius must be an integer in 1–16.")
    if not grid.passable(position):
        raise ValueError("Sensor origin must be passable.")
    r, c = position
    visible = {position: grid.rows[r][c]}
    for dr, dc in DIRECTIONS:
        for distance in range(1, radius + 1):
            cell = (r + distance * dr, c + distance * dc)
            if not grid.contains(cell):
                break
            tile = grid.rows[cell[0]][cell[1]]
            visible[cell] = tile
            if tile == "#":
                break
    return visible


def belief_grid(height: int, width: int, start: Cell, goal: Cell,
                known: dict[Cell, str]) -> Grid:
    """Construct a plan-able grid from dimensions, endpoints and observations.

    Unknown tiles are optimistically considered normal floor. Only
    observations supply terrain and obstacle information to the planner.
    """
    rows = [["."] * width for _ in range(height)]
    for (r, c), tile in known.items():
        rows[r][c] = tile
    rows[start[0]][start[1]] = "S"
    rows[goal[0]][goal[1]] = "G"
    return Grid(tuple("".join(row) for row in rows))


def run_sensor(grid: Grid, *, radius: int = 2, algorithm: Algorithm = "astar",
               max_ticks: int = 256) -> dict:
    """Discover a static world and plan on the accumulated optimistic belief.

    The simulator knows the ground truth for sensing and validating moves.
    The planner receives only a derived belief grid.
    """
    if type(max_ticks) is not int or not 1 <= max_ticks <= MAX_SENSOR_TICKS:
        raise ValueError("Sensor tick limit must be an integer in 1–1024.")
    if algorithm not in ("bfs", "dijkstra", "astar"):
        raise ValueError("Unsupported planning algorithm.")
    known: dict[Cell, str] = {}
    position = grid.start
    start, goal = grid.start, grid.goal
    route: tuple[Cell, ...] = ()
    route_index = 0
    records = []
    total_cost = planning_calls = expanded_total = 0
    status = "tick_limit"
    for tick in range(max_ticks):
        visible = observe(grid, position, radius)
        new = {cell: tile for cell, tile in visible.items() if cell not in known}
        known.update(new)
        expanded = None
        if tick == 0 or new:
            belief = belief_grid(grid.height, grid.width, start, goal, known)
            result = plan(belief, algorithm, start=position)
            route, route_index = result.path, 0
            expanded = result.expanded
            expanded_total += expanded
            planning_calls += 1
        previous = position
        if not route:
            action = status = "unreachable"
        else:
            candidate = route[route_index + 1]
            # A sensor with radius >= 1 observes every immediate neighbor.
            if (candidate not in known or known[candidate] == "#"
                    or candidate not in grid.neighbors(position)):
                raise RuntimeError("Attempted a move into an unknown or blocked cell.")
            position = candidate
            route_index += 1
            total_cost += grid.cost(position)
            action = "move"
        records.append({
            "tick": tick, "from": list(previous), "position": list(position),
            "action": action, "cost_so_far": total_cost,
            "new_observations": [{"cell": list(cell), "tile": tile}
                                 for cell, tile in sorted(new.items())],
            "known_cells": len(known), "replanned": expanded is not None,
            "expanded": expanded,
        })
        if position == goal:
            status = "reached_goal"
            break
        if status == "unreachable":
            break
    return {
        "status": status, "algorithm": algorithm, "radius": radius,
        "map": list(grid.rows), "start": list(start), "goal": list(goal),
        "ticks": len(records), "moves": sum(r["action"] == "move" for r in records),
        "cost": total_cost, "known_cells": len(known),
        "total_cells": grid.height * grid.width,
        "planning_calls": planning_calls, "expanded_total": expanded_total,
        "records": records,
    }
