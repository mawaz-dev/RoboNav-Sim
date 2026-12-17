import csv
import hashlib
import json

from PIL import Image
import pytest

from robonav.__main__ import main
from robonav.grid import Grid
from robonav.planner import plan
from robonav.research import run_study, export_study
from robonav.sensor import run_sensor


def test_paired_study_matches_actual_oracle_and_traces():
    report = run_study(height=5,width=7,cases=2,blocked=(.15,.35),radii=(1,3),max_ticks=80)
    assert len(report["maps"])==4 and len(report["records"])==8
    for entry in report["maps"]:
        grid=Grid(tuple(entry["rows"]))
        assert entry["map_sha256"]==hashlib.sha256(("\n".join(grid.rows)+"\n").encode()).hexdigest()
        assert entry["oracle_cost"]==plan(grid,"dijkstra").cost
        rows=[r for r in report["records"] if r["case"]==entry["case"]]
        assert {r["radius"] for r in rows}=={1,3}
        for row in rows:
            trace=run_sensor(grid,radius=row["radius"],max_ticks=80)
            assert row["cost"]==trace["cost"] and row["status"]==trace["status"]
            assert row["observed_pct"]==round(100*trace["known_cells"]/trace["total_cells"],3)
            if row["status"]=="reached_goal":
                assert row["excess_cost_pct"]>=0
    assert report==run_study(height=5,width=7,cases=2,blocked=(.15,.35),radii=(1,3),max_ticks=80)


def test_failure_denominator_and_null_metrics():
    report=run_study(height=3,width=3,cases=1,blocked=(0,),radii=(1,2),max_ticks=1)
    assert all(row["status"]=="tick_limit" and row["excess_cost_pct"] is None for row in report["records"])
    for row in report["summary"]:
        assert row["reached"]==0 and row["success_pct"]==0
        assert row["mean_excess_cost_pct_reached"] is None
        assert row["mean_paired_cost_delta"] is None
        assert row["mean_observed_pct_all"]>0


@pytest.mark.parametrize("kwargs", [
    {"cases":0}, {"cases":9}, {"height":33}, {"radii":()},
    {"radii":(1,1)}, {"radii":(0,)}, {"radii":(1,2,3,4,5)},
    {"max_ticks":513}, {"blocked":(.2,.2)}, {"seed":True}
])
def test_limits(kwargs):
    with pytest.raises(ValueError):
        run_study(**kwargs)


def test_cli_exports_and_verified_example(tmp_path,capsys):
    out=tmp_path/"study"
    assert main(["research","--height","4","--width","6","--cases","1","--blocked",".15",
                 "--radii","1","2","--output",str(out)])==0
    report=json.loads((out/"study.json").read_text())
    assert json.loads(capsys.readouterr().out)==report["summary"]
    with (out/"study.csv").open() as stream:
        assert len(list(csv.DictReader(stream)))==2
    trace=json.loads((out/"example/sensor-trace.json").read_text())
    assert trace["cost"]==report["records"][0]["cost"]
    assert trace["status"]==report["records"][0]["status"]
    for path in (out/"study.png",out/"example/sensor.png",out/"example/sensor.gif"):
        with Image.open(path) as image:
            image.verify()
    with pytest.raises(FileExistsError):
        export_study(report,out)
