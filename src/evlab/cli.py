"""Command line: run the verification, with or without a deliberate fault, and draw the plot."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from evlab import __version__
from evlab.plot import svg
from evlab.report import text
from evlab.verify import FAULTS, run


def parser() -> argparse.ArgumentParser:
    main_parser = argparse.ArgumentParser(
        prog="evlab",
        description="Verify a finite-difference beam solver against closed-form references: three grids, "
        "the observed order of convergence, benchmark tolerances and property checks.",
    )
    main_parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = main_parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    verify = commands.add_parser("verify", help="run every check; exit status 1 if any check fails")
    verify.add_argument(
        "--fault", choices=sorted(FAULTS), help="inject a deliberate fault to see the checks fail"
    )
    verify.add_argument(
        "--out",
        type=Path,
        default=Path("out"),
        metavar="DIR",
        help="folder for the CSV exports (default: out)",
    )
    plot = commands.add_parser("plot", help="write the SVG of the error against the grid spacing")
    plot.add_argument("--out", type=Path, default=Path("docs/error-vs-grid-spacing.svg"), metavar="FILE")
    return main_parser


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "plot":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(svg(), encoding="utf-8")
        print(f"Wrote {args.out}")
        return 0
    report = run(args.fault or "", args.out)
    sys.stdout.write(text(report, f"{args.out.as_posix()}/"))
    return 0 if report.passed else 1
