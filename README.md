# Engineering Verification Lab

[![tests](https://github.com/philipp-gandolfi/engineering-verification-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/philipp-gandolfi/engineering-verification-lab/actions/workflows/tests.yml)

**A finite-difference beam solver checked against closed-form references: three grids, the observed order of convergence, and two deliberate faults that the checks must catch.**

Status: `alpha` · Python 3.11 to 3.13 · Standard library only · Fictional MODEL case

## Try it in two minutes

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/philipp-gandolfi/engineering-verification-lab?quickstart=1)

**No install:** open a codespace, wait until the terminal is ready (about two minutes), then run `evlab verify`. A codespace runs on the free monthly hours of your own GitHub account.

With [uv](https://docs.astral.sh/uv/):

```sh
git clone https://github.com/philipp-gandolfi/engineering-verification-lab
cd engineering-verification-lab
uv run evlab verify                                # all 11 checks pass, exit status 0
uv run evlab verify --fault perturbed-benchmark    # the checks catch the fault, exit status 1
```

With pip and Python 3.11 or later:

```sh
git clone https://github.com/philipp-gandolfi/engineering-verification-lab
cd engineering-verification-lab
python3 -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
evlab verify --fault shifted-moment
```

Nothing to download and no package beyond Python itself. The three runs are also in [`examples/`](examples/), with the CSV exports of the passing run in [`examples/out/`](examples/out/).

## What you will see

```
Grid study: largest error at the 21 stations that every grid shares
     N   h [mm]   max deflection [mm]   max error [mm]   relative error   observed order
    20     40.0               2.40959        9.508e-03        3.960e-03   –
    40     20.0               2.40298        2.377e-03        9.901e-04   2.000 (h ratio 2.0)
   100      8.0               2.40113        3.803e-04        1.584e-04   2.000 (h ratio 2.5)

Checks
  PASS  V1   Zero load gives zero deflection
  PASS  V2   Central point load matches P L^3 / (48 EI) at midspan
  PASS  V3   Rail R1 matches the closed-form superposition
  PASS  V4   Observed order of convergence is 2
  ...
Result: all 11 checks pass. Exit status 0.
```

Full runs: [passing](examples/verify.txt) · [perturbed benchmark](examples/verify-fault-perturbed-benchmark.txt) · [moment sampled half a cell off](examples/verify-fault-shifted-moment.txt)

## Error against grid spacing

<img src="docs/error-vs-grid-spacing.svg" alt="Log-log plot of the largest deflection error against the grid spacing. The solver's error falls with slope 2; the shifted-moment fault's error falls with slope of about 1." width="720">

| Grid | h [mm] | Largest error, solver [mm] | Observed order | Largest error, shifted-moment fault [mm] | Observed order |
|---:|---:|---:|---:|---:|---:|
| N = 20 | 40 | 9.51e-03 | – | 4.16e-02 | – |
| N = 40 | 20 | 2.38e-03 | 2.000 | 2.17e-02 | 0.942 |
| N = 100 | 8 | 3.80e-04 | 2.000 | 8.88e-03 | 0.974 |

On log-log axes the slope is the order of convergence. Central differences promise order 2, and the solver delivers it on both refinements, computed from the actual spacing ratios 2.0 and 2.5. The fault still converges, only at order 1, which is exactly what check V4 exists to notice.

## The problem

A numerical result can look right and be wrong. A solver with an indexing slip returns smooth deflections of the right size, and a single benchmark at a single point can even agree with it. Verification needs more evidence: errors against independent references on several grids, an error that falls at the rate the method promises, property checks that hold exactly, and a run that fails loudly when something is broken.

## What the lab does

1. **Statics.** For a simply supported beam the support reactions and the bending moment M(x) follow from equilibrium alone.
2. **Solver.** The deflection w(x), positive downward, solves EI w'' = −M(x) with w = 0 at both supports. Central second differences on N equal intervals give a tridiagonal system, solved with the Thomas algorithm ([`beam.py`](src/evlab/beam.py)).
3. **Independent references.** The closed-form deflections for point loads and a uniform load live in [`reference.py`](src/evlab/reference.py), which imports nothing from the solver; a test enforces that.
4. **Grid study.** Rail R1 runs on N = 20, 40 and 100 intervals (h = 40, 20 and 8 mm). The error is taken at the 21 stations all three grids share, and the observed order is p = ln(E_coarse / E_fine) / ln(h_coarse / h_fine) with the actual spacing ratio.
5. **Checks.** Eleven checks, each with its tolerance, and the CSV exports read back. Any failed check sets exit status 1.

| Check | What it would catch |
|---|---|
| V1 Zero load gives exactly zero | a spurious source term or a boundary value that is not zero |
| V2 Central load against P L³ / (48 EI) | a wrong scale: units, stiffness, load |
| V3 Rail R1 against the closed-form superposition | errors that only show with unequal loads off center |
| V4 Observed order 2 ± 0.1 | a scheme or an index that is less accurate than the method promises |
| V5, V6 Doubling loads doubles, doubling EI halves | nonlinearity that should not be there |
| V7 More load deflects more at every node | sign errors |
| V8 A central load deflects symmetrically | shifts and off-by-one errors |
| V9 The moment closes to zero at the right support | wrong reactions |
| V10 Seven invalid inputs are refused with a reason | silent garbage in, garbage out |
| V11 Exported CSV reads back unchanged | lossy or broken exports |

## Two deliberate faults

| Fault | What is broken | Checks that fail |
|---|---|---|
| `perturbed-benchmark` | the reference uses a bending stiffness 2% too high, as if a benchmark had been entered wrong | V2, V3, V4 |
| `shifted-moment` | the solver samples the moment half a cell to the left of each node, an indexing slip | V3, V4, V8 |

V2 passes with the shifted moment: the central benchmark at midspan alone misses the slip. The asymmetric case, the order check and the symmetry check catch it. Each fault runs as its own test that expects exactly these failures, so the test suite stays green while the mechanism stays visible, and GitHub Actions also runs both faults and requires exit status 1.

## Verification, not validation

The checks show that the equations are solved correctly. They say nothing about whether the equations describe a real rail. The model assumes Euler-Bernoulli bending (plane sections stay plane, no shear deformation), small deflections, linear elastic steel, ideal pin supports, a prismatic section and loads that act at points. All values are fictional MODEL values, and nothing here was compared with a measurement.

## Run the tests

```sh
uv run python -m unittest -v
```

13 tests: the solver passes every check and converges with order 2 on both refinements; each deliberate fault fails exactly the expected checks and exits with status 1; the reference module does not import the solver and reproduces classic results; invalid inputs are refused; and the example runs, the CSV exports and the plot match the code. GitHub Actions runs them on Python 3.11, 3.12 and 3.13.

## Status: alpha

Limits:

- One beam type: simply supported, statically determinate, constant section.
- Point loads must sit on grid nodes; a load between nodes is refused rather than smeared.
- Deflection only: no stresses, buckling, dynamics or fatigue.

## How this was built

The exercise follows the numerical-verification module of the Applied Engineering Workbook that Philipp Gandolfi wrote: build a solver from the governing relation, keep the benchmarks independent of it, report the observed order from the actual refinement ratios, and prove that a perturbed benchmark produces a failed check and a nonzero exit. The case and all its values are new for this repository. The code was implemented with Claude and accepted against its 13 tests.

## Sources

- MIT OpenCourseWare, [2.080J Structural Mechanics, Fall 2013, Lecture 5](https://ocw.mit.edu/courses/2-080j-structural-mechanics-fall-2013/resources/mit2_080jf13_lecture5/): governing equations of beams and support conditions.
- The closed-form deflections of a simply supported beam under a point load and a uniform load are standard formulas from mechanics-of-materials texts; [`reference.py`](src/evlab/reference.py) states them in full.

## License

Apache 2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE). Rail R1 and the equipment skid are fictional.

## Contact

Philipp Gandolfi · [philipp.gandolfi@gmail.com](mailto:philipp.gandolfi@gmail.com) · [LinkedIn](https://www.linkedin.com/in/grinderxxi)
