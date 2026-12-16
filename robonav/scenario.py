"""Reproducible connected synthetic grids and independent reachability reports."""
from collections import deque
from math import isfinite
from random import Random

from robonav.grid import Cell, DIRECTIONS, Grid, MAX_DIMENSION


def connectivity(grid: Grid) -> dict:
    """Flood fill from the start; distinguish goal access from full connectivity."""
    seen = {grid.start}
    queue = deque(seen)
    while queue:
        for cell in grid.neighbors(queue.popleft()):
            if cell not in seen:
                seen.add(cell)
                queue.append(cell)
    passable = grid.height * grid.width - sum(row.count("#") for row in grid.rows)
    return {
        "passable_cells": passable,
        "reachable_cells": len(seen),
        "unreachable_cells": passable - len(seen),
        "goal_reachable": grid.goal in seen,
        "fully_connected": len(seen) == passable,
    }


def generate(height: int, width: int, *, seed: int, blocked_fraction: float = 0.25,
             rough_fraction: float = 0.2) -> Grid:
    """Grow a connected floor from a random monotone start-to-goal corridor.

    Fractions refer to all cells (blocked) and non-endpoint floor (rough).
    Counts are rounded to nearest integers, ties to even.
    """
    if any(type(n) is not int or not 1 <= n <= MAX_DIMENSION for n in (height, width)):
        raise ValueError("Height and width must be integers in 1–128.")
    if height * width < 2:
        raise ValueError("A scenario needs distinct endpoints.")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer.")
    for name, value in (("blocked", blocked_fraction), ("rough", rough_fraction)):
        if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"{name} fraction must be finite and in [0, 1].")
    floor_count = height * width - round(height * width * blocked_fraction)
    if floor_count < height + width - 1:
        raise ValueError("Blocked fraction leaves too few cells for a cardinal corridor.")

    rng = Random(seed)
    start, goal = (0, 0), (height - 1, width - 1)
    moves = [(1, 0)] * (height - 1) + [(0, 1)] * (width - 1)
    rng.shuffle(moves)
    floor = {start}
    corridor = [start]
    r, c = start
    for dr, dc in moves:
        r, c = r + dr, c + dc
        floor.add((r, c))
        corridor.append((r, c))

    frontier: list[Cell] = []
    queued: set[Cell] = set()

    def add_neighbors(cell: Cell):
        r, c = cell
        for dr, dc in DIRECTIONS:
            neighbor = (r + dr, c + dc)
            if (0 <= neighbor[0] < height and 0 <= neighbor[1] < width
                    and neighbor not in floor and neighbor not in queued):
                frontier.append(neighbor)
                queued.add(neighbor)

    for cell in corridor:
        add_neighbors(cell)
    while len(floor) < floor_count:
        index = rng.randrange(len(frontier))
        cell = frontier[index]
        frontier[index] = frontier[-1]
        frontier.pop()
        queued.remove(cell)
        floor.add(cell)
        add_neighbors(cell)

    # A stable row-major ordering avoids dependence on set iteration order.
    candidates = sorted(floor - {start, goal})
    rough = set(rng.sample(candidates, round(len(candidates) * rough_fraction)))
    rows = [["#"] * width for _ in range(height)]
    for r, c in floor:
        rows[r][c] = "~" if (r, c) in rough else "."
    rows[0][0], rows[height - 1][width - 1] = "S", "G"
    return Grid(tuple("".join(row) for row in rows))
