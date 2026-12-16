# Seeded scenarios

Generate with Python 3.11+ from the repository root; no external data needed.
The endpoints occupy opposite corners. A seeded shuffle of south/east
moves creates a guaranteed cardinal corridor, then a randomized frontier
adds exactly enough adjacent cells to reach the requested floor count.
Every added cell touches existing floor, so all open cells are connected.
A separately sampled subset of non-endpoint cells receives higher cost.

- Height and width: 1–128; at least two cells.
- Seed: integer, reproducible for a given Python runtime and code version.
- Blocked fraction: fraction of total cells; rounded to nearest integer.
- Rough fraction: fraction of non-endpoint open cells; rounded likewise.
- Impossible density (fewer than height + width - 1 open cells) fails.
- A flood fill over cardinal neighbors reports reachable and unreachable
  passable cells, goal reachability and full connectivity.

The algorithm is bounded by the grid area; frontier insertions are unique
and random removals use swap-and-pop. Sorting the rough-terrain candidates
costs O(N log N). This is not uniform sampling of all connected maps; fixed
corner endpoints and a reserved monotone route bias the distribution.
Use multiple independent seeds for experiments rather than treating one
map as a representative environment. No physical-world safety claims.

The committed [seed 42 map](../maps/seed42.txt) and [final route render](media/seed42-route.png)
are actual CLI outputs for height 16, width 24, blocked 0.35 and rough 0.20.
