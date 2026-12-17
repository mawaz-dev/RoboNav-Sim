import csv
import hashlib
import json

from PIL import Image
import pytest

from robonav.__main__ import main
from robonav.benchmark import run_benchmark, export_benchmark
from robonav.scenario import generate


def test_paired_metrics_and_provenance():
    report = run_benchmark(height=6, width=9, seed=13, cases=2,
                           blocked=(0.1, 0.4), repeats=2)
    assert len(report["maps"]) == 4 and len(report["records"]) == 12
    for map_info in report["maps"]:
        grid = generate(6, 9, seed=map_info["seed"],
                        blocked_fraction=map_info["blocked_fraction"], rough_fraction=.3)
        content = "\n".join(grid.rows) + "\n"
        assert hashlib.sha256(content.encode()).hexdigest() == map_info["map_sha256"]
        rows = [r for r in report["records"] if r["case"] == map_info["case"]]
        assert {r["algorithm"] for r in rows} == {"bfs", "dijkstra", "astar"}
        optimal = next(r["cost"] for r in rows if r["algorithm"] == "dijkstra")
        for row in rows:
            assert row["excess_cost"] == row["cost"] - optimal >= 0
            assert row["median_runtime_ms"] >= 0
        assert next(r for r in rows if r["algorithm"] == "astar")["excess_cost"] == 0
    for algorithm, summary in report["summary"].items():
        group = [r for r in report["records"] if r["algorithm"] == algorithm]
        assert summary["mean_expanded"] == sum(r["expanded"] for r in group) / 4


def test_deterministic_metrics_excluding_runtime():
    kwargs = dict(height=5, width=8, cases=2, blocked=(.3,), repeats=1)
    a, b = run_benchmark(**kwargs), run_benchmark(**kwargs)
    assert a["maps"] == b["maps"]
    strip = lambda report: [{k: v for k, v in row.items() if k != "median_runtime_ms"}
                            for row in report["records"]]
    assert strip(a) == strip(b)


@pytest.mark.parametrize("kwargs", [{"cases": 0}, {"cases": 17}, {"repeats": 0},
                                    {"repeats": 6}, {"blocked": ()},
                                    {"blocked": (.2, .2)}, {"seed": True},
                                    {"blocked": (.99,)}])
def test_resource_and_parameter_validation(kwargs):
    with pytest.raises(ValueError):
        run_benchmark(**kwargs)


def test_cli_exports_csv_json_and_real_chart(tmp_path, capsys):
    out = tmp_path / "experiment"
    assert main(["benchmark", "--height", "5", "--width", "8", "--cases", "2",
                 "--blocked", ".3", "--repeats", "1", "--output", str(out)]) == 0
    summary = json.loads(capsys.readouterr().out)
    report = json.loads((out / "benchmark.json").read_text())
    assert report["summary"] == summary
    with (out / "benchmark.csv").open() as stream:
        records = list(csv.DictReader(stream))
    assert len(records) == 6
    assert records[0]["cost"] == str(report["records"][0]["cost"])
    with Image.open(out / "benchmark.png") as image:
        image.verify()
    with pytest.raises(FileExistsError):
        export_benchmark(report, out)
