"""Closed-form deflections of a simply supported beam, kept independent of the solver.

This module imports nothing from the solver. It takes plain numbers and evaluates the textbook
formulas for a prismatic Euler-Bernoulli beam on two pin supports, deflection positive downward:

    point load P at distance a from the left support (b = L - a)
        w(x) = P b x (L^2 - b^2 - x^2) / (6 EI L)                    for 0 <= x <= a
        w(x) = P a (L - x) (L^2 - a^2 - (L - x)^2) / (6 EI L)        for a <= x <= L
    uniform load q over the whole span
        w(x) = q x (L^3 - 2 L x^2 + x^3) / (24 EI)
    central point load, deflection at midspan
        w(L/2) = P L^3 / (48 EI)

Loads superpose because the relation is linear.
"""

from __future__ import annotations


def point_load(x: float, span: float, stiffness: float, position: float, force: float) -> float:
    a, b, length = position, span - position, span
    if x <= a:
        return force * b * x * (length**2 - b**2 - x**2) / (6 * stiffness * length)
    rest = length - x
    return force * a * rest * (length**2 - a**2 - rest**2) / (6 * stiffness * length)


def uniform_load(x: float, span: float, stiffness: float, intensity: float) -> float:
    return intensity * x * (span**3 - 2 * span * x**2 + x**3) / (24 * stiffness)


def deflection(
    x: float, span: float, stiffness: float, point_loads: list[tuple[float, float]], uniform: float = 0.0
) -> float:
    """Deflection at x for point loads given as (position, force) pairs plus a uniform load."""
    total = uniform_load(x, span, stiffness, uniform)
    for position, force in point_loads:
        total += point_load(x, span, stiffness, position, force)
    return total


def central_midspan(span: float, stiffness: float, force: float) -> float:
    return force * span**3 / (48 * stiffness)
