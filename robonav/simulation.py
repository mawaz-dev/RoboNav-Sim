"""Validate and replay planned discrete movements without hardware control."""
from dataclasses import dataclass
from robonav.grid import Cell, Grid
from robonav.planner import Plan, path_cost


@dataclass(frozen=True)
class State:
    step: int
    position: Cell
    cost_so_far: int

    def to_dict(self):
        return {"step":self.step,"position":list(self.position),"cost_so_far":self.cost_so_far}


def simulate(grid: Grid, result: Plan) -> tuple[State, ...]:
    if not result.found or not result.path:
        raise ValueError("No route to simulate.")
    if result.path[0]!=grid.start or result.path[-1]!=grid.goal:
        raise ValueError("Route does not match map start and goal.")
    if path_cost(grid,result.path)!=result.cost:
        raise ValueError("Route cost does not match the declared plan.")
    states=[State(0,result.path[0],0)]
    for step,cell in enumerate(result.path[1:],1):
        states.append(State(step,cell,states[-1].cost_so_far+grid.cost(cell)))
    return tuple(states)
