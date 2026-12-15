"""Command-line entry point for local simulation."""
import argparse
import json
from robonav.grid import InvalidMap, load_map
from robonav.planner import compare, plan


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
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
    args = parser.parse_args(argv)
    try:
        grid = load_map(args.map)
    except InvalidMap as exc:
        parser.error(str(exc))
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
