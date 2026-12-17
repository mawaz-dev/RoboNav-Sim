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

## Scenario comparison and route replay

Click **Compare all planners** to run all three on the same current map.
The comparison table exposes status, steps, terrain cost and expanded
cells. Click View to choose a route. The selected result uses the full
validated server-side trace, not a browser-generated simulation. Drag
the timeline or step using the arrow buttons. Play restarts at step zero
if the route is already complete; speed affects visual playback only.
An unreachable route has no playback controls. The full expected route
is faint and the traveled prefix is teal. Editing any map/planner input
clears prior results and stops playback.

The browser smoke script now verifies both single and paired planner
results, scrubbing, automatic playback, route selection and error states.
In the successful CI artifact it captures actual dashboard PNGs and a
WebM recording via Playwright's real browser video capture. The committed
initial dashboard screenshot is from Patch 10's CI, not a mockup.

## Verified media

[Actual replay / comparison screenshot](media/dashboard-comparison.png)
and [browser walkthrough](media/dashboard-walkthrough.mp4) were captured
by the live Chromium smoke test in
[Patch 11 CI](https://github.com/mawaz-dev/RoboNav-Sim/actions/runs/49966202031).
The video is a compressed H.264 conversion of the original browser
WebM recording, using:

```sh
ffmpeg -i artifacts/dashboard/dashboard-walkthrough.webm -vf 'fps=12,scale=720:-2' -c:v libx264 -preset slow -crf 32 -pix_fmt yuv420p -movflags +faststart artifacts/dashboard/dashboard-walkthrough.mp4
```

The six-second recording shows the actual route playback and result
comparison. The source screenshot and video contain synthetic maps
only, not a simulated UI mockup or physical robot footage.
