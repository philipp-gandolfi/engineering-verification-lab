"""Plain-text report of a verification run, the same on every platform."""

from __future__ import annotations

from evlab.cases import RAIL, SELF_WEIGHT, STIFFNESS, WALL, WIDTH
from evlab.verify import FAULTS, Report


def text(report: Report, out_label: str) -> str:
    lines = ["Engineering Verification Lab: a beam solver checked against closed-form references", ""]
    if report.fault:
        lines += [f"DELIBERATE FAULT {report.fault}: {FAULTS[report.fault]}.", ""]
    loads = " and ".join(f"{load.force:.0f} N at {load.position:.3f} m" for load in RAIL.loads)
    lines += [
        "Case R1: steel rail of a fictional equipment skid (MODEL values), simply supported",
        f"  span {RAIL.span:.3f} m, square hollow section "
        f"{WIDTH * 1e3:.0f} x {WIDTH * 1e3:.0f} x {WALL * 1e3:.0f} mm, EI {STIFFNESS:.1f} N m^2",
        f"  point loads {loads}; self-weight {SELF_WEIGHT:.2f} N/m",
        "",
        f"Grid study: largest error at the {report.grid[0].intervals + 1} stations that every grid shares",
        "     N   h [mm]   max deflection [mm]   max error [mm]   relative error   observed order",
    ]
    for row in report.grid:
        order = "–" if row.order is None else f"{row.order:.3f} (h ratio {row.ratio:.1f})"
        lines.append(
            f"  {row.intervals:4d}   {row.spacing * 1e3:6.1f}   {row.max_deflection * 1e3:19.5f}   "
            f"{row.max_error * 1e3:14.3e}   {row.relative_error:14.3e}   {order}"
        )
    lines += ["", "Checks"]
    for check in report.checks:
        lines.append(f"  {'PASS' if check.passed else 'FAIL'}  {check.id:<4} {check.name}")
        lines.append(f"              {check.detail}")
    failed = [check for check in report.checks if not check.passed]
    lines.append("")
    if failed:
        lines.append(
            f"Result: {len(failed)} of {len(report.checks)} checks fail "
            f"({', '.join(check.id for check in failed)}). Exit status 1."
        )
    else:
        lines.append(f"Result: all {len(report.checks)} checks pass. Exit status 0.")
    lines.append(f"Exports in {out_label}: " + ", ".join(path.name for path in report.exports))
    return "\n".join(lines) + "\n"
