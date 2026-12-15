"""Command-line entry point for local simulation."""
import argparse
import json
from robonav.grid import InvalidMap, load_map


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="Validate and summarize a map.")
    inspect.add_argument("map")
    args = parser.parse_args(argv)
    try:
        grid = load_map(args.map)
    except InvalidMap as exc:
        parser.error(str(exc))
    print(json.dumps(grid.summary(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
