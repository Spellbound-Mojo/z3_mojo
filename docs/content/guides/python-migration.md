# Python to Mojo migration

If you already know Z3's Python API (`z3-solver`), this table maps the common
calls to `z3_mojo`.

| Python (`z3`) | Mojo (`z3_mojo`) | Notes |
|---|---|---|
| `ctx = z3.Context()` | `var ctx = Context()` | Always explicit; there is no hidden global context. |
| `x = z3.Real('x', ctx)` | `var x = ctx.mk_real_const("x")` | Also `mk_int_const`, `mk_bool_const`, `mk_bv_const`. |
| `z3.Q(217, 100, ctx)` | `ctx.mk_real(Rational(Integer(217), Integer(100)))` | Exact rational via `apn_mojo`. |
| `x + y`, `x * y`, `x <= y` | `ctx.mk_add(x, y)`, `ctx.mk_mul(x, y)`, `ctx.mk_le(x, y)` | List overloads like `ctx.mk_add([a, b, c])` work too. |
| `z3.And(a, b, c)` | `ctx.mk_and([a, b, c])` | Binary `ctx.mk_and(a, b)` works too. |
| `z3.ForAll([x], body)` | `ctx.mk_forall([x], body)` | `x` is a normal constant from `mk_real_const`. |
| `z3.Solver(ctx=ctx)` | `var s = Solver(ctx)` | General solver, including quantified `NRA`. |
| `z3.SolverFor('QF_NRA', ctx)` | `var s = Solver.for_logic(ctx, "QF_NRA")` | Uses `nlsat` and supports unsat cores. |
| `z3.Tactic('qfnra-nlsat', ctx).solver()` | `var s = Solver.from_tactic(ctx, "qfnra-nlsat")` | Fastest for pure `QF_NRA` checks. |
| `s.set('timeout', 500)` | `s.set_timeout_ms(500)` | Timeout in milliseconds. |
| `s.set('random_seed', 0)` / `seed=0` | `s.set_seed(0)` | Picks `"seed"` or `"random_seed"` automatically. |
| `s.add(f)` | `s.assert_formula(f)` | |
| `s.assert_and_track(f, 'p1')` | `s.assert_and_track(f, ctx.mk_bool_const("p1"))` | Pass a `Bool` `Ast` as the tracker. |
| `s.check() == z3.unsat` | `s.check().is_unsat()` | Also `.is_sat()` and `.is_unknown()`. |
| `m = s.model(); m.eval(x, True)` | `var m = s.get_model(); m.value().eval(x)` | `Model` is `Movable`; use `get_rational` / `get_integer` for exact values. |
| `z3.Optimize(ctx=ctx)` | `var opt = Optimize.create(ctx)` | `maximize`, `minimize`, `get_lower`, `get_upper`. |
| `z3.z3rcf.Pi(ctx)` | `ctx.mk_rcf_pi()` | Full `RcfNum` API (`mk_roots`, `interval`, `to_decimal`). |

## Three Z3 quirks worth knowing

1. **Unsat cores need `Solver.for_logic`, not `Solver.from_tactic`.** A
   tactic-backed solver (`Solver.from_tactic(ctx, "qfnra-nlsat")`) returns an
   empty unsat core (`[]`) when given tracked assertions. Use `from_tactic` for
   fast satisfiability checks and `Solver.for_logic(ctx, "QF_NRA")` with
   `set_unsat_core(True)` when minimizing unsat cores.
2. **Seed parameter names differ by solver kind.** Z3 calls the seed parameter
   `"seed"` on tactic solvers and `"random_seed"` on standard and logic
   solvers. `Solver.set_seed(n)` remembers which constructor created the solver
   and sets the right parameter.
3. **Irrational algebraic model values.** When a nonlinear query only has
   irrational solutions (such as `x^2 = 2`), `ast.is_algebraic_number()` is
   `True` and `model.get_rational(x)` returns `None` rather than silently
   rounding. Inspect those values with `ast.to_string()` or the
   `ctx.algebraic_*` methods.
