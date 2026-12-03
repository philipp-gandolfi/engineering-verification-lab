"""Deflection of a simply supported beam by finite differences.

The beam is statically determinate, so the bending moment M(x) follows from equilibrium alone.
The deflection w(x), positive downward, then solves the Euler-Bernoulli relation

    EI w''(x) = -M(x),   w(0) = w(L) = 0,

where M is positive for sagging. Central second differences on N equal intervals turn this into
a symmetric tridiagonal system, solved with the Thomas algorithm. Loads act downward and are
positive; units are SI throughout (m, N, N/m, N m^2).

Point loads must sit on grid nodes. The moment then has its kinks exactly at nodes, and the
scheme converges with order 2; a load between nodes would still converge, but with an error
that jumps with the load's position inside its cell.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

NODE_TOLERANCE = 1e-9  # relative to the grid spacing


@dataclass(frozen=True)
class PointLoad:
    position: float  # m from the left support
    force: float  # N, downward positive


@dataclass(frozen=True)
class Beam:
    span: float  # m
    stiffness: float  # EI in N m^2
    loads: tuple[PointLoad, ...] = ()
    uniform: float = 0.0  # N/m over the whole span, downward positive
    name: str = ""

    def scaled(self, load_factor: float = 1.0, stiffness_factor: float = 1.0) -> Beam:
        return Beam(
            self.span,
            self.stiffness * stiffness_factor,
            tuple(PointLoad(p.position, p.force * load_factor) for p in self.loads),
            self.uniform * load_factor,
            self.name,
        )


@dataclass
class Solution:
    beam: Beam
    intervals: int
    x: list[float] = field(default_factory=list)  # node positions, m
    w: list[float] = field(default_factory=list)  # deflection at the nodes, m, downward positive

    @property
    def spacing(self) -> float:
        return self.beam.span / self.intervals


def _finite(value: float) -> bool:
    return isinstance(value, int | float) and math.isfinite(value)


def validate(beam: Beam, intervals: int) -> None:
    """Refuse inputs the solver cannot answer correctly, with the reason."""
    if not _finite(beam.span) or beam.span <= 0:
        raise ValueError(f"span must be a positive number of meters, got {beam.span!r}")
    if not _finite(beam.stiffness) or beam.stiffness <= 0:
        raise ValueError(f"bending stiffness EI must be positive, got {beam.stiffness!r}")
    if not _finite(beam.uniform):
        raise ValueError(f"uniform load must be a finite number, got {beam.uniform!r}")
    if isinstance(intervals, bool) or not isinstance(intervals, int) or intervals < 2:
        raise ValueError(f"the grid needs an integer number of at least 2 intervals, got {intervals!r}")
    spacing = beam.span / intervals
    for load in beam.loads:
        if not _finite(load.force):
            raise ValueError(f"point load must be a finite force, got {load.force!r}")
        if not _finite(load.position) or not 0 < load.position < beam.span:
            raise ValueError(
                f"point load position {load.position!r} m lies outside the span (0, {beam.span}) m"
            )
        steps = load.position / spacing
        if abs(steps - round(steps)) > NODE_TOLERANCE:
            raise ValueError(
                f"point load at {load.position} m is not a node of the {intervals}-interval grid "
                f"(spacing {spacing:g} m)"
            )


def reactions(beam: Beam) -> tuple[float, float]:
    """Support reactions (left, right) in N, upward positive, from equilibrium."""
    total = sum(load.force for load in beam.loads) + beam.uniform * beam.span
    moment_about_left = (
        sum(load.force * load.position for load in beam.loads) + beam.uniform * beam.span**2 / 2
    )
    right = moment_about_left / beam.span
    return total - right, right


def moment(beam: Beam, x: float) -> float:
    """Bending moment at x in N m, sagging positive."""
    left, _ = reactions(beam)
    value = left * x - beam.uniform * x * x / 2
    for load in beam.loads:
        if load.position < x:
            value -= load.force * (x - load.position)
    return value


def solve(beam: Beam, intervals: int, *, moment_shift: float = 0.0) -> Solution:
    """Deflection at the N + 1 nodes of a uniform grid.

    `moment_shift` moves the points where the moment is sampled by that fraction of a cell. It
    exists only to reproduce a deliberate fault; the correct solver samples at the nodes.
    """
    validate(beam, intervals)
    h = beam.span / intervals
    x = [i * h for i in range(intervals + 1)]
    # Interior equations, multiplied by -h^2: -w[i-1] + 2 w[i] - w[i+1] = h^2 M(x_i) / EI
    rhs = [h * h * moment(beam, x[i] - moment_shift * h) / beam.stiffness for i in range(1, intervals)]
    w_inner = _thomas(rhs)
    return Solution(beam, intervals, x, [0.0, *w_inner, 0.0])


def _thomas(rhs: list[float]) -> list[float]:
    """Solve the tridiagonal system with 2 on the diagonal and -1 beside it."""
    n = len(rhs)
    upper = [0.0] * n
    value = [0.0] * n
    pivot = 2.0
    upper[0] = -1.0 / pivot
    value[0] = rhs[0] / pivot
    for i in range(1, n):
        pivot = 2.0 + upper[i - 1]
        upper[i] = -1.0 / pivot
        value[i] = (rhs[i] + value[i - 1]) / pivot
    result = [0.0] * n
    result[-1] = value[-1]
    for i in range(n - 2, -1, -1):
        result[i] = value[i] - upper[i] * result[i + 1]
    return result
