"""Versioned, self-contained experiments with trace replay and analysis."""
import csv
import hashlib
import json
from pathlib import Path
import re

from robonav.dynamic import ObstacleEvent, run_dynamic
from robonav.grid import Grid
from robonav.motion import MotionConfig, plan_motion
from robonav.planner import plan
from robonav.sensor import run_sensor
from robonav.simulation import simulate

MAX_RUNS = 12
MAX_GRID = 32
MAX_TICKS = 512
MAX_MANIFEST_BYTES = 128 * 1024
MAX_BUNDLE_BYTES = 8 * 1024 * 1024
MODES = ("static", "dynamic", "sensor", "motion")
RUN_FIELDS = ("id", "mode", "algorithm", "status", "cost", "forward_moves",
              "waits", "turns", "planning_calls", "expanded", "observed_cells",
              "total_cells", "trace_sha256")
STEP_FIELDS = ("id", "index", "row", "column", "heading", "action", "cost_so_far")


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def _unique_pairs(pairs):
    unique = {}
    for key, value in pairs:
        if key in unique:
            raise ValueError("Duplicate JSON key.")
        unique[key] = value
    return unique


def load_json(path, *, bundle=False):
    limit = MAX_BUNDLE_BYTES if bundle else MAX_MANIFEST_BYTES
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(limit+1)
        if len(raw) > limit:
            raise ValueError("Experiment input exceeds size limit.")
        return json.loads(raw, object_pairs_hook=_unique_pairs)
    except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Cannot read experiment JSON.") from exc


def _validate_manifest(manifest):
    if (not isinstance(manifest, dict) or set(manifest) != {"schema_version", "runs"}
            or type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1):
        raise ValueError("Expected experiment manifest schema_version 1 and runs.")
    runs = manifest["runs"]
    if not isinstance(runs, list) or not 1 <= len(runs) <= MAX_RUNS:
        raise ValueError("Manifest must have 1–12 runs.")
    seen = set()
    for spec in runs:
        if not isinstance(spec, dict) or set(spec) != {"id", "mode", "map", "algorithm", "options"}:
            raise ValueError("Run needs id, mode, map, algorithm and options.")
        name, mode, algorithm, rows, options = (spec[k] for k in
                                               ("id", "mode", "algorithm", "map", "options"))
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", name) or name in seen:
            raise ValueError("Run identifiers must be unique and 1–40 safe characters.")
        seen.add(name)
        if mode not in MODES or algorithm not in ("bfs", "dijkstra", "astar"):
            raise ValueError("Invalid run mode or algorithm.")
        if not isinstance(rows, list):
            raise ValueError("Map must be a list of ASCII rows.")
        grid = Grid(tuple(rows))
        if grid.height > MAX_GRID or grid.width > MAX_GRID:
            raise ValueError("Experiment maps are limited to 32×32.")
        if not isinstance(options, dict):
            raise ValueError("Options must be an object.")
        allowed = {"static": set(), "dynamic": {"events", "max_ticks"},
                   "sensor": {"radius", "max_ticks"},
                   "motion": {"heading", "goal_heading", "turn_cost", "avoid_rough"}}
        if set(options) - allowed[mode]:
            raise ValueError(f"Unsupported {mode} option.")
        if mode in ("dynamic", "sensor"):
            ticks = options.get("max_ticks", 256)
            if type(ticks) is not int or not 1 <= ticks <= MAX_TICKS:
                raise ValueError("Experiment tick limit must be 1–512.")
        if mode == "motion" and algorithm == "bfs":
            raise ValueError("Motion runs need astar or dijkstra.")


def _events(values):
    if not isinstance(values, list) or len(values) > 128:
        raise ValueError("Expected up to 128 events.")
    result = []
    for value in values:
        if (not isinstance(value, dict) or set(value) != {"tick", "cell", "blocked"}
                or not isinstance(value["cell"], list) or len(value["cell"]) != 2):
            raise ValueError("Invalid dynamic event.")
        result.append(ObstacleEvent(value["tick"], tuple(value["cell"]), value["blocked"]))
    return tuple(result)


