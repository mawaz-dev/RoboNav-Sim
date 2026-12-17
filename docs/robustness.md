# Robustness methodology

Run the complete suite after installing requirements-dev.txt. The six
Hypothesis properties each use up to 50 generated cases with a
deterministic configuration and no local example database dependence:

- Weighted A*/Dijkstra cost compared with independent repeated edge
  relaxation on random rectangular maps; BFS reachability and valid cost.
- Exact rounded terrain/obstacle counts, seeded reproducibility, full
  connectivity and ASCII round-trip for generated scenarios.
- Sensor trace observation truth, collision-free transitions, accumulated
  cost and sound unreachable outcomes.
- Heading-aware A* and Dijkstra agreement, final pose and terrain constraint.
- Dynamic obstacle overlay updates, valid movement and cost accounting.
- Repeated experiment output, JSON round-trip and rejection of tampered
  summary metrics.

The common JSON decoder rejects duplicate object keys (previous parsers
could silently overwrite fields), non-finite numbers including overflowed
exponents, invalid UTF-8, excessive nesting and oversized input. Dashboard
requests also reject ambiguous Host, Origin and Content-Length headers.
Malformed or non-integer grid/pose coordinates cannot be treated as
legal cells, and oversized fraction values fail without float overflow.
Limits do not establish production-grade HTTP security; keep the
dashboard on loopback.

Useful commands:

```sh
python -m pytest -q
python -m pytest tests/test_properties.py --hypothesis-show-statistics
python -m robonav experiment scenarios/experiment.json --output artifacts/research
python -m robonav audit artifacts/research/experiment.json
```

These are bounded synthetic invariants, not exhaustive correctness proofs.
The A* vs Dijkstra motion comparison shares an implementation, and the
static weighted reference is independent. Neither these tests nor the
browser walkthrough establish suitability for a physical wheelchair or robot.
