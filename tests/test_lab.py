"""The solver must pass every check, and each deliberate fault must be caught by the checks."""

from __future__ import annotations

import ast
import contextlib
import csv
import io
import math
import tempfile
import unittest
from pathlib import Path

from evlab import cli, reference
from evlab.beam import Beam, PointLoad, solve
from evlab.cases import CENTRAL, GRIDS, RAIL
from evlab.plot import svg
from evlab.verify import FAULTS, _invalid_inputs, grid_study, run

ROOT = Path(__file__).resolve().parent.parent


def failed(report) -> set[str]:
    return {check.id for check in report.checks if not check.passed}


def cli_run(*args: str) -> tuple[int, str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        status = cli.main(list(args))
    return status, output.getvalue()


class Solver(unittest.TestCase):
    def test_the_solver_passes_every_check(self) -> None:
        report = run()
        self.assertEqual(len(report.checks), 11)
        self.assertEqual(failed(report), set())

    def test_the_error_falls_with_order_two_on_both_refinements(self) -> None:
        rows, _ = grid_study(RAIL, GRIDS)
        self.assertEqual([row.ratio for row in rows[1:]], [2.0, 2.5])
        for row in rows[1:]:
            self.assertAlmostEqual(row.order, 2.0, places=6)

    def test_three_grids_put_every_load_on_a_node(self) -> None:
        self.assertEqual(len(GRIDS), 3)
        for intervals in GRIDS:
            solve(RAIL, intervals)  # raises if a load falls between nodes

    def test_invalid_inputs_are_refused_with_a_reason(self) -> None:
        for label, beam, intervals in _invalid_inputs():
            with self.subTest(label), self.assertRaises(ValueError) as caught:
                solve(beam, intervals)  # type: ignore[arg-type]
            self.assertTrue(str(caught.exception))


class DeliberateFaults(unittest.TestCase):
    """Each fault must make specific checks fail and the command exit with status 1."""

    def test_a_perturbed_benchmark_is_caught(self) -> None:
        self.assertEqual(failed(run("perturbed-benchmark")), {"V2", "V3", "V4"})
        with tempfile.TemporaryDirectory() as folder:
            status, output = cli_run("verify", "--fault", "perturbed-benchmark", "--out", folder)
        self.assertEqual(status, 1)
        self.assertIn("FAIL  V4", output)

    def test_a_moment_sampled_half_a_cell_off_is_caught(self) -> None:
        report = run("shifted-moment")
        self.assertEqual(failed(report), {"V3", "V4", "V8"})
        orders = [row.order for row in report.grid[1:]]
        self.assertTrue(all(0.9 < order < 1.1 for order in orders))
        with tempfile.TemporaryDirectory() as folder:
            status, _ = cli_run("verify", "--fault", "shifted-moment", "--out", folder)
        self.assertEqual(status, 1)

    def test_the_central_benchmark_alone_misses_the_indexing_slip(self) -> None:
        check = next(c for c in run("shifted-moment").checks if c.id == "V2")
        self.assertTrue(check.passed)


class References(unittest.TestCase):
    def test_the_reference_module_does_not_import_the_solver(self) -> None:
        tree = ast.parse((ROOT / "src" / "evlab" / "reference.py").read_text(encoding="utf-8"))
        imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        imported |= {
            alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names
        }
        self.assertEqual({name for name in imported if name and name.startswith("evlab")}, set())

    def test_the_formulas_agree_with_classic_results(self) -> None:
        span, stiffness, force, q = 2.0, 1000.0, 50.0, 30.0
        self.assertAlmostEqual(
            reference.point_load(span / 2, span, stiffness, span / 2, force),
            reference.central_midspan(span, stiffness, force),
            places=12,
        )
        self.assertAlmostEqual(
            reference.uniform_load(span / 2, span, stiffness, q),
            5 * q * span**4 / (384 * stiffness),
            places=12,
        )
        left = reference.point_load(0.7 - 1e-12, span, stiffness, 0.7, force)
        right = reference.point_load(0.7 + 1e-12, span, stiffness, 0.7, force)
        self.assertAlmostEqual(left, right, places=9)
        self.assertEqual(reference.deflection(0.0, span, stiffness, [(0.7, force)], q), 0.0)

    def test_the_central_case_is_symmetric_and_loaded_at_midspan(self) -> None:
        self.assertEqual(CENTRAL.loads[0].position, CENTRAL.span / 2)
        beam = Beam(1.0, 10.0, (PointLoad(0.5, 1.0),))
        w = solve(beam, 10).w
        self.assertTrue(math.isclose(w[5], max(w)))


class Outputs(unittest.TestCase):
    def test_the_example_runs_match_the_code(self) -> None:
        runs = {"verify.txt": [], **{f"verify-fault-{name}.txt": ["--fault", name] for name in FAULTS}}
        for name, extra in runs.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                _, output = cli_run("verify", *extra, "--out", folder)
                output = output.replace(f"{Path(folder).as_posix()}/", "out/")
                self.assertEqual(output, (ROOT / "examples" / name).read_text(encoding="utf-8"))

    def test_the_exports_match_the_examples(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            run("", Path(folder))
            for name in ("grid_study.csv", "deflection_N100.csv", "checks.csv"):
                with self.subTest(name):
                    fresh = list(csv.reader((Path(folder) / name).read_text(encoding="utf-8").splitlines()))
                    kept = list(
                        csv.reader(
                            (ROOT / "examples" / "out" / name).read_text(encoding="utf-8").splitlines()
                        )
                    )
                    self.assertEqual(len(fresh), len(kept))
                    for new_row, old_row in zip(fresh, kept, strict=True):
                        for new, old in zip(new_row, old_row, strict=True):
                            try:
                                self.assertTrue(
                                    math.isclose(float(new), float(old), rel_tol=1e-9, abs_tol=1e-15)
                                )
                            except ValueError:
                                self.assertEqual(new, old)

    def test_the_plot_matches_the_code(self) -> None:
        self.assertEqual(svg(), (ROOT / "docs" / "error-vs-grid-spacing.svg").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
