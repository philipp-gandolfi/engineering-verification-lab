"""The fictional case: rail R1 of an equipment skid, and a central-load benchmark beam.

All values are MODEL values chosen for the exercise. The section is a square hollow steel
section; E, density and g are common textbook values.
"""

from __future__ import annotations

from evlab.beam import Beam, PointLoad

E_STEEL = 200e9  # Pa
DENSITY_STEEL = 7850.0  # kg/m^3
GRAVITY = 9.81  # m/s^2
WIDTH = 0.020  # m, outside width of the square hollow section
WALL = 0.002  # m


def section_inertia(width: float = WIDTH, wall: float = WALL) -> float:
    inner = width - 2 * wall
    return (width**4 - inner**4) / 12


def section_area(width: float = WIDTH, wall: float = WALL) -> float:
    inner = width - 2 * wall
    return width**2 - inner**2


STIFFNESS = E_STEEL * section_inertia()  # N m^2
SELF_WEIGHT = DENSITY_STEEL * section_area() * GRAVITY  # N/m
SPAN = 0.80  # m

RAIL = Beam(SPAN, STIFFNESS, (PointLoad(0.20, 300.0), PointLoad(0.56, 180.0)), SELF_WEIGHT, "R1")
CENTRAL = Beam(SPAN, STIFFNESS, (PointLoad(SPAN / 2, 400.0),), 0.0, "central point load")
GRIDS = (20, 40, 100)  # intervals; spacing ratios 2.0 and 2.5, every load on a node of every grid
