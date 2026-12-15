"""Deterministic BFS, Dijkstra and A* for weighted cardinal grid worlds."""
from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from typing import Literal

from robonav.grid import Cell, Grid

Algorithm = Literal["bfs", "dijkstra", "astar"]


@dataclass(frozen=True)
class Plan:
    algorithm: Algorithm
    path: tuple[Cell, ...]
    cost: int | None
    expanded: int

    @property
    def found(self) -> bool:
        return self.cost is not None

    def to_dict(self):
        return {"algorithm":self.algorithm,"found":self.found,
                "path":[list(cell) for cell in self.path],
                "steps":len(self.path)-1 if self.found else None,
                "cost":self.cost,"expanded":self.expanded}


def _path(parent, goal):
    reverse = [goal]
    while parent[reverse[-1]] is not None:
        reverse.append(parent[reverse[-1]])
    return tuple(reversed(reverse))


def path_cost(grid: Grid, path: tuple[Cell, ...]) -> int:
    if not path or not grid.passable(path[0]):
        raise ValueError("Path must begin at a passable cell.")
    total = 0
    for previous, cell in zip(path, path[1:]):
        if cell not in grid.neighbors(previous):
            raise ValueError("Path contains an invalid transition.")
        total += grid.cost(cell)
    return total


def plan(grid: Grid, algorithm: Algorithm = "astar", *,
         start: Cell | None = None, goal: Cell | None = None) -> Plan:
    if algorithm not in ("bfs","dijkstra","astar"):
        raise ValueError("Unsupported planning algorithm.")
    start = grid.start if start is None else start
    goal = grid.goal if goal is None else goal
    if not grid.passable(start) or not grid.passable(goal):
        raise ValueError("Start and goal must be passable.")
    parent = {start:None}
    expanded = 0
    if algorithm == "bfs":
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            expanded += 1
            if cell == goal:
                path = _path(parent,goal)
                return Plan(algorithm,path,path_cost(grid,path),expanded)
            for neighbor in grid.neighbors(cell):
                if neighbor not in parent:
                    parent[neighbor]=cell
                    queue.append(neighbor)
        return Plan(algorithm,(),None,expanded)

    def heuristic(cell):
        return abs(cell[0]-goal[0])+abs(cell[1]-goal[1]) if algorithm=="astar" else 0

    order = count()
    queue = [(heuristic(start),0,next(order),start)]
    best = {start:0}
    while queue:
        _,cost,_,cell = heappop(queue)
        if cost != best[cell]:
            continue
        expanded += 1
        if cell == goal:
            path = _path(parent,goal)
            return Plan(algorithm,path,cost,expanded)
        for neighbor in grid.neighbors(cell):
            candidate = cost + grid.cost(neighbor)
            if neighbor not in best or candidate < best[neighbor]:
                best[neighbor] = candidate
                parent[neighbor] = cell
                heappush(queue,(candidate+heuristic(neighbor),candidate,next(order),neighbor))
    return Plan(algorithm,(),None,expanded)


def compare(grid: Grid):
    return {algorithm:plan(grid,algorithm).to_dict() for algorithm in ("bfs","dijkstra","astar")}
