# z3_mojo

In-process Mojo 1.2 bindings to the **Z3 SMT solver C API (`libz3`)** with exact [`apn_mojo`](https://github.com/Spellbound-Mojo/apn_mojo) `Integer`/`Rational` interop.

## Features

- Zero subprocesses: dynamically loads `libz3` (`Z3_MOJO_LIBRARY`, `$CONDA_PREFIX/lib/libz3.{so,dylib}`, or system paths) via Mojo `OwnedDLHandle`.
- Memory-safe RAII: `Context`, `Sort`, `Ast`, `Solver`, and `Model` share a reference-counted `_Z3ContextState` ensuring `Z3_solver_dec_ref`/`Z3_model_dec_ref` always run strictly before `Z3_del_context`.
- Nonlinear real arithmetic (`QF_NRA`, `Solver.from_tactic(ctx, "qfnra-nlsat")`, `Solver.for_logic(ctx, "QF_NRA")`) and quantified `NRA` (`mk_forall`, `mk_exists`).
- Exact arbitrary-precision `apn_mojo.Rational` numeral construction and model extraction, unsat-core extraction (`assert_and_track` + `get_unsat_core`), incremental `push`/`pop`/`reset`, and millisecond `timeout` / `rlimit` control.

## Quick Start

```sh
pixi install
pixi run test
```

## License

Apache-2.0 WITH LLVM-exception (Z3 itself is MIT-licensed).
