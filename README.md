# RoboNav-Sim

An autonomous robot navigation research simulator for reproducible grid-based
path planning, motion replay, obstacle avoidance and performance evaluation.
All movement is simulated; no physical robot or hardware control is involved.

Portfolio project 03/20.

## Patch 01 — Grid world foundation

Requires Python 3.11+. From the repository root:

```sh
python -m venv .venv
# Activate your environment, then:
pip install -r requirements-dev.txt
python -m robonav inspect maps/demo.txt
python -m pytest -q
```

A map uses `#` for a blocked cell, `.` for free floor, `~` for higher-cost
terrain, `S` for the single start and `G` for the single target. Movement
uses four cardinal directions. Costs describe abstract simulated terrain,
not measured physical dynamics.

See [architecture](docs/architecture.md), [roadmap](docs/roadmap.md),
and [progress](docs/portfolio-progress.md).

## Patch 02 — Plan and compare

```sh
python -m robonav plan maps/demo.txt --algorithm astar
python -m robonav compare maps/demo.txt
```

BFS minimizes the number of steps, whereas Dijkstra and A* minimize terrain
cost. A* uses a Manhattan distance lower bound (each transition costs at
least 1). The CLI emits route coordinates, cost and expanded-cell count;
an unreachable route is explicitly reported with exit code 1.

## Patch 03 — Run a real simulation

```sh
python -m robonav simulate maps/demo.txt --algorithm astar --output artifacts/demo
```

The simulator checks each planned movement against the grid, accumulates
terrain cost and generates a JSON state trace, a final PNG and an animated
GIF replay. The committed video is encoded from the actual generated
frames; it is a discrete simulation, not physical robot footage.

![Actual A* simulation output](docs/media/demo-route.png)

[Watch the route playback (MP4)](docs/media/demo-route.mp4) ·
[Full recorded state trace](docs/media/demo-trace.json) ·
[Demo reproduction instructions](docs/demo.md).

## Patch 04 — Seeded scenario generation

```sh
python -m robonav generate --seed 42 --height 16 --width 24 --blocked 0.35 --rough 0.20 --output artifacts/seed42.txt
python -m robonav connectivity artifacts/seed42.txt
python -m robonav simulate artifacts/seed42.txt --output artifacts/seed42
```

The generator creates a connected, weighted synthetic map with reproducible
obstacle and terrain counts. It refuses impossible density requests and
existing output filenames. Connectivity reports both goal reachability and
whether every passable cell is accessible (exit 1 if disconnected).
See [scenario design](docs/scenarios.md) for parameters and limitations.

![Actual playback of the seed 42 generated map](docs/media/seed42-route.png)

[Reproducible example map](maps/seed42.txt) (generated with the command above).

## Patch 05 — Dynamic obstacles and online replanning

```sh
python -m robonav dynamic maps/dynamic-detour.txt --events scenarios/dynamic-detour.json --output artifacts/dynamic-trace.json
```

An obstacle appears ahead of the moving robot at tick 1. The planner
recomputes the route from the current position and takes a five-move detour
instead of entering the blocked cell. The JSON includes each movement,
obstacle update, replanning cost and terminal status. See
[dynamic simulation](docs/dynamic.md) for the event format, waiting and limits.

[Actual detour trace](docs/media/dynamic-detour-trace.json) from the example.

## Patch 06 — Partial observability and sensing

```sh
python -m robonav sensor maps/sensor-discovery.txt --radius 2 --output artifacts/sensor-discovery
```

The robot knows the endpoint coordinates but initially not the terrain.
Four cardinal range rays discover cells until a wall or range limit.
A* plans on an optimistic unknown-as-floor map and replans as discoveries
arrive. Every movement must enter a sensed passable neighbor. The sample
reaches the goal in 17 moves, having observed 41 of 60 cells.

![Actual final belief state and travelled route](docs/media/sensor-discovery.png)

[Animated exploration replay (MP4)](docs/media/sensor-discovery.mp4) ·
[Actual sensor trace](docs/media/sensor-discovery-trace.json) ·
[Sensor model and reproduction guide](docs/sensor.md).

## Patch 07 — Paired planner benchmarking

```sh
python -m robonav benchmark --seed 42 --cases 4 --blocked 0.15 0.35 --repeats 3 --output artifacts/benchmark
```

Every algorithm runs on the same eight generated maps; the report includes
seed and map hashes, route cost, expanded cells, and median search runtime.
The sample experiment found A* and Dijkstra equal in weighted cost, while
A* expanded fewer cells on average. Results apply to these synthetic maps.

![Actual paired benchmark results](docs/media/benchmark-seeds42-45.png)

[CSV results](docs/media/benchmark-seeds42-45.csv) ·
[Complete experiment JSON](docs/media/benchmark-seeds42-45.json) ·
[Benchmark methodology](docs/benchmark.md).

