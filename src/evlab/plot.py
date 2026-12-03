"""Error against grid spacing as a standalone SVG, drawn with the standard library only.

Log-log axes: a straight line's slope is the observed order of convergence. The correct solver
and the shifted-moment fault are drawn side by side, so the difference in slope is visible.
"""

from __future__ import annotations

import math
from xml.sax.saxutils import escape

from evlab.cases import GRIDS, RAIL
from evlab.verify import GridRow, grid_study

WIDTH, HEIGHT = 720, 440
LEFT, RIGHT, TOP, BOTTOM = 84, 196, 96, 64
X_RANGE = (5.0, 50.0)  # mm
Y_RANGE = (1e-4, 1e-1)  # mm
X_TICKS = (5, 10, 20, 50)
Y_TICKS = (1e-4, 1e-3, 1e-2, 1e-1)

STYLE = """
  .surface { fill: #ffffff; }
  .ink { fill: #191919; }
  .ink-2 { fill: #666666; }
  .grid { stroke: #e7e7e7; stroke-width: 1; }
  .axis { stroke: #c2c2c2; stroke-width: 1; }
  .s1 { stroke: #257de0; } .s1-fill { fill: #257de0; }
  .s2 { stroke: #f47230; } .s2-fill { fill: #f47230; }
  .ring { stroke: #ffffff; stroke-width: 2; }
  .line { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
  text { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
  .title { font-size: 16px; font-weight: 600; }
  .small { font-size: 12px; }
  .tick { font-size: 12px; font-variant-numeric: tabular-nums; }
  @media (prefers-color-scheme: dark) {
    .surface { fill: #191919; }
    .ink { fill: #efefef; }
    .ink-2 { fill: #9c9c9c; }
    .grid { stroke: #303030; }
    .axis { stroke: #474747; }
    .s1 { stroke: #338ced; } .s1-fill { fill: #338ced; }
    .s2 { stroke: #e76624; } .s2-fill { fill: #e76624; }
    .ring { stroke: #191919; }
  }
"""


def _x(spacing_mm: float) -> float:
    low, high = (math.log10(v) for v in X_RANGE)
    return LEFT + (math.log10(spacing_mm) - low) / (high - low) * (WIDTH - LEFT - RIGHT)


def _y(error_mm: float) -> float:
    low, high = (math.log10(v) for v in Y_RANGE)
    return HEIGHT - BOTTOM - (math.log10(error_mm) - low) / (high - low) * (HEIGHT - TOP - BOTTOM)


def _tick(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


def _series(rows: list[GridRow], key: str, label: str) -> list[str]:
    points = [(_x(row.spacing * 1e3), _y(row.max_error * 1e3), row) for row in rows]
    path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y, _) in enumerate(points))
    parts = [f'<path class="line {key}" d="{path}"/>']
    for x, y, row in points:
        tip = (
            f"{label}: N = {row.intervals}, h = {row.spacing * 1e3:.1f} mm, "
            f"largest error {row.max_error * 1e3:.3e} mm"
        )
        parts.append(
            f'<circle class="{key}-fill ring" cx="{x:.1f}" cy="{y:.1f}" r="5"><title>{escape(tip)}</title>'
            f"</circle>"
        )
    return parts


def svg() -> str:
    solver, _ = grid_study(RAIL, GRIDS)
    fault, _ = grid_study(RAIL, GRIDS, "shifted-moment")
    plot_left, plot_right = LEFT, WIDTH - RIGHT
    plot_top, plot_bottom = TOP, HEIGHT - BOTTOM
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" aria-labelledby="chart-title chart-desc">',
        '<title id="chart-title">Error against grid spacing</title>',
        '<desc id="chart-desc">Log-log plot of the largest deflection error of rail R1 against the '
        "grid spacing for three grids. The correct solver falls with slope 2, the deliberate "
        "shifted-moment fault with slope 1.</desc>",
        f"<style>{STYLE}</style>",
        f'<rect class="surface" x="0" y="0" width="{WIDTH}" height="{HEIGHT}" rx="8"/>',
        '<text class="ink title" x="24" y="34">Error against grid spacing</text>',
        f'<text class="ink-2 small" x="24" y="54">Largest deflection error of rail R1 at the '
        f"{GRIDS[0] + 1} stations every grid shares, log-log axes</text>",
    ]
    legend = [("s1", "Solver"), ("s2", "Deliberate fault: moment sampled half a cell off")]
    cursor = 24
    for key, label in legend:
        out.append(f'<line class="line {key}" x1="{cursor}" y1="76" x2="{cursor + 18}" y2="76"/>')
        out.append(f'<circle class="{key}-fill ring" cx="{cursor + 9}" cy="76" r="4"/>')
        out.append(f'<text class="ink-2 small" x="{cursor + 26}" y="80">{escape(label)}</text>')
        cursor += 26 + 7 * len(label) + 28
    for value in Y_TICKS:
        y = _y(value)
        out.append(f'<line class="grid" x1="{plot_left}" y1="{y:.1f}" x2="{plot_right}" y2="{y:.1f}"/>')
        out.append(
            f'<text class="ink-2 tick" x="{plot_left - 8}" y="{y + 4:.1f}" text-anchor="end">'
            f"{_tick(value)}</text>"
        )
    for value in X_TICKS:
        x = _x(value)
        out.append(f'<line class="grid" x1="{x:.1f}" y1="{plot_top}" x2="{x:.1f}" y2="{plot_bottom}"/>')
        out.append(
            f'<text class="ink-2 tick" x="{x:.1f}" y="{plot_bottom + 18}" text-anchor="middle">{value}</text>'
        )
    out.append(
        f'<line class="axis" x1="{plot_left}" y1="{plot_bottom}" x2="{plot_right}" y2="{plot_bottom}"/>'
    )
    out.append(
        f'<text class="ink-2 small" x="{(plot_left + plot_right) / 2:.1f}" y="{HEIGHT - 18}" '
        'text-anchor="middle">Grid spacing h [mm]</text>'
    )
    out.append(
        f'<text class="ink-2 small" transform="translate(22 {(plot_top + plot_bottom) / 2:.1f}) rotate(-90)" '
        'text-anchor="middle">Largest error [mm]</text>'
    )
    out += _series(fault, "s2", "Shifted-moment fault")
    out += _series(solver, "s1", "Solver")
    for rows, name in ((solver, "solver"), (fault, "fault")):
        last = rows[0]  # the coarsest grid sits at the right end
        orders = sorted({f"{row.order:.2f}" for row in rows[1:]})
        shown = orders[0] if len(orders) == 1 else f"{orders[0]} to {orders[-1]}"
        x, y = _x(last.spacing * 1e3) + 12, _y(last.max_error * 1e3)
        out.append(f'<text class="ink small" x="{x:.1f}" y="{y - 2:.1f}">{name}</text>')
        out.append(f'<text class="ink-2 small" x="{x:.1f}" y="{y + 14:.1f}">observed order {shown}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"
