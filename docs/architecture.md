# Architecture

```mermaid
flowchart LR
  A[ASCII synthetic map] --> B[Bounded validation]
  B --> C[Immutable weighted grid]
  C --> D[Cardinal neighbor and cost contract]
  D --> E[CLI map inspection]
```

Coordinates are zero-based (row, column). The start and goal are distinct
passable cells. Each transition is cardinal, in bounds and cannot enter an
obstacle; entering a regular cell costs 1 and entering higher-cost terrain
costs 3. The start is not charged. This is a discrete research abstraction:
it does not model robot geometry, dynamics, localization uncertainty or
hardware safety. Resource limits bound map dimensions and file input.

## Weighted search

BFS uses a FIFO frontier and first-discovery parents. Dijkstra uses a
priority queue keyed by accumulated cost. A* uses accumulated cost plus
Manhattan distance; with cardinal movement and minimum transition cost 1,
that heuristic is consistent and admissible. Stale priority entries are
ignored, routes are reconstructed from parent pointers, and costs are
verified by traversing the route. Expanded counts include the goal.
Deterministic neighbor order and tie-breaking make results reproducible.

## Dynamic replanning

```mermaid
flowchart LR
    Schedule[Scheduled obstacle events] --> Overlay[Temporary obstacle overlay]
    Grid[Immutable base grid] --> Overlay
    State[Current robot position] --> Search[Global graph search]
    Overlay --> Search
    Search --> Check[Validate next transition]
    Check --> State
    Check --> Trace[Per-tick JSON trace]
```

The overlay retains original terrain for obstacle removal. The runner
reuses the plan until a scheduled change, replans from the current
position, and validates each next movement against the updated grid.

## Partial observability

```mermaid
flowchart LR
    Truth[Static ground truth] --> Rays[Limited cardinal rays]
    Rays --> Memory[Accumulated observations]
    Memory --> Belief[Optimistic belief grid]
    Belief --> Planner[Graph search]
    Planner --> Verify[Check adjacent sensed cell and truth]
    Verify --> Pos[New robot position]
    Pos --> Rays
    Memory --> Replay[Belief replay and JSON trace]
    Pos --> Replay
```

The planner only sees dimensions, endpoints and accumulated tile
observations. The simulator owns the separate ground truth. Rendering
reconstructs the observation map from trace deltas so unknown tiles stay hidden.

## Benchmark experiments

A scenario manifest fixes seeds, densities and map content hashes.
All three planners process every generated grid, with rotated timing order,
independent transition/cost validation and Dijkstra-relative cost excess.
The exporter writes paired CSV rows, structured JSON and a measured chart.

## Heading-aware movement

Motion search operates on four cardinal headings per map cell. Forward
actions use the underlying tile cost; in-place turns use a configurable
positive penalty. A* uses Manhattan distance without orientation cost.
The replay validates each primitive and records pose and cumulative cost.
This planner is intentionally separate from the cell-only experiments.

## Unified experiment runs

A bounded, versioned manifest embeds map rows and mode-specific options.
The runner dispatches the four navigation engines, normalizes run/step
metrics and records canonical trace digests. The audit re-executes the
manifest and compares the traces and derived data without trusting the
stored hashes. CSVs allow spreadsheet and dashboard analysis.

## Local navigation dashboard

A loopback HTTP server serves fixed HTML, CSS and JavaScript assets.
The browser submits bounded maps and algorithm selections to the Python
planner; the response includes validated states and route metrics.
No browser-side approximation of the search algorithm is used.

## Replay and paired comparison

The comparison API runs each algorithm on the same validated input.
The browser stores the selected returned trace, controls only its
display index, and renders the planned path and actual traveled prefix.
Input edits clear comparison and playback state to avoid stale displays.

## Robust input boundaries and invariant testing

Dynamic schedules, experiment files and dashboard requests use a shared
strict bounded JSON decoder. Grid and pose validation reject non-integer
coordinates. Property-based checks cover reference costs, reachable
scenarios, trace consistency, collision avoidance and reproducibility.

## Container runtime

The image contains runtime code, preset maps and scenario manifests, not
development tools. Its default entry point is the CLI. Compose opts into
container network binding, but publishes the service only on host
127.0.0.1 with read-only filesystem and dropped capabilities.

## Controlled sensor-range research

The study generator holds ground-truth maps and tick horizons fixed
across sensor ranges. Each trial dispatches the existing sensor engine,
while independent full-map Dijkstra supplies the cost reference.
The exporter records map digests, per-trial metrics, paired successful
cost deltas and all-run coverage, then generates a measured chart and
replays the first case. Failed routes retain status and coverage but
have no oracle-relative extra-cost metric.

## Release verification

The release builder reads Git tree and blob objects for the selected
HEAD commit, not the mutable working tree. A deterministic ZIP packages
all regular committed files and their modes; a manifest records SHA-256
digests and commit provenance. The verifier validates archive paths,
manifest membership and hashes before extracting into a fresh folder.
CI tests the extracted source independently and audits local guide links
and documentation media.
