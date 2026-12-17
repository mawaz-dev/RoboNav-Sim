# Container deployment and reproducibility

Prerequisites: Docker Engine or Docker Desktop with Docker Compose v2.
From the repository root:

```sh
docker build -t robonav-sim:local .
docker run --rm --read-only --network none --cap-drop ALL --security-opt no-new-privileges robonav-sim:local inspect maps/demo.txt
docker run --rm --read-only --network none robonav-sim:local plan maps/demo.txt --algorithm astar
```

The image uses Python 3.11.14 (Debian bookworm slim) and exactly pinned
Pillow runtime dependency; pytest/Hypothesis and browser tools are
development-only. It is not a byte-identical build guarantee because the
base tag and package distribution remain external. The container process
runs under UID/GID 10001, application files are root-owned, and only the
explicit artifact directory is writable in the read-only examples.

Export a real simulation with a named volume (avoids host permissions
differences on Linux):

```sh
docker volume create robonav-demo
docker run --name robonav-demo-export --read-only --network none --mount type=volume,source=robonav-demo,target=/artifacts robonav-sim:local simulate maps/demo.txt --output /artifacts/run
mkdir -p artifacts/container-demo
docker cp robonav-demo-export:/artifacts/run/. artifacts/container-demo/
docker rm robonav-demo-export
```

Choose a fresh volume/output path for isolated experiments; the named
volume is retained unless you explicitly remove it.

Run the local dashboard:

```sh
docker compose up -d --build
docker compose ps
docker compose logs dashboard
docker compose down
```

Open http://127.0.0.1:8765. Compose publishes only to the host
loopback interface, uses a read-only root filesystem, drops capabilities
and enables no-new-privileges. The dashboard health check requests the
actual preset API. The container-only flag binds on the container's
network interfaces to enable Docker port forwarding; **never publish
the service on all host interfaces or deploy it to the public Internet**.
Outside a container the dashboard still binds to 127.0.0.1 by default.
Host and Origin validation remain in both modes; use port 8765 in the
provided Compose configuration.

CI performs an actual build, verifies UID 10001, runs the CLI with
network disabled and a read-only root, copies the generated PNG/GIF/JSON,
starts Compose and checks the actual dashboard API. Repeat with
`bash scripts/container_smoke.sh` on a Docker-capable machine after
installing requirements.txt; port 8765 must be available and output is
written under artifacts/container.

[Actual successful CI verification record](media/container-verification.json)
from the Patch 13 Docker build and smoke run.
