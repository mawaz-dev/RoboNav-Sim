# Paired multi-scenario benchmarking

Run the README command after installing requirements-dev.txt. Cases are
the number of consecutive seeds per obstacle density (starting at seed).
The default experiment uses seeds 42–45, two densities (15%, 35%), 16×24
grids and 30% rough terrain. There are eight maps and 24 planner records.
Set --height, --width, --rough and --repeats to vary the study. Use a fresh
output directory; total cases are capped at 32 and repeats at five.

Algorithm order rotates for the repetitions, and elapsed search time is
measured with a monotonic clock. Generation, independent path validation
and export are not timed. The median runtime is recorded per map and
algorithm; the summary reports arithmetic means over the matched cases.
All algorithms must reach the target, and weighted A* cost must equal
Dijkstra cost. Excess cost is the difference from Dijkstra's cost on that
same map. Each map's seed, dimensions, tile counts and SHA-256 of canonical
ASCII map text are exported to validate reproduction.

The committed report is one actual local run, not a hardware-independent
speed claim. The chart shows deterministic mean expanded cells and excess
cost (not variable wall-clock timing). BFS optimizes steps, not weighted
cost. Because the generator guarantees connectivity and biases toward
monotone routes, these results cannot estimate real-world success rates,
general obstacle distributions, or continuous robot performance.
