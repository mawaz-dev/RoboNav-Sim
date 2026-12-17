# Versioned experiment bundles

From the repository root, after installing requirements-dev.txt:

```sh
python -m robonav experiment scenarios/experiment.json --output artifacts/experiment
python -m robonav audit artifacts/experiment/experiment.json
```

Each version-1 manifest contains a list of unique run IDs, mode, ASCII
map rows, planner algorithm and options. It embeds all inputs, so it
does not depend on external paths. Supported options:

| Mode | Options |
| --- | --- |
| static | none |
| dynamic | events, max_ticks |
| sensor | radius, max_ticks |
| motion | heading, goal_heading, turn_cost, avoid_rough |

Static, dynamic and sensor accept BFS, A* and Dijkstra (lowercase
algorithm identifiers bfs, astar, dijkstra); motion supports A* and
Dijkstra. Event objects follow the dynamic schedule schema. Resource
limits: 12 runs, 32×32 maps, 512 dynamic/sensor ticks, 128 KiB manifest,
8 MiB exported bundle. Output directories must be new.

The bundle contains the original manifest, SHA-256 of canonical sorted
JSON, deterministic per-mode traces, per-run metrics, and normalized
step rows. Each run also exposes its trace content digest. The audit
re-executes the embedded manifest using the current code and checks
every field rather than trusting stored hashes. It returns exit 0 when
consistent, exit 1 for mismatches and exit 2 for invalid input.
This is a reproducibility check, not cryptographic proof of authorship;
the same code/version is required. CSVs are conveniences derived from
the bundle; the audit checks the JSON, not independently edited CSVs.

The five-run sample has four reached goals and one deliberately unreachable
static control. Static/motion unreachable cost is null; dynamic/sensor
terminal failure cost is the partial accumulated cost. Observed cells
are meaningful only for the sensor mode. Steps include the initial pose
for successful static/motion runs, plus an initial state before the
dynamic/sensor ticks. Waits and rotations are not forward moves.
Expansion counts are summed across planning calls. Do not compare costs
across unlike maps or motion models as if this were a paired benchmark.
