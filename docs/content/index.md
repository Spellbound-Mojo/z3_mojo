# Z3 Mojo

Z3 Mojo lets Mojo programs call the [Z3](https://github.com/Z3Prover/z3) SMT
solver directly in process through `libz3`. You build expressions on a
`Context`, assert them on a `Solver`, `Optimize`, or `Fixedpoint` instance, and
query satisfiability, exact models, unsat cores, tactics, or real-closed-field
numbers.

The bindings are generated from a single pinned Z3 release (currently Z3 5.3.3)
and checked against the C headers, all three target platform libraries, and the
official Python `z3-solver` package.

## First program

After [setting up a checkout](start/installation.md), run
`docs/examples/quickstart.mojo` from the repository root. It checks whether the
square of a real number can be negative:

```mojo
from std.testing import assert_true
from z3_mojo import Context, Solver

def main() raises:
    var ctx = Context()
    var solver = Solver.from_tactic(ctx, "qfnra-nlsat")
    var x = ctx.mk_real_const("x")
    var neg_sq = ctx.mk_lt(ctx.mk_mul(x, x), ctx.mk_real(0))
    solver.assert_formula(neg_sq)
    var res = solver.check()
    assert_true(res.is_unsat())
    print(neg_sq, "is", res)
```

A `Context` owns sorts, symbols, and expressions. A `Solver` holds assertions
and checks them. Every value keeps its `Context` alive until Mojo destroys it,
and any API error Z3 reports raises a Mojo `Error`.

## What the bindings cover

| Area | Coverage |
|---|---|
| Raw C API | All 817 exported functions across Z3's nine C headers, verified with `cc -Werror`. |
| Public Mojo API | 759 public methods and functions across all 29 Z3 handle types (618 generated, 141 hand-written). See the [coverage report](reference/coverage.md). |
| Automatic lifecycle | 40 `inc_ref`, `dec_ref`, `del`, and error-handler functions handled by RAII destructors. |
| Raw-only hooks | 18 C callback registration and manual refcounting functions, reachable via `z3_mojo.c_api()`. |
| Enums | All 10 Z3 C enums (370 entries), with values read directly from the C headers. |
| Exact numbers | Arbitrary-precision `apn_mojo.Integer` and `apn_mojo.Rational`, plus `RcfNum` for algebraic roots, `pi`, `e`, and infinitesimals. |
| Platforms | Linux x86-64, Linux ARM64, and macOS Apple Silicon (Mojo 1.2.0, Z3 5.3.3). |

## Find your starting point

| I want to... | Read |
|---|---|
| Install `z3_mojo` or work from a checkout | [Installation](start/installation.md) |
| Understand lifetimes, threads, and error handling | [Ownership and errors](start/ownership.md) |
| Solve nonlinear reals, quantified formulas, optimization, FPA, or strings | [User guide](guides/quickstart.md) |
| Port Python `z3-solver` code to Mojo | [Python to Mojo migration](guides/python-migration.md) |
| Run complete Mojo examples | [Example gallery](examples/index.md) |
| Look up a struct, method, or enum | [Public API](reference/api.md) and [Enums](reference/enums.md) |
| Check what is covered and what stays raw-only | [C API coverage](reference/coverage.md) |
| Understand the generator or bump Z3 | [Architecture](architecture/overview.md) and [Upgrading Z3](architecture/upgrades.md) |
