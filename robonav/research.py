"""Controlled, paired sensor-range study with an omniscient weighted oracle."""
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean, median

from robonav.grid import Grid
from robonav.planner import plan
from robonav.scenario import generate
from robonav.sensor import run_sensor

MAX_MAPS = 16
MAX_RADII = 4


def _mean(values):
    return round(mean(values), 3) if values else None


def _median(values):
    return round(median(values), 3) if values else None


def run_study(*, height=12, width=16, seed=2026, cases=6,
              blocked=(0.15, 0.35), rough=0.3, radii=(1, 2, 4), max_ticks=256):
    """Every radius sees the same static ground-truth grids and tick horizon."""
    if any(type(n) is not int or not 2 <= n <= 32 for n in (height, width)):
        raise ValueError("Research map dimensions must be integers in 2–32.")
    if type(seed) is not int or type(cases) is not int or cases < 1:
        raise ValueError("Use an integer seed and positive case count.")
    if not blocked or cases * len(blocked) > MAX_MAPS or len(set(blocked)) != len(blocked):
        raise ValueError("Use distinct densities and at most 16 paired maps.")
    if not radii or len(radii) > MAX_RADII or any(type(r) is not int or not 1 <= r <= 16 for r in radii):
        raise ValueError("Use 1–4 integer radii in 1–16.")
    if len(set(radii)) != len(radii):
        raise ValueError("Sensor radii must be distinct.")
    if type(max_ticks) is not int or not 1 <= max_ticks <= 512:
        raise ValueError("Research horizon must be 1–512 ticks.")
    radii = tuple(sorted(radii))
    maps, records = [], []
    for density in blocked:
        for offset in range(cases):
            case_seed = seed + offset
            grid = generate(height, width, seed=case_seed, blocked_fraction=density, rough_fraction=rough)
            oracle = plan(grid, "dijkstra")
            if not oracle.found or oracle.cost <= 0:
                raise RuntimeError("Connected generated map lacks a positive oracle cost.")
            case_id = len(maps)
            maps.append({"case": case_id, "seed": case_seed, "blocked_fraction": density,
                         "map_sha256": hashlib.sha256(("\n".join(grid.rows)+"\n").encode("ascii")).hexdigest(),
                         "rows": list(grid.rows), "oracle_cost": oracle.cost,
                         "oracle_expanded": oracle.expanded, **grid.summary()})
            for radius in radii:
                trace = run_sensor(grid, radius=radius, max_ticks=max_ticks)
                success = trace["status"] == "reached_goal"
                if success and trace["cost"] < oracle.cost:
                    raise RuntimeError("A reached sensor trace undercuts the omniscient optimum.")
                records.append({
                    "case": case_id, "seed": case_seed, "blocked_fraction": density,
                    "radius": radius, "status": trace["status"],
                    "cost": trace["cost"], "oracle_cost": oracle.cost,
                    "excess_cost_pct": round(100*(trace["cost"]-oracle.cost)/oracle.cost, 3) if success else None,
                    "moves": trace["moves"], "ticks": trace["ticks"],
                    "observed_pct": round(100*trace["known_cells"]/trace["total_cells"], 3),
                    "planning_calls": trace["planning_calls"], "expanded": trace["expanded_total"],
                })
    baseline = {r["case"]: r for r in records if r["radius"] == radii[0]}
    summaries = []
    for radius in radii:
        group = [row for row in records if row["radius"] == radius]
        reached = [row for row in group if row["status"] == "reached_goal"]
        matched = [row for row in reached if baseline[row["case"]]["status"] == "reached_goal"]
        summaries.append({
            "radius": radius, "runs": len(group), "reached": len(reached),
            "success_pct": round(100*len(reached)/len(group), 3),
            "mean_excess_cost_pct_reached": _mean([row["excess_cost_pct"] for row in reached]),
            "median_moves_reached": _median([row["moves"] for row in reached]),
            "mean_observed_pct_all": _mean([row["observed_pct"] for row in group]),
            "median_expanded_all": _median([row["expanded"] for row in group]),
            "paired_successes_vs_smallest_radius": len(matched),
            "mean_paired_cost_delta": _mean([row["cost"]-baseline[row["case"]]["cost"] for row in matched]),
        })
    return {"schema_version": 1, "config": {"height": height, "width": width, "seed": seed,
            "seeds_per_density": cases, "blocked": list(blocked), "rough_fraction": rough,
            "radii": list(radii), "max_ticks": max_ticks}, "maps": maps,
            "records": records, "summary": summaries}


def draw_study(report, path):
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (960, 490), "#111923")
    d = ImageDraw.Draw(image)
    font = ImageFont.load_default
    d.text((28, 18), "ROBONAV-SIM | PAIRED SENSOR STUDY", fill="#52d9b6", font=font(size=17))
    d.text((28, 45), f"{len(report['maps'])} matched synthetic maps per radius", fill="#edf3f7", font=font(size=25))
    metrics = [
        ("mean_excess_cost_pct_reached", "Mean extra cost vs oracle", "%"),
        ("mean_observed_pct_all", "Mean map coverage", "%"),
    ]
    for panel, (key, title, suffix) in enumerate(metrics):
        x = 28 + panel*475
        d.text((x, 108), title, fill="#edf3f7", font=font(size=18))
        scale = 100 if panel else max([r[key] or 0 for r in report["summary"]]+[1])
        for i, row in enumerate(report["summary"]):
            y=150+i*68
            label=f"Range {row['radius']}  ({row['reached']}/{row['runs']} reached)"
            d.text((x,y),label, fill="#b7c9d5",font=font(size=14))
            d.rectangle((x,y+24,x+310,y+45),fill="#293849")
            value=row[key]
            if value is not None and value>0:
                d.rectangle((x,y+24,x+min(310,round(value/scale*310)),y+45),fill="#52d9b6" if panel==0 else "#75a9ee")
            d.text((x+317,y+24),"n/a" if value is None else f"{value:.1f}{suffix}",fill="#edf3f7",font=font(size=15))
    d.text((28,439),"Extra cost: successful runs only. Coverage: all runs. Counts shown for every radius.",fill="#aabace",font=font(size=14))
    d.text((28,463),"Oracle = full-map Dijkstra; range is cardinal ray length in cells.",fill="#aabace",font=font(size=14))
    image.save(path,optimize=True)


def export_study(report, destination):
    from robonav.sensor_render import export_sensor

    output = Path(destination)
    output.mkdir(parents=True, exist_ok=False)
    (output/"study.json").write_text(json.dumps(report, indent=2)+"\n",encoding="utf-8")
    with (output/"study.csv").open("w", newline="", encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(report["records"][0]))
        writer.writeheader()
        writer.writerows(report["records"])
    draw_study(report,output/"study.png")
    # Re-execute the first matched map at the smallest radius for a
    # transparent, auditable demonstration (not selected by outcome).
    grid=Grid(tuple(report["maps"][0]["rows"]))
    radius=report["config"]["radii"][0]
    trace=run_sensor(grid,radius=radius,max_ticks=report["config"]["max_ticks"])
    (output/"example-map.txt").write_text("\n".join(grid.rows)+"\n",encoding="ascii")
    export_sensor(trace,output/"example")
