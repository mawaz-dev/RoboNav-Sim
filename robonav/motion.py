"""Heading-aware discrete motion planning with forward and rotation actions."""
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count

from robonav.grid import DIRECTIONS, Grid

HEADINGS = ("N", "E", "S", "W")
Pose = tuple[int, int, int]


@dataclass(frozen=True)
class MotionConfig:
    heading: str = "E"
    goal_heading: str | None = None
    turn_cost: int = 2
    avoid_rough: bool = False

    def __post_init__(self):
        if self.heading not in HEADINGS or (self.goal_heading is not None
                                            and self.goal_heading not in HEADINGS):
            raise ValueError("Headings must be N, E, S or W.")
        if type(self.turn_cost) is not int or not 1 <= self.turn_cost <= 100:
            raise ValueError("Turn cost must be an integer in 1–100.")
        if type(self.avoid_rough) is not bool:
            raise ValueError("avoid_rough must be boolean.")

    def to_dict(self):
        return {"heading": self.heading, "goal_heading": self.goal_heading,
                "turn_cost": self.turn_cost, "avoid_rough": self.avoid_rough}


def transition(grid: Grid, pose: Pose, action: str, config: MotionConfig) -> tuple[Pose, int]:
    """Apply a single motion primitive and return the new pose and cost."""
    if type(pose) is not tuple or len(pose) != 3 or any(type(v) is not int for v in pose):
        raise ValueError("Invalid pose.")
    r, c, heading = pose
    if not grid.passable((r, c)) or not 0 <= heading < 4:
        raise ValueError("Invalid pose.")
    if config.avoid_rough and grid.rows[r][c] == "~":
        raise ValueError("Pose occupies forbidden rough terrain.")
    if action == "left":
        return (r, c, (heading - 1) % 4), config.turn_cost
    if action == "right":
        return (r, c, (heading + 1) % 4), config.turn_cost
    if action != "forward":
        raise ValueError("Unknown motion primitive.")
    dr, dc = DIRECTIONS[heading]
    cell = (r + dr, c + dc)
    if not grid.passable(cell) or (config.avoid_rough and grid.rows[cell[0]][cell[1]] == "~"):
        raise ValueError("Forward motion is blocked.")
    return (*cell, heading), grid.cost(cell)


def _successors(grid, pose, config):
    for action in ("forward", "left", "right"):
        try:
            new, cost = transition(grid, pose, action, config)
        except ValueError:
            continue
        yield action, new, cost


def _satisfied(pose, goal, config):
    return pose[:2] == goal and (config.goal_heading is None
                                or HEADINGS[pose[2]] == config.goal_heading)


def replay(grid: Grid, actions: tuple[str, ...], config: MotionConfig) -> list[dict]:
    """Validate and record each primitive, including rotations at one cell."""
    pose = (*grid.start, HEADINGS.index(config.heading))
    total = 0

    def state(step, action):
        return {"step": step, "position": list(pose[:2]), "heading": HEADINGS[pose[2]],
                "action": action, "cost_so_far": total}

    records = [state(0, "start")]
    for index, action in enumerate(actions, 1):
        pose, cost = transition(grid, pose, action, config)
        total += cost
        records.append(state(index, action))
    if not _satisfied(pose, grid.goal, config):
        raise ValueError("Motion sequence does not satisfy the goal pose.")
    return records


def plan_motion(grid: Grid, config: MotionConfig = MotionConfig(), *, algorithm="astar") -> dict:
    """Search over (row, column, heading); Manhattan distance lower-bounds cost."""
    if algorithm not in ("astar", "dijkstra"):
        raise ValueError("Motion planner supports astar or dijkstra.")
    start, goal = (*grid.start, HEADINGS.index(config.heading)), grid.goal

    def heuristic(pose):
        if algorithm == "dijkstra":
            return 0
        return abs(pose[0] - goal[0]) + abs(pose[1] - goal[1])

    order = count()
    queue = [(heuristic(start), 0, next(order), start)]
    best, parent = {start: 0}, {start: None}
    expanded = 0
    common = {"schema_version": 1, "mode": "motion", "algorithm": algorithm,
              "config": config.to_dict(), "map": list(grid.rows)}
    while queue:
        _, cost, _, pose = heappop(queue)
        if cost != best[pose]:
            continue
        expanded += 1
        if _satisfied(pose, goal, config):
            reverse = []
            while parent[pose] is not None:
                previous, action = parent[pose]
                reverse.append(action)
                pose = previous
            actions = tuple(reversed(reverse))
            records = replay(grid, actions, config)
            if records[-1]["cost_so_far"] != cost:
                raise RuntimeError("Motion replay cost differs from search cost.")
            return {**common, "status": "reached_goal", "cost": cost,
                    "expanded": expanded, "forward_moves": actions.count("forward"),
                    "turns": len(actions) - actions.count("forward"), "records": records}
        for action, new, edge in _successors(grid, pose, config):
            candidate = cost + edge
            if new not in best or candidate < best[new]:
                best[new] = candidate
                parent[new] = (pose, action)
                heappush(queue, (candidate + heuristic(new), candidate, next(order), new))
    return {**common, "status": "unreachable", "cost": None, "expanded": expanded,
            "forward_moves": 0, "turns": 0, "records": []}
