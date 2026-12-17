# Controlled sensor-range experiment

## Research question and setup

How does cardinal ray sensor range affect route cost and the explored
fraction of a partially observable synthetic map? Compare ranges 1, 2
and 4 on identical static maps, using the existing sensor controller
without modifying its policy. Full-map Dijkstra provides a weighted-cost
lower bound, not a deployable sensor policy.

Run from the project root after installing requirements-dev.txt:

```sh
python -m robonav research --output artifacts/research-study
```

Use a fresh destination for each run. Defaults: 12×16 cells, seeds
2026–2031 at each blocked fraction (0.15, 0.35), rough fraction 0.30,
sensor ranges 1/2/4 and a 256-tick horizon. Each map is generated once,
then every range uses that exact map and horizon. The report contains the
map rows, SHA-256 digests, individual run metrics and paired summaries.

## Reproduced results

| Range (cells) | Reached / total | Mean extra cost vs oracle (%) | Mean observed (%) | Median expanded nodes | Mean paired cost difference vs range 1 |
|---|---:|---:|---:|---:|---:|
| 1 | 12/12 | 27.190 | 32.943 | 1835.5 | 0 |
| 2 | 12/12 | 26.039 | 44.792 | 1753 | -0.333 |
| 4 | 12/12 | 25.483 | 61.068 | 1666.5 | -0.500 |

Extra cost is 100 × (actual cost − oracle cost) / oracle cost; failures
have no extra-cost value and are excluded from the corresponding cost
mean. Coverage and expansion metrics include all runs, and paired
differences use only maps reached by both ranges. All 12 pairs reached in
this example. No execution-time or statistical significance claim is made.

![Measured cost and exploration comparison](media/research-sensor-study.png)

[Raw CSV](media/research-sensor-study.csv) ·
[Complete JSON including map provenance](media/research-sensor-study.json)

## Annotated actual simulation walkthrough

The first map, not an outcome-selected example, uses seed 2026,
blocked fraction 0.15 and range 1.

1. The robot begins with unknown cells, then reveals cardinal rays.
2. It plans through its optimistic belief map, but only takes validated moves.
3. New observations update the belief and can force replanning.
4. At goal the trace records 32 moves, cost 38, oracle cost 30, 66 of
   192 cells observed (34.375%), 29 planning calls and 2134 expanded nodes.

![Final state of the actual first trial](media/research-sensor-example.png)

[Watch the 9-second simulated replay](media/research-sensor-walkthrough.mp4) ·
[Step-by-step trace](media/research-sensor-trace.json) ·
[Exact map](../maps/research-seed2026.txt)

The MP4 was encoded from the generated GIF. To reproduce, with FFmpeg installed:

```sh
ffmpeg -i artifacts/research-study/example/sensor.gif -vf "fps=12,format=yuv420p" -movflags +faststart artifacts/research-study/walkthrough.mp4
```

The chart and replay are exports of actual runs; they do not show a
physical robot. The controlled dataset is small, connected by design,
and cannot establish general performance across real-world environments.
The planner assumes exact discrete cell observations and optimistic
unknown terrain; no sensor noise, timing, dynamics or moving obstacles
are modeled in this experiment.
