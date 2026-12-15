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