## Patch 08 — Heading-aware robot movement constraints

```sh
python -m robonav motion maps/motion-heading.txt --heading E --goal-heading N --turn-cost 2 --avoid-rough --output artifacts/motion.json
```

This separate planner tracks robot heading, permits forward motion and
90° in-place turns, and optionally excludes rough terrain. The example
reaches the requested north-facing goal in six forward moves and three
turns (abstract cost 12). See the [actual trace](docs/media/motion-heading-trace.json)
and [model documentation](docs/motion.md).

## Patch 09 — Experiment trace export and replay audit

```sh
python -m robonav experiment scenarios/experiment.json --output artifacts/experiment
python -m robonav audit artifacts/experiment/experiment.json
```

The versioned manifest runs five examples (static planning, dynamic
obstacles, sensing, heading-aware motion, and an unreachable control).
Exports include the full self-contained trace bundle, per-run CSV metrics,
and normalized step records. The audit reruns the embedded manifest
and checks the traces, summaries and step rows.

[Example bundle](docs/media/experiment-example.json) ·
[Run metrics CSV](docs/media/experiment-runs.csv) ·
[Step records CSV](docs/media/experiment-steps.csv) ·
[Experiment schema and analysis guide](docs/experiment.md).

## Patch 10 — Interactive navigation dashboard

```sh
python -m robonav dashboard
```

Open http://127.0.0.1:8765 in your browser. Select a scenario or paste
your own ASCII map, choose a planner and run. The dashboard displays the
validated route, step count, terrain cost and expanded cells. Use
Ctrl+C in the terminal to stop the server. See [dashboard guide](docs/dashboard.md).

## Patch 11 — Replay and compare planners

In the local dashboard, use the playback timeline, previous/next buttons
and play/pause to inspect validated moves and cumulative terrain cost.
Compare all planners computes BFS, Dijkstra and A* on the exact same
map; select any result to replay its route. Editing the scenario resets
stale results.

![Actual browser screenshot from the initial dashboard](docs/media/dashboard-static.png)

The image was captured in the successful Patch 10 Chromium CI run; the
current dashboard adds replay and comparison controls. See the
[dashboard guide](docs/dashboard.md) for the reproducible browser smoke
test and walkthrough recording.

## Patch 12 — Robustness and property-based evaluation

```sh
pip install -r requirements-dev.txt
python -m pytest -q
python -m pytest tests/test_properties.py --hypothesis-show-statistics
```

The test suite includes reproducible generated cases, an independent
weighted-search reference, dynamic collision and sensor invariants,
pose-search checks and experiment tamper detection. All JSON entry
points share a strict bounded decoder. See [evaluation methodology](docs/robustness.md).

![Actual route replay and paired comparison](docs/media/dashboard-comparison.png)

[Watch the real browser walkthrough (MP4)](docs/media/dashboard-walkthrough.mp4)
— recorded by Playwright during Patch 11's successful CI run.

## Patch 13 — Container deployment

```sh
docker build -t robonav-sim:local .
docker run --rm --network none robonav-sim:local plan maps/demo.txt
docker compose up -d
```

Open http://127.0.0.1:8765 for the containerized local dashboard; stop it
with `docker compose down`. CLI and dashboard run as a nonroot user
with pinned runtime dependencies. See [container deployment guide](docs/container.md)
for artifact export and reproducible verification.

## Patch 14 — Controlled navigation research

```sh
python -m robonav research --output artifacts/research-study
```

Compare three sensor ranges on the same 12 generated maps against
full-map Dijkstra. The default experiment produced 36 successful runs;
the observed map fraction increased with range, while mean successful
route cost remained above the oracle. The JSON includes every trial,
map digest and paired summary.

![Measured paired sensor-range comparison](docs/media/research-sensor-study.png)

[Research methodology, results and annotated walkthrough](docs/research.md) ·
[Study CSV](docs/media/research-sensor-study.csv) ·
[Actual simulation replay (MP4)](docs/media/research-sensor-walkthrough.mp4) ·
[Actual Docker verification record](docs/media/container-verification.json).

## Patch 15 — Version 1.0.0 and verified source distribution

```sh
python -m robonav --version
python -m pytest -q
python -m scripts.release build --output artifacts/release
```

For a source archive, verification, fresh setup, expected outputs and
limitations, see the [1.0.0 release guide](docs/releases/v1.0.0.md).
The GitHub Actions source-release artifact contains the complete committed
source and documentation, SHA-256 checksum and per-file manifest.
The release workflow checks the archived code by extracting it, running
the complete test suite and representative CLI commands, and decoding
or parsing the committed media. The latest workflow is available under
[Actions](https://github.com/mawaz-dev/RoboNav-Sim/actions).

Portfolio milestone 15/15; the scope remains exclusively synthetic
robot navigation and research.
