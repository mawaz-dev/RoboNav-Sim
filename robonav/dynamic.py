"""Bounded dynamic obstacle simulation with event-driven global replanning."""
from dataclasses import dataclass
from pathlib import Path

from robonav.grid import Cell, Grid
from robonav.jsonio import decode_json
from robonav.planner import Algorithm, plan

MAX_TICKS = 4096
MAX_EVENTS = 128
MAX_EVENT_BYTES = 32768


@dataclass(frozen=True)
class ObstacleEvent:
    tick: int
    cell: Cell
    blocked: bool

    def to_dict(self):
        return {"tick": self.tick, "cell": list(self.cell), "blocked": self.blocked}


def load_events(path: str | Path) -> tuple[ObstacleEvent, ...]:
    """Read only a bounded JSON array; do not coerce arbitrary input types."""
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_EVENT_BYTES + 1)
        if len(raw) > MAX_EVENT_BYTES:
            raise ValueError("Event file exceeds the byte limit.")
        items = decode_json(raw, max_bytes=MAX_EVENT_BYTES)
    except OSError as exc:
        raise ValueError("Cannot read obstacle event JSON.") from exc
    if not isinstance(items, list) or len(items) > MAX_EVENTS:
        raise ValueError("Expected an event list with at most 128 entries.")
    events = []
    for item in items:
        if not isinstance(item, dict) or set(item) != {"tick", "cell", "blocked"}:
            raise ValueError("Each event needs tick, cell and blocked fields.")
        cell = item["cell"]
        if not isinstance(cell, list) or len(cell) != 2:
            raise ValueError("Event cell must contain two coordinates.")
        events.append(ObstacleEvent(item["tick"], tuple(cell), item["blocked"]))
    return tuple(events)


def _schedule(grid: Grid, events: tuple[ObstacleEvent, ...], max_ticks: int):
    if type(max_ticks) is not int or not 1 <= max_ticks <= MAX_TICKS:
        raise ValueError("Tick limit must be an integer in 1–4096.")
    if len(events) > MAX_EVENTS:
        raise ValueError("Too many obstacle events.")
    by_tick: dict[int, list[ObstacleEvent]] = {}
    seen = set()
    for event in events:
        if not isinstance(event, ObstacleEvent):
            raise ValueError("Expected ObstacleEvent values.")
        if type(event.tick) is not int or not 0 <= event.tick < max_ticks:
            raise ValueError("Event tick is outside the simulation horizon.")
        if (type(event.cell) is not tuple or len(event.cell) != 2
                or any(type(x) is not int for x in event.cell)
                or not grid.passable(event.cell) or event.cell in (grid.start, grid.goal)):
            raise ValueError("Events require passable non-endpoint map cells.")
        if type(event.blocked) is not bool:
            raise ValueError("Event blocked must be a boolean.")
        key = (event.tick, event.cell)
        if key in seen:
            raise ValueError("Duplicate event for a cell on the same tick.")
        seen.add(key)
        by_tick.setdefault(event.tick, []).append(event)
    active = set()
    for tick in sorted(by_tick):
        for event in by_tick[tick]:
            if event.blocked == (event.cell in active):
                raise ValueError("Event must change the temporary obstacle state.")
            if event.blocked:
                active.add(event.cell)
            else:
                active.remove(event.cell)
    return by_tick


def _overlay(grid: Grid, blocked: set[Cell]) -> Grid:
    rows = [list(row) for row in grid.rows]
    for r, c in blocked:
        rows[r][c] = "#"
    return Grid(tuple("".join(row) for row in rows))


def run_dynamic(grid: Grid, events: tuple[ObstacleEvent, ...], *,
                algorithm: Algorithm = "astar", max_ticks: int = 256) -> dict:
    """Apply each tick's events, replan from current position, then move or wait.

    Obstacles may not materialize on the occupied cell. Such a schedule is
    invalid and raises rather than passing through an obstacle. A missing
    route waits for future scheduled changes, otherwise ends unreachable.
    """
    if algorithm not in ("bfs", "dijkstra", "astar"):
        raise ValueError("Unsupported planning algorithm.")
    schedule = _schedule(grid, events, max_ticks)
    last_event = max(schedule, default=-1)
    active: set[Cell] = set()
    current = grid
    position = grid.start
    route: tuple[Cell, ...] = ()
    route_index = 0
    cost = 0
    replans = 0
    expanded_total = 0
    records = []
    status = "tick_limit"

    for tick in range(max_ticks):
        changes = schedule.get(tick, [])
        if any(event.blocked and event.cell == position for event in changes):
            raise ValueError(f"Obstacle would appear on the robot at tick {tick}.")
        for event in changes:
            if event.blocked:
                active.add(event.cell)
            else:
                active.remove(event.cell)
        if changes:
            current = _overlay(grid, active)
        expanded = None
        if tick == 0 or changes:
            result = plan(current, algorithm, start=position)
            route = result.path
            route_index = 0
            expanded = result.expanded
            expanded_total += expanded
            replans += 1
        previous = position
        if route:
            candidate = route[route_index + 1]
            if candidate not in current.neighbors(position):
                raise RuntimeError("Planner produced an invalid dynamic transition.")
            position = candidate
            route_index += 1
            cost += current.cost(position)
            action = "move"
        elif tick < last_event:
            action = "wait"
        else:
            action = "unreachable"
            status = "unreachable"
        records.append({
            "tick": tick, "from": list(previous), "position": list(position),
            "action": action, "cost_so_far": cost, "replanned": expanded is not None,
            "expanded": expanded, "events": [event.to_dict() for event in changes],
        })
        if position == grid.goal:
            status = "reached_goal"
            break
        if status == "unreachable":
            break

    return {
        "status": status, "algorithm": algorithm, "map": list(grid.rows),
        "start": list(grid.start), "goal": list(grid.goal),
        "ticks": len(records), "moves": sum(r["action"] == "move" for r in records),
        "waits": sum(r["action"] == "wait" for r in records),
        "cost": cost, "planning_calls": replans, "expanded_total": expanded_total,
        "records": records,
    }
