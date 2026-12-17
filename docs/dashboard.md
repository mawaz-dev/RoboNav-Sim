# Local dashboard

With Python 3.11+, install requirements-dev.txt from the repository root.
Run `python -m robonav dashboard`, then open http://127.0.0.1:8765.
Choose a preset or edit the map, choose BFS, Dijkstra or A*, and click
Run planner. Route highlighting and metrics are returned by the same
validated Python search and simulation used in the CLI. An unreachable
map shows an explicit status rather than a fabricated route.

Optional browser smoke check and actual screenshot:

```sh
pip install playwright==1.62.0
python -m playwright install chromium
PYTHONPATH=. python scripts/dashboard_smoke.py
```

Set CHROMIUM_PATH to a local Chromium executable if needed. The script
starts the real HTTP server, checks weighted route costs, invalid input,
unreachable status and mobile overflow, and captures
artifacts/dashboard/dashboard.png. The CI smoke job stores this image
as a workflow artifact.

The server uses only Python's standard library and fixed static asset
routes. It binds to loopback, checks Host and Origin, limits map sizes
to 32×32 and request bodies to 16 KiB, and does not read arbitrary
files, write submitted maps, or accept cross-origin requests. This is
a local research dashboard: it is not authenticated, hardened or
supported as a public internet service. Stop with Ctrl+C. The dashboard
currently handles static maps only; dynamic/partial/heading modes
remain available through their respective CLI commands.
