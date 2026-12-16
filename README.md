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
