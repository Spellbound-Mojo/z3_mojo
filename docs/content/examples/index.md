# Example gallery

Every example below lives in `docs/examples/` and runs in CI via
`pixi run docs-test`.

| Example | File | What it shows |
|---|---|---|
| Quickstart | `docs/examples/quickstart.mojo` | Building a `Context`, using `qfnra-nlsat`, proving `x^2 < 0` is unsat |
| Nonlinear and quantified reals | `docs/examples/nonlinear_reals.mojo` | Exact `apn_mojo.Rational` model extraction (`355/113`) and quantified `NRA` |
| Unsat cores and incremental solving | `docs/examples/unsat_cores_and_incremental.mojo` | `Solver.for_logic("QF_NRA")`, `assert_and_track`, `get_unsat_core`, and `push`/`pop` |
| Tactics and optimization | `docs/examples/tactics_and_optimize.mojo` | Chaining `Tactic` with `Params`, and linear maximization with `Optimize` |
| RCF, floating point, and strings | `docs/examples/rcf_and_theories.mojo` | `RcfNum.mk_roots` (`sqrt(2)`), `pi`/`e`, IEEE-754 double `FPA`, and strings |

## Running the examples

From the repository root:

```sh
pixi run docs-test
```

Or run a single file:

```sh
pixi run mojo run -I src docs/examples/nonlinear_reals.mojo
```
