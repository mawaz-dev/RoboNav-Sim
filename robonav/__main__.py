"""Command-line entry point for local simulation."""
import argparse
import json
from pathlib import Path
from robonav import __version__
from robonav.grid import InvalidMap, load_map
from robonav.planner import compare, plan
from robonav.scenario import connectivity, generate


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"RoboNav-Sim {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="Validate and summarize a map.")
    inspect.add_argument("map")
    path = commands.add_parser("plan", help="Compute a route with BFS, Dijkstra or A*.")
    path.add_argument("map")
    path.add_argument("--algorithm", choices=("bfs","dijkstra","astar"), default="astar")
    bench = commands.add_parser("compare", help="Compare all three planners.")
    bench.add_argument("map")
    play = commands.add_parser("simulate", help="Run and export a validated route playback.")
    play.add_argument("map")
    play.add_argument("--algorithm",choices=("bfs","dijkstra","astar"),default="astar")
    play.add_argument("--output",required=True)
    check = commands.add_parser("connectivity", help="Report reachability in a map.")
    check.add_argument("map")
    gen = commands.add_parser("generate", help="Create a seeded connected synthetic map.")
    gen.add_argument("--height", type=int, default=16)
    gen.add_argument("--width", type=int, default=24)
    gen.add_argument("--seed", type=int, required=True)
    gen.add_argument("--blocked", type=float, default=0.25)
    gen.add_argument("--rough", type=float, default=0.2)
    gen.add_argument("--output", required=True)
    dynamic = commands.add_parser("dynamic", help="Simulate scheduled obstacles and replanning.")
    dynamic.add_argument("map")
    dynamic.add_argument("--events", required=True)
    dynamic.add_argument("--algorithm", choices=("bfs", "dijkstra", "astar"), default="astar")
    dynamic.add_argument("--max-ticks", type=int, default=256)
    dynamic.add_argument("--output", required=True)
    sensory = commands.add_parser("sensor", help="Explore with limited-range sensing.")
    sensory.add_argument("map")
    sensory.add_argument("--radius", type=int, default=2)
    sensory.add_argument("--max-ticks", type=int, default=256)
    sensory.add_argument("--algorithm", choices=("bfs", "dijkstra", "astar"), default="astar")
    sensory.add_argument("--output", required=True)
    experiment = commands.add_parser("benchmark", help="Run paired seeded planner experiments.")
    experiment.add_argument("--height", type=int, default=16)
    experiment.add_argument("--width", type=int, default=24)
    experiment.add_argument("--seed", type=int, default=42)
    experiment.add_argument("--cases", type=int, default=4)
    experiment.add_argument("--blocked", nargs="+", type=float, default=[0.15, 0.35])
    experiment.add_argument("--rough", type=float, default=0.3)
    experiment.add_argument("--repeats", type=int, default=3)
    experiment.add_argument("--output", required=True)
    motion = commands.add_parser("motion", help="Plan forward/turn actions with heading constraints.")
    motion.add_argument("map")
    motion.add_argument("--heading", choices=("N", "E", "S", "W"), default="E")
    motion.add_argument("--goal-heading", choices=("N", "E", "S", "W"))
    motion.add_argument("--turn-cost", type=int, default=2)
    motion.add_argument("--avoid-rough", action="store_true")
    motion.add_argument("--algorithm", choices=("astar", "dijkstra"), default="astar")
    motion.add_argument("--output", required=True)
    exp = commands.add_parser("experiment", help="Run a versioned multi-mode experiment manifest.")
    exp.add_argument("manifest")
    exp.add_argument("--output", required=True)
    audit = commands.add_parser("audit", help="Replay and check an experiment bundle.")
    audit.add_argument("bundle")
    dashboard = commands.add_parser("dashboard", help="Launch the local browser-based navigation lab.")
    dashboard.add_argument("--port", type=int, default=8765)
    dashboard.add_argument("--container-bind", action="store_true", help="Bind inside a container; publish only on host loopback.")
    study = commands.add_parser("research", help="Run a paired sensor-range research study.")
    study.add_argument("--height", type=int, default=12)
    study.add_argument("--width", type=int, default=16)
    study.add_argument("--seed", type=int, default=2026)
    study.add_argument("--cases", type=int, default=6)
    study.add_argument("--blocked", type=float, nargs="+", default=[0.15, 0.35])
    study.add_argument("--rough", type=float, default=0.3)
    study.add_argument("--radii", type=int, nargs="+", default=[1, 2, 4])
    study.add_argument("--max-ticks", type=int, default=256)
    study.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    if args.command == "research":
        from robonav.research import run_study, export_study
        try:
            report = run_study(height=args.height, width=args.width, seed=args.seed,
                               cases=args.cases, blocked=args.blocked, rough=args.rough,
                               radii=args.radii, max_ticks=args.max_ticks)
            export_study(report, args.output)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps(report["summary"], indent=2))
        return 0
    if args.command == "dashboard":
        from robonav.dashboard import serve
        try:
            serve(args.port, container_bind=args.container_bind)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        return 0
    if args.command in ("experiment", "audit"):
        from robonav.experiment import load_json, run_experiment, export_experiment, audit_experiment
        try:
            if args.command == "experiment":
                bundle = run_experiment(load_json(args.manifest))
                export_experiment(bundle, args.output)
                print(json.dumps(bundle["summary"], indent=2))
                return 0
            report = audit_experiment(load_json(args.bundle, bundle=True))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps(report, indent=2))
        return 0 if report["valid"] else 1
    if args.command == "benchmark":
        from robonav.benchmark import run_benchmark, export_benchmark
        try:
            report = run_benchmark(height=args.height, width=args.width, seed=args.seed,
                                   cases=args.cases, blocked=args.blocked,
                                   rough=args.rough, repeats=args.repeats)
            export_benchmark(report, args.output)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps(report["summary"], indent=2))
        return 0
    if args.command == "generate":
        try:
            grid = generate(args.height, args.width, seed=args.seed,
                            blocked_fraction=args.blocked, rough_fraction=args.rough)
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("x", encoding="ascii", newline="\n") as stream:
                stream.write("\n".join(grid.rows) + "\n")
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps({"seed": args.seed, "output": str(output), **grid.summary(),
                          **connectivity(grid)}, indent=2))
        return 0
    try:
        grid = load_map(args.map)
    except InvalidMap as exc:
        parser.error(str(exc))
    if args.command == "motion":
        from robonav.motion import MotionConfig, plan_motion
        try:
            config = MotionConfig(args.heading, args.goal_heading, args.turn_cost, args.avoid_rough)
            trace = plan_motion(grid, config, algorithm=args.algorithm)
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("x", encoding="utf-8") as stream:
                json.dump(trace, stream, indent=2)
                stream.write("\n")
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps({k: v for k, v in trace.items() if k not in ("records", "map")}, indent=2))
        return 0 if trace["status"] == "reached_goal" else 1
    if args.command == "sensor":
        from robonav.sensor import run_sensor
        from robonav.sensor_render import export_sensor
        try:
            trace = run_sensor(grid, radius=args.radius, algorithm=args.algorithm,
                               max_ticks=args.max_ticks)
            export_sensor(trace, args.output)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps({k: v for k, v in trace.items() if k not in ("map", "records")}, indent=2))
        return 0 if trace["status"] == "reached_goal" else 1
    if args.command == "dynamic":
        from robonav.dynamic import load_events, run_dynamic
        try:
            trace = run_dynamic(grid, load_events(args.events), algorithm=args.algorithm,
                                max_ticks=args.max_ticks)
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("x", encoding="utf-8") as stream:
                json.dump(trace, stream, indent=2)
                stream.write("\n")
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps({k: v for k, v in trace.items() if k not in ("records", "map")}, indent=2))
        return 0 if trace["status"] == "reached_goal" else 1
    if args.command == "connectivity":
        result = connectivity(grid)
        print(json.dumps(result, indent=2))
        return 0 if result["fully_connected"] else 1
    if args.command == "inspect":
        result = grid.summary()
    elif args.command == "compare":
        result = compare(grid)
    elif args.command == "simulate":
        from robonav.render import export_playback
        planned=plan(grid,args.algorithm)
        if not planned.found:
            print(json.dumps(planned.to_dict(),indent=2))
            return 1
        trace=export_playback(grid,planned,args.output)
        result={"found":True,"steps":trace["states"][-1]["step"],"cost":planned.cost,"output":args.output}
    else:
        planned = plan(grid,args.algorithm)
        print(json.dumps(planned.to_dict(),indent=2))
        return 0 if planned.found else 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