def _execute(spec):
    grid = Grid(tuple(spec["map"]))
    mode, algorithm, options = spec["mode"], spec["algorithm"], spec["options"]
    if mode == "static":
        result = plan(grid, algorithm)
        records = [s.to_dict() for s in simulate(grid, result)] if result.found else []
        trace = {"status": "reached_goal" if result.found else "unreachable",
                 "cost": result.cost, "plan": result.to_dict(), "records": records}
        forward = len(records)-1 if records else 0
        waits, turns, calls, expanded, observed = 0, 0, 1, result.expanded, None
    elif mode == "dynamic":
        trace = run_dynamic(grid, _events(options.get("events", [])),
                            algorithm=algorithm, max_ticks=options.get("max_ticks", 256))
        forward, waits, turns = trace["moves"], trace["waits"], 0
        calls, expanded, observed = trace["planning_calls"], trace["expanded_total"], None
    elif mode == "sensor":
        trace = run_sensor(grid, radius=options.get("radius", 2), algorithm=algorithm,
                           max_ticks=options.get("max_ticks", 256))
        forward, waits, turns = trace["moves"], 0, 0
        calls, expanded, observed = trace["planning_calls"], trace["expanded_total"], trace["known_cells"]
    else:
        trace = plan_motion(grid, MotionConfig(**options), algorithm=algorithm)
        forward, waits, turns = trace["forward_moves"], 0, trace["turns"]
        calls, expanded, observed = 1, trace["expanded"], None
    summary = {"id": spec["id"], "mode": mode, "algorithm": algorithm,
               "status": trace["status"], "cost": trace["cost"], "forward_moves": forward,
               "waits": waits, "turns": turns, "planning_calls": calls, "expanded": expanded,
               "observed_cells": observed, "total_cells": grid.height*grid.width,
               "trace_sha256": digest(trace)}
    steps = []
    if mode in ("dynamic", "sensor"):
        steps.append({"id": spec["id"], "index": 0, "row": grid.start[0],
                      "column": grid.start[1], "heading": None, "action": "start", "cost_so_far": 0})
    for index, record in enumerate(trace["records"], len(steps)):
        row, column = record["position"]
        steps.append({"id": spec["id"], "index": index, "row": row, "column": column,
                      "heading": record.get("heading"),
                      "action": record.get("action", "start" if index == 0 else "move"),
                      "cost_so_far": record["cost_so_far"]})
    return trace, summary, steps


def run_experiment(manifest):
    _validate_manifest(manifest)
    traces, summaries, steps = {}, [], []
    for spec in manifest["runs"]:
        trace, summary, run_steps = _execute(spec)
        traces[spec["id"]] = trace
        summaries.append(summary)
        steps.extend(run_steps)
    return {"schema_version": 1, "manifest": manifest, "manifest_sha256": digest(manifest),
            "traces": traces, "summary": summaries, "steps": steps}


def audit_experiment(bundle):
    """Re-execute the embedded manifest and compare every trace and derived row.

    This checks reproducibility/integrity, not authorship or digital signature.
    """
    if not isinstance(bundle, dict) or "manifest" not in bundle:
        raise ValueError("Invalid experiment bundle.")
    expected = run_experiment(bundle["manifest"])
    mismatches = []
    for key in expected:
        if key not in bundle or canonical(bundle[key]) != canonical(expected[key]):
            mismatches.append(key)
    if set(bundle) - set(expected):
        mismatches.append("unexpected_fields")
    return {"valid": not mismatches, "mismatches": mismatches,
            "runs": len(expected["summary"]), "manifest_sha256": expected["manifest_sha256"]}


def export_experiment(bundle, destination):
    raw = (json.dumps(bundle, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > MAX_BUNDLE_BYTES:
        raise ValueError("Experiment bundle exceeds export limit; use fewer or smaller runs.")
    output = Path(destination)
    output.mkdir(parents=True, exist_ok=False)
    (output / "experiment.json").write_bytes(raw)
    for name, fields, rows in (("runs.csv", RUN_FIELDS, bundle["summary"]),
                               ("steps.csv", STEP_FIELDS, bundle["steps"])):
        with (output / name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
