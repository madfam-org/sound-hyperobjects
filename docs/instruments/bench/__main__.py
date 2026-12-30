"""Plan a local capture or compare isolated WAVs with the pinned instrument."""

import argparse
import json
from pathlib import Path

from design.catalogue import SOLVERS

from .plan import create
from .session import compare


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmd = cli.add_subparsers(dest="action", required=True)
    plan = cmd.add_parser("plan", help="Create a new recording session")
    plan.add_argument("folder", type=Path)
    target = plan.add_mutually_exclusive_group(required=True)
    target.add_argument("--instrument", nargs="+", choices=sorted(SOLVERS))
    target.add_argument(
        "--all", action="store_true", help="Include every published instrument"
    )
    plan.add_argument(
        "--port",
        type=int,
        nargs="+",
        help="Select zero-based ports on a single instrument",
    )
    plan.add_argument(
        "--effort",
        type=int,
        nargs="+",
        default=[68],
        help="1 to 100 percent, default 68",
    )
    plan.add_argument(
        "--repeats",
        type=int,
        default=1,
        help="Independent strikes per condition (1–10)",
    )
    plan.add_argument(
        "--air-rise-ms",
        type=int,
        default=0,
        help="Optional wind or bellows rise in 0–2000 ms",
    )
    test = cmd.add_parser(
        "compare", help="Create a separate offline report from the session"
    )
    test.add_argument("folder", type=Path)
    test.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    try:
        if args.action == "plan":
            count = create(
                args.folder,
                sorted(SOLVERS) if args.all else args.instrument,
                args.port,
                args.effort,
                args.repeats,
                args.air_rise_ms,
            )
            print(f"{count} planned takes in {args.folder / 'schedule.csv'}")
        else:
            print(json.dumps(compare(args.folder, args.out), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
