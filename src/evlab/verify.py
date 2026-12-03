"""The verification run: a grid study, three benchmarks and the checks a solver must pass.

Numerical verification asks whether the equations are solved correctly. It does not ask whether
they describe the real rail; that is validation, and this lab does not claim it.
"""

from __future__ import annotations

import csv
import math
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from evlab import reference
from evlab.beam import Beam, PointLoad, Solution, moment, reactions, solve
from evlab.cases import CENTRAL, GRIDS, RAIL

TOLERANCE_BENCHMARK = 1e-3  # relative error on the finest grid
EXPECTED_ORDER = 2.0
TOLERANCE_ORDER = 0.1
TOLERANCE_EXACT = 1e-12  # relative, for properties that hold exactly in exact arithmetic

FAULTS = {
    "perturbed-benchmark": "the closed-form reference uses a bending stiffness 2% too high, as if the "
    "benchmark had been entered wrong",
    "shifted-moment": "the solver samples the bending moment half a cell to the left of each node, an "
    "indexing slip",
}


@dataclass(frozen=True)
class Check:
    id: str
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class GridRow:
    intervals: int
    spacing: float  # m
    max_deflection: float  # m, numerical, at the stations
    max_error: float  # m, at the stations
    relative_error: float
    order: float | None  # observed order against the previous, coarser grid
    ratio: float | None  # spacing ratio against the previous grid


@dataclass
class Report:
    fault: str
    grid: list[GridRow]
    checks: list[Check]
    finest: Solution
    exports: list[Path] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)


def _reference(beam: Beam, x: float, fault: str) -> float:
    stiffness = beam.stiffness * (1.02 if fault == "perturbed-benchmark" else 1.0)
    loads = [(load.position, load.force) for load in beam.loads]
    return reference.deflection(x, beam.span, stiffness, loads, beam.uniform)


def _solve(beam: Beam, intervals: int, fault: str) -> Solution:
    return solve(beam, intervals, moment_shift=0.5 if fault == "shifted-moment" else 0.0)


def grid_study(beam: Beam, grids: tuple[int, ...], fault: str = "") -> tuple[list[GridRow], list[Solution]]:
    """Errors at the nodes of the coarsest grid, which every finer grid shares."""
    coarsest = min(grids)
    stations = [beam.span * i / coarsest for i in range(coarsest + 1)]
    expected = [_reference(beam, x, fault) for x in stations]
    rows: list[GridRow] = []
    solutions = []
    for intervals in sorted(grids):
        step, rest = divmod(intervals, coarsest)
        if rest:
            raise ValueError(f"grid {intervals} does not contain the nodes of grid {coarsest}")
        solution = _solve(beam, intervals, fault)
        values = solution.w[::step]
        error = max(abs(value - target) for value, target in zip(values, expected, strict=True))
        largest = max(abs(target) for target in expected)
        order = ratio = None
        if rows:
            ratio = rows[-1].spacing / solution.spacing
            order = math.log(rows[-1].max_error / error) / math.log(ratio) if error > 0 else math.inf
        rows.append(
            GridRow(
                intervals, solution.spacing, max(abs(v) for v in values), error, error / largest, order, ratio
            )
        )
        solutions.append(solution)
    return rows, solutions


def _max_relative_difference(first: list[float], second: list[float]) -> float:
    scale = max(abs(value) for value in second) or 1.0
    return max(abs(a - b) for a, b in zip(first, second, strict=True)) / scale


def _invalid_inputs() -> list[tuple[str, Beam, object]]:
    rail = RAIL
    return [
        ("zero span", Beam(0.0, rail.stiffness), 20),
        ("negative bending stiffness", Beam(rail.span, -rail.stiffness), 20),
        ("load that is not a number", Beam(rail.span, rail.stiffness, (PointLoad(0.20, math.nan),)), 20),
        ("load outside the span", Beam(rail.span, rail.stiffness, (PointLoad(0.85, 100.0),)), 20),
        ("load between grid nodes", Beam(rail.span, rail.stiffness, (PointLoad(0.21, 100.0),)), 20),
        ("a single interval", rail, 1),
        ("a fractional number of intervals", rail, 2.5),
    ]


