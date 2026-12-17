"""Paired, reproducible search experiments on generated static maps."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from robonav.planner import path_cost, plan
from robonav.scenario import generate

ALGORITHMS = ("bfs", "dijkstra", "astar")
MAX_CASES = 32


def run_benchmark(*, height=16, width=24, seed=42, cases=4,
                  blocked=(0.15, 0.35), rough=0.3, repeats=3):
    """Pair all algorithms on every map; time search only, not validation."""
    if type(cases) is not int or cases < 1 or not blocked or cases * len(blocked) > MAX_CASES:
        raise ValueError("Use 1–32 total cases (seeds × densities).")
    if type(repeats) is not int or not 1 <= repeats <= 5:
        raise ValueError("Repeats must be an integer in 1–5.")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer.")
    if len(set(blocked)) != len(blocked):
        raise ValueError("Densities must be distinct.")
    records = []
    manifests = []
    for density in blocked:
        for offset in range(cases):
            case_seed = seed + offset
            grid = generate(height, width, seed=case_seed,
                            blocked_fraction=density, rough_fraction=rough)
            map_text = "\n".join(grid.rows) + "\n"
            case = len(manifests)
            manifests.append({
                "case": case, "seed": case_seed, "blocked_fraction": density,
                "map_sha256": hashlib.sha256(map_text.encode("ascii")).hexdigest(),
                **grid.summary(),
            })
            results = {}
            timings = {a: [] for a in ALGORITHMS}
            # Rotate order to reduce fixed-order timing bias.
            for repeat in range(repeats):
                shift = repeat % len(ALGORITHMS)
                for algorithm in ALGORITHMS[shift:] + ALGORITHMS[:shift]:
                    begin = perf_counter_ns()
                    result = plan(grid, algorithm)
                    elapsed = perf_counter_ns() - begin
                    timings[algorithm].append(elapsed)
                    if not result.found or path_cost(grid, result.path) != result.cost:
                        raise RuntimeError("Generated connected map produced an invalid plan.")
                    if algorithm in results and results[algorithm] != result:
                        raise RuntimeError("Planner was not deterministic.")
                    results[algorithm] = result
            optimum = results["dijkstra"].cost
            if results["astar"].cost != optimum or results["bfs"].cost < optimum:
                raise RuntimeError("Weighted optimality check failed.")
            for algorithm in ALGORITHMS:
                result = results[algorithm]
                records.append({
                    "case": case, "seed": case_seed, "blocked_fraction": density,
                    "algorithm": algorithm, "steps": len(result.path)-1,
                    "cost": result.cost, "expanded": result.expanded,
                    "excess_cost": result.cost - optimum,
                    "median_runtime_ms": round(median(timings[algorithm]) / 1e6, 6),
                })
    summaries = {}
    for algorithm in ALGORITHMS:
        group = [r for r in records if r["algorithm"] == algorithm]
        summaries[algorithm] = {
            "cases": len(group),
            **{f"mean_{key}": round(mean(r[key] for r in group), 4)
               for key in ("steps", "cost", "expanded", "excess_cost", "median_runtime_ms")},
        }
    return {"schema_version": 1, "config": {"height": height, "width": width,
            "seed": seed, "seeds_per_density": cases, "blocked": list(blocked),
            "rough_fraction": rough, "repeats": repeats},
            "maps": manifests, "records": records, "summary": summaries}


def export_benchmark(report: dict, destination: str | Path):
    """Write machine-readable paired results plus a chart of measured metrics."""
    from PIL import Image, ImageDraw, ImageFont

    output = Path(destination)
    output.mkdir(parents=True, exist_ok=False)
    (output / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (output / "benchmark.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(report["records"][0]))
        writer.writeheader()
        writer.writerows(report["records"])

    image = Image.new("RGB", (860, 460), "#111923")
    draw = ImageDraw.Draw(image)

    def font(size):
        return ImageFont.load_default(size=size)

    draw.text((26, 19), "ROBONAV-SIM | PAIRED BENCHMARK", font=font(17), fill="#52d9b6")
    count = len(report["maps"])
    draw.text((26, 45), f"{count} identical scenarios per planner", font=font(25), fill="#e7edf4")
    palette = {"bfs": "#75a9ee", "dijkstra": "#edbe64", "astar": "#52d9b6"}
    for panel, (key, heading) in enumerate((
            ("mean_expanded", "Mean expanded cells"),
            ("mean_excess_cost", "Mean cost above optimum"))):
        x = 26 + panel * 420
        draw.text((x, 101), heading, font=font(19), fill="#e7edf4")
        maximum = max(report["summary"][a][key] for a in ALGORITHMS) or 1
        for i, algorithm in enumerate(ALGORITHMS):
            y = 150 + i * 79
            value = report["summary"][algorithm][key]
            draw.text((x, y), algorithm.upper(), font=font(16), fill=palette[algorithm])
            draw.rectangle((x, y+24, x+310, y+48), fill="#293849")
            if value:
                draw.rectangle((x, y+24, x+round(value/maximum*310), y+48), fill=palette[algorithm])
            draw.text((x+317, y+25), f"{value:.1f}", font=font(15), fill="#e7edf4")
    draw.text((26, 425), "Synthetic connected grids | terrain cost units | no hardware timings shown",
              font=font(15), fill="#aabace")
    image.save(output / "benchmark.png", optimize=True)
