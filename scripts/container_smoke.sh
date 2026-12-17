#!/usr/bin/env bash
# Build, execute, export and serve the actual image; no production exposure.
set -euo pipefail
export COMPOSE_PROJECT_NAME="robonav-ci-$$"
volume="robonav-artifacts-$$"
container="robonav-export-$$"
out=artifacts/container
mkdir -p "$out"
cleanup() {
  docker rm -f "$container" >/dev/null 2>&1 || true
  docker volume rm "$volume" >/dev/null 2>&1 || true
  docker compose down --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT
docker compose config >/dev/null
docker build -t robonav-sim:local .
docker image inspect robonav-sim:local --format '{{.Id}}' > "$out/image-id.txt"
test "$(docker run --rm --read-only --network none --entrypoint id robonav-sim:local -u)" = "10001"
docker run --rm --read-only --network none --cap-drop ALL --security-opt no-new-privileges robonav-sim:local inspect maps/demo.txt > "$out/inspect.json"
docker run --rm --read-only --network none --cap-drop ALL --security-opt no-new-privileges robonav-sim:local plan maps/demo.txt --algorithm astar > "$out/plan.json"
docker volume create "$volume" >/dev/null
docker run --name "$container" --read-only --network none --cap-drop ALL --security-opt no-new-privileges \
  --mount "type=volume,source=$volume,target=/artifacts" robonav-sim:local \
  simulate maps/demo.txt --output /artifacts/demo > "$out/simulation.json"
docker cp "$container:/artifacts/demo/." "$out/"
docker compose up -d --no-build
test "$(docker compose port dashboard 8765)" = "127.0.0.1:8765"
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8765/api/presets > "$out/presets.json"; then break; fi
  sleep 1
done
curl -fsS http://127.0.0.1:8765/ > "$out/dashboard.html"
curl -fsS -H 'Content-Type: application/json' --data '{"map":"S~~G\n....","algorithm":"astar"}' \
  http://127.0.0.1:8765/api/plan > "$out/dashboard-plan.json"
python - <<'PY'
import json
from pathlib import Path
from PIL import Image
out = Path("artifacts/container")
inspect = json.loads((out / "inspect.json").read_text())
plan = json.loads((out / "plan.json").read_text())
trace = json.loads((out / "trace.json").read_text())
dashboard = json.loads((out / "dashboard-plan.json").read_text())
assert inspect["width"] == 18 and plan["steps"] == 25 and plan["cost"] == 25
assert trace["states"][-1]["cost_so_far"] == 25
assert dashboard["plan"]["cost"] == 5 and dashboard["plan"]["found"]
assert len(json.loads((out / "presets.json").read_text())) == 4
assert "Navigation lab" in (out / "dashboard.html").read_text()
with Image.open(out / "route.png") as image:
    image.verify()
with Image.open(out / "route.gif") as image:
    assert image.n_frames > 1
    for index in range(image.n_frames):
        image.seek(index)
        image.load()
(out / "verification.json").write_text(json.dumps({
    "nonroot_uid": 10001, "read_only_cli": True, "network_disabled_cli": True,
    "dashboard_published_on": "127.0.0.1:8765",
    "demo_steps": plan["steps"], "demo_cost": plan["cost"],
    "dashboard_weighted_cost": dashboard["plan"]["cost"],
    "media_verified": True, "status": "passed"
}, indent=2) + "\n")
print("Container verification passed: nonroot CLI, actual replay export and loopback dashboard.")
PY