def write_csv(path: Path, header: list[str], rows: list[list[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(
            [[repr(value) if isinstance(value, float) else value for value in row] for row in rows]
        )


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def run(fault: str = "", out: Path | None = None) -> Report:
    if fault and fault not in FAULTS:
        raise ValueError(f"unknown fault {fault!r}; choose one of {', '.join(FAULTS)}")
    checks: list[Check] = []
    rows, solutions = grid_study(RAIL, GRIDS, fault)
    finest = solutions[-1]
    finest_n = finest.intervals

    zero = Beam(RAIL.span, RAIL.stiffness, tuple(PointLoad(p.position, 0.0) for p in RAIL.loads), 0.0)
    zero_w = _solve(zero, GRIDS[0], fault).w
    checks.append(
        Check(
            "V1",
            "Zero load gives zero deflection",
            all(value == 0.0 for value in zero_w),
            f"largest |w| = {max(abs(v) for v in zero_w):g} m, must be exactly 0",
        )
    )

    central = _solve(CENTRAL, finest_n, fault)
    midspan = central.w[finest_n // 2]
    exact = reference.central_midspan(
        CENTRAL.span,
        CENTRAL.stiffness * (1.02 if fault == "perturbed-benchmark" else 1.0),
        CENTRAL.loads[0].force,
    )
    error = abs(midspan - exact) / abs(exact)
    checks.append(
        Check(
            "V2",
            "Central point load matches P L^3 / (48 EI) at midspan",
            error <= TOLERANCE_BENCHMARK,
            f"relative error {error:.2e} on N = {finest_n}, tolerance {TOLERANCE_BENCHMARK:.0e}",
        )
    )

    last = rows[-1]
    checks.append(
        Check(
            "V3",
            "Rail R1 matches the closed-form superposition",
            last.relative_error <= TOLERANCE_BENCHMARK,
            f"relative error {last.relative_error:.2e} on N = {finest_n}, "
            f"tolerance {TOLERANCE_BENCHMARK:.0e}",
        )
    )

    orders = [row.order for row in rows if row.order is not None]
    in_band = all(abs(order - EXPECTED_ORDER) <= TOLERANCE_ORDER for order in orders)
    shown = ", ".join(f"{order:.3f}" for order in orders)
    checks.append(
        Check(
            "V4",
            "Observed order of convergence is 2",
            in_band,
            f"observed {shown}, expected {EXPECTED_ORDER:g} ± {TOLERANCE_ORDER:g}",
        )
    )

    base = _solve(RAIL, finest_n, fault).w
    doubled = _solve(RAIL.scaled(load_factor=2.0), finest_n, fault).w
    gap = _max_relative_difference(doubled, [2 * value for value in base])
    checks.append(
        Check(
            "V5",
            "Doubling every load doubles every deflection",
            gap <= TOLERANCE_EXACT,
            f"largest relative difference {gap:.1e}, tolerance {TOLERANCE_EXACT:.0e}",
        )
    )

    stiffer = _solve(RAIL.scaled(stiffness_factor=2.0), finest_n, fault).w
    gap = _max_relative_difference(stiffer, [value / 2 for value in base])
    checks.append(
        Check(
            "V6",
            "Doubling the bending stiffness halves every deflection",
            gap <= TOLERANCE_EXACT,
            f"largest relative difference {gap:.1e}, tolerance {TOLERANCE_EXACT:.0e}",
        )
    )

    heavier = Beam(
        RAIL.span,
        RAIL.stiffness,
        (PointLoad(RAIL.loads[0].position, RAIL.loads[0].force * 1.1), *RAIL.loads[1:]),
        RAIL.uniform,
    )
    more = _solve(heavier, finest_n, fault).w
    rising = all(after > before for after, before in zip(more[1:-1], base[1:-1], strict=True))
    checks.append(
        Check(
            "V7",
            "10% more load on the first foot increases the deflection everywhere",
            rising,
            f"{sum(a > b for a, b in zip(more[1:-1], base[1:-1], strict=True))} of "
            f"{finest_n - 1} interior nodes deflect more",
        )
    )

    mirror = _max_relative_difference(central.w, central.w[::-1])
    checks.append(
        Check(
            "V8",
            "A central load gives a symmetric deflection",
            mirror <= TOLERANCE_EXACT,
            f"largest relative difference to the mirror image {mirror:.1e}, tolerance {TOLERANCE_EXACT:.0e}",
        )
    )

    left, right = reactions(RAIL)
    closing = abs(moment(RAIL, RAIL.span))
    scale = sum(abs(p.force) for p in RAIL.loads) * RAIL.span + abs(RAIL.uniform) * RAIL.span**2
    checks.append(
        Check(
            "V9",
            "Statics: the bending moment closes to zero at the right support",
            closing <= TOLERANCE_EXACT * scale,
            f"M(L) = {closing:.1e} N m with reactions {left:.2f} N and {right:.2f} N",
        )
    )

    refused = []
    for label, beam, intervals in _invalid_inputs():
        try:
            solve(beam, intervals)  # type: ignore[arg-type]
        except ValueError:
            refused.append(label)
    cases = len(_invalid_inputs())
    checks.append(
        Check(
            "V10",
            "Invalid inputs are refused with a reason",
            len(refused) == cases,
            f"{len(refused)} of {cases} refused",
        )
    )

    folder = out or Path(tempfile.mkdtemp(prefix="evlab-"))
    folder.mkdir(parents=True, exist_ok=True)
    stations = [_reference(RAIL, x, fault) for x in finest.x]
    table = [[x, w, target, w - target] for x, w, target in zip(finest.x, finest.w, stations, strict=True)]
    deflection_csv = folder / f"deflection_N{finest_n}.csv"
    write_csv(deflection_csv, ["x_m", "w_numerical_m", "w_reference_m", "error_m"], table)
    grid_csv = folder / "grid_study.csv"
    write_csv(
        grid_csv,
        [
            "intervals",
            "spacing_m",
            "max_deflection_m",
            "max_error_m",
            "relative_error",
            "observed_order",
            "spacing_ratio",
        ],
        [
            [
                r.intervals,
                r.spacing,
                r.max_deflection,
                r.max_error,
                r.relative_error,
                "" if r.order is None else r.order,
                "" if r.ratio is None else r.ratio,
            ]
            for r in rows
        ],
    )
    back = read_csv(deflection_csv)
    same = len(back) == len(table) and all(
        [float(row["x_m"]), float(row["w_numerical_m"]), float(row["w_reference_m"]), float(row["error_m"])]
        == line
        for row, line in zip(back, table, strict=True)
    )
    checks.append(
        Check(
            "V11",
            "Exported results read back unchanged",
            same,
            f"{len(back)} rows of {deflection_csv.name} read back, values identical: {same}",
        )
    )
    checks_csv = folder / "checks.csv"
    write_csv(
        checks_csv,
        ["id", "check", "status", "detail"],
        [[c.id, c.name, "PASS" if c.passed else "FAIL", c.detail] for c in checks],
    )
    return Report(fault, rows, checks, finest, [grid_csv, deflection_csv, checks_csv])
