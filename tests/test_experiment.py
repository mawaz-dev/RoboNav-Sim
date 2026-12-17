import csv
import json

import pytest

from robonav.__main__ import main
from robonav.experiment import audit_experiment, load_json, run_experiment


def sample():
    return load_json("scenarios/experiment.json")


def test_multimode_metrics_replay_and_failures():
    bundle = run_experiment(sample())
    assert bundle == run_experiment(sample())
    assert audit_experiment(bundle)["valid"]
    summary = {r["id"]: r for r in bundle["summary"]}
    assert summary["static"]["cost"] == 5
    assert summary["dynamic"]["forward_moves"] == 5
    assert summary["sensor"]["observed_cells"] == 41
    assert summary["motion"]["turns"] == 3
    assert summary["unreachable"]["cost"] is None
    assert summary["unreachable"]["status"] == "unreachable"
    for name in ("static", "dynamic", "sensor", "motion"):
        rows = [r for r in bundle["steps"] if r["id"] == name]
        assert rows[0]["index"] == 0 and rows[0]["cost_so_far"] == 0
        assert rows[-1]["cost_so_far"] == summary[name]["cost"]


@pytest.mark.parametrize("field", ["manifest_sha256", "traces", "summary", "steps"])
def test_audit_detects_tampering(field):
    bundle = run_experiment(sample())
    bundle[field] = None
    result = audit_experiment(bundle)
    assert not result["valid"] and field in result["mismatches"]


def test_audit_detects_manifest_modification():
    bundle = run_experiment(sample())
    bundle["manifest"]["runs"][0]["map"] = ["S..G", "...."]
    assert not audit_experiment(bundle)["valid"]


@pytest.mark.parametrize("change", [
    {"id": "bad/id"}, {"mode": "unknown"}, {"algorithm": "random"},
    {"map": ["S"+"."*31+"G"]}, {"options": {"radius": 2}},
])
def test_manifest_validation(change):
    manifest = sample()
    manifest["runs"][0].update(change)
    with pytest.raises(ValueError):
        run_experiment(manifest)


def test_duplicate_ids_invalid_dynamic_events_and_tick_limits():
    for index, update in [(1, {"id": "static"}),
                          (1, {"options": {"events": [{"tick": 0, "cell": "02", "blocked": True}]}}),
                          (2, {"options": {"max_ticks": 513}})]:
        manifest = sample()
        manifest["runs"][index].update(update)
        with pytest.raises(ValueError):
            run_experiment(manifest)


def test_cli_exports_and_audits(tmp_path, capsys):
    out = tmp_path / "result"
    assert main(["experiment", "scenarios/experiment.json", "--output", str(out)]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert len(summary) == 5
    with (out / "runs.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 5
    with (out / "steps.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert rows[-1]["heading"] == "N"
    path = out / "experiment.json"
    assert main(["audit", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["valid"]
    bundle = json.loads(path.read_text())
    bundle["summary"][0]["cost"] = 0
    path.write_text(json.dumps(bundle))
    assert main(["audit", str(path)]) == 1
    assert not json.loads(capsys.readouterr().out)["valid"]


def test_bounded_json_rejects_duplicate_keys(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"runs":[],"runs":[]}')
    with pytest.raises(ValueError, match="Duplicate"):
        load_json(path)
    path.write_bytes(b" " * (128*1024+1))
    with pytest.raises(ValueError, match="size limit"):
        load_json(path)
