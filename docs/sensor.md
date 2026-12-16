# Limited-range sensing experiment

Run from the repository root after installing requirements-dev.txt:

```sh
python -m robonav sensor maps/sensor-discovery.txt --radius 2 --output artifacts/sensor-discovery
python -m pytest -q
```

The sample uses an idealized, deterministic static-grid sensor: four rays
in cardinal directions reveal tiles up to the range (1–16 cells), including
the first blocking wall but nothing behind it. The occupied tile is also
observed. There is no sensor noise or localization error. The robot is given
the grid dimensions and endpoint coordinates, not the obstacle layout.

Every tick the sensor accumulates new observations. The planner receives
a separate belief grid with observed terrain and unknown cells treated as
normal-cost floor. Whenever new tiles are found, graph search recomputes a
route from the current position. A move is allowed only to a known
passable adjacent cell; the simulator separately validates against truth.
This optimistic policy can take detours and is not globally optimal over
unseen terrain. Failure statuses are unreachable (even the optimistic
belief has no route) and tick_limit (horizon exhausted), both exit code 1.
Invalid input exits 2. Default horizon 256, maximum 1024 ticks; use a new
output directory per run.

The actual demonstration above completes 17 moves with simulated cost 17,
observing 41/60 cells. The generated PNG, GIF and JSON show the observed
belief and trajectory, with unknown cells deliberately grey. The JSON
keeps the ground-truth map for audit/reproduction but it is not passed to
the planner; the render uses only newly sensed tiles and map dimensions.
Observations are made before each move, so the final frame shows the last
pre-move sensing update and the resulting position. The GIF samples at most
60 records for large runs and the full trace retains every tick.

This experiment does not model continuous geometry, diagonal beams,
noise, dynamic obstacles, sensor fusion or physical robot safety. It is
separate from the full-observability dynamic simulation in Patch 05.

To reproduce the committed MP4 from the generated GIF (FFmpeg installed):

```sh
ffmpeg -i artifacts/sensor-discovery/sensor.gif -vf 'fps=12,scale=trunc(iw/2)*2:trunc(ih/2)*2' -c:v libx264 -pix_fmt yuv420p -crf 30 -movflags +faststart artifacts/sensor-discovery/sensor.mp4
```

The committed [MP4](media/sensor-discovery.mp4) is an encoded recording of
the actual simulation frames, not a physical robot recording or UI mockup.
