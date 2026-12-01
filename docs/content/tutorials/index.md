# Tutorials

This five-part series walks you through `z3_mojo` by solving real problems,
starting with basic constraints and exact models and working up to custom
theories and the low-level C API.

Every snippet in these tutorials comes from a complete, runnable file under
`docs/examples/` that runs in CI via `pixi run docs-test`.

| Part | Topic | Runnable file |
|---|---|---|
| [Part 1: First steps](part1-first-steps.md) | `Context`, variables, operators, `Solver`, exact `apn_mojo` models, `solutions` | `docs/examples/tutorial_01_first_steps.mojo` |
| [Part 2: Solver control](part2-solver-control.md) | `push`/`pop`, `unsat_core`, timeouts, `Optimize` soft constraints, `Tactic` & `Probe` | `docs/examples/tutorial_02_solver_control.mojo` |
| [Part 3: Theories in practice](part3-theories.md) | BitVectors, IEEE-754 FPA, Strings/Regex, Arrays, Polymorphic Datatypes, FiniteSets & GF(p) | `docs/examples/tutorial_03_theories.mojo` |
| [Part 4: Quantifiers, reachability & RCF](part4-quantifiers-rcf.md) | `ForAll`/`MultiPattern`, `RecFunction`, `Model.project`, `Fixedpoint`, `RcfNum` | `docs/examples/tutorial_04_quantifiers_rcf.mojo` |
| [Part 5: Extending Z3](part5-extending-z3.md) | `UserPropagator`, `OnClause`, `Optimize.set_on_model`, and the low-level C API (`z3_mojo.c`) | `docs/examples/tutorial_05_extending_z3.mojo` |

## Prerequisites

Make sure you have completed [Installation](../start/installation.md) and fetched
the pinned Z3 5.3.3 libraries (`pixi run fetch`). You can run any tutorial
program from the repository root with:

```sh
pixi run mojo run -I src docs/examples/tutorial_01_first_steps.mojo
```
