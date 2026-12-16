# Dynamic obstacle simulation

The dynamic runner accepts an immutable base grid and a synthetic event
schedule. Each event has a zero-based integer tick, zero-based [row, column]
cell and boolean blocked state. Only originally passable non-endpoint cells
can change. Removing a temporary obstacle restores the base terrain cost.
Duplicate events per cell/tick and redundant state changes are rejected.

At each tick: apply updates atomically, replan with the current overlay
using the chosen planner (initial tick and any changed tick), check the
next cardinal transition, and move at most one cell. If no route exists,
wait without accruing movement cost while future events remain. Otherwise
terminate unreachable. A schedule that would place an obstacle on the
occupied robot cell is invalid. The robot stops when it reaches the goal,
so later events are not executed.

The exported JSON is a full per-tick audit trace: previous and new position,
action, applied events, cumulative cost, and planner expansion count on
replanning ticks. Status is reached_goal, unreachable, or tick_limit.
The latter two return CLI exit 1; invalid input returns 2. Output is created
exclusively to avoid silently replacing an earlier trace. For another run,
choose another filename.

Default horizon: 256 ticks; maximum 4096 ticks, 128 events, 32 KiB input.
This simple event-driven global replanner is not incremental D* Lite;
it has full knowledge of all current obstacles, ignores future schedules
when planning a route, and models neither inertia nor physical sensing.
