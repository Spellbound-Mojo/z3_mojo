# User guide

## Expressions, operators, and helpers

Every expression is an `Ast` bound to its `Context`. You can build terms either
with the Pythonic helpers and operators or with the 1-to-1 `Context.mk_*`
methods; both produce the same `Ast` values:

```mojo
from apn_mojo import Rational
from z3_mojo import And, Context, Eq, Real, Solver

var ctx = Context()
var s = Solver.from_tactic(ctx, "qfnra-nlsat")
var x = Real("x", ctx)
var y = Real("y", ctx)

s.add(Eq(x * x + y * y, 1), x > Rational(1, 2), y > 0)
if s.check().is_sat():
    var m = s.model()
    var xv = m.get_rational(x)  # Optional[Rational]; None if irrational algebraic
```

`Ast` supports `+`, `-`, `*`, `/`, `//`, `%`, `**`, `&`, `|`, `^`, `~`, `<<`,
`>>`, `<`, `<=`, `>`, `>=`, and `arr[i]`, coercing `Int`, `apn_mojo.Integer`,
`apn_mojo.Rational`, `Bool`, and `String` literals to the AST's sort. Because
`==` on `Ast` is Mojo `Equatable` structural equality (`Bool`), use `Eq(a, b)`
or `a.eq(b)` (and `Ne(a, b)` / `a.ne(b)`) for Z3 equality formulas, and place
the `Ast` on the left side of `<`, `<=`, `>`, `>=` (write `x > 0` rather than
`0 < x`).

## Nonlinear real arithmetic (`QF_NRA` and `qfnra-nlsat`)

For quantifier-free polynomial constraints over the reals, Z3's `qfnra-nlsat`
tactic is usually much faster than the default solver:

```mojo
from apn_mojo import Integer, Rational
from z3_mojo import Context, Eq, Real, Solver

var ctx = Context()
var s = Solver.from_tactic(ctx, "qfnra-nlsat")
s.set_timeout_ms(1000)
s.set_seed(0)

var x = Real("x", ctx)
var y = Real("y", ctx)
s.add(Eq(x * x + y * y, 1), x > Rational(Integer(1), Integer(2)))

if s.check().is_sat():
    var m = s.model()
    var xv = m.get_rational(x)  # Optional[Rational]; None if irrational algebraic
```

!!! tip "Timeouts and resource limits"
    Z3 enforces `set_timeout_ms(ms)` to millisecond precision. For
    machine-independent bounds, use `set_rlimit(limit)`.

## Quantified real arithmetic (`NRA`)

For formulas with `mk_forall` or `mk_exists`, use the default `Solver(ctx)`:

```mojo
var ctx = Context()
var s = Solver(ctx)
s.set_timeout_ms(2000)

var x = ctx.mk_real_const("x")
var y = ctx.mk_real_const("y")
var body = ctx.mk_implies(
    ctx.mk_gt(x, ctx.mk_real(0)),
    ctx.mk_le(ctx.mk_add([ctx.mk_real(1), x, ctx.mk_mul(x, x)]), ctx.mk_mul(y, x)),
)
s.assert_formula(ctx.mk_forall([x], body))
assert_true(s.check().is_unsat())
```

## Unsat cores and incremental solving

When you need an unsat core, create the solver with `Solver.for_logic` rather
than `Solver.from_tactic` (tactic-wrapped solvers return an empty core for
tracked assertions):

```mojo
var s = Solver.for_logic(ctx, "QF_NRA")
s.set_unsat_core(True)

var x = ctx.mk_real_const("x")
var p1 = ctx.mk_bool_const("p1")
var p2 = ctx.mk_bool_const("p2")
s.assert_and_track(ctx.mk_gt(x, ctx.mk_real(2)), p1)
s.assert_and_track(ctx.mk_lt(ctx.mk_mul(x, x), ctx.mk_real(4)), p2)

if s.check().is_unsat():
    var core = s.get_unsat_core()  # List[Ast] of the tracked Bool constants
```

For incremental solving, use `s.push()`, `s.pop(n=1)`, and `s.reset()`.

## Tactics and goals

You can chain tactics with `and_then`, `or_else`, `try_for`, and `with_params`,
then turn the pipeline into a `Solver`:

```mojo
var p = Params.create(ctx)
p.set_uint("max_conflicts", 5)
p.set_bool("factor", True)
var tac = Tactic.create(ctx, "simplify").and_then(
    Tactic.create(ctx, "qfnra-nlsat").with_params(p)
)
var solver = tac.to_solver()
```

Or apply a tactic directly to a `Goal`:

```mojo
var g = Goal.create(ctx)
g.assert_formula(ctx.mk_eq(ctx.mk_add(ctx.mk_int(2), ctx.mk_int(3)), ctx.mk_int(5)))
var ar = Tactic.create(ctx, "simplify").apply(g)
var subgoal0 = ar.subgoal(0)
```

## Optimization (`Optimize`)

```mojo
var opt = Optimize.create(ctx)
var x = ctx.mk_int_const("x")
var y = ctx.mk_int_const("y")
opt.assert_formula(ctx.mk_ge(x, ctx.mk_int(0)))
opt.assert_formula(ctx.mk_ge(y, ctx.mk_int(0)))
opt.assert_formula(ctx.mk_le(ctx.mk_add(x, y), ctx.mk_int(10)))
var obj = opt.maximize(ctx.mk_add(ctx.mk_mul(ctx.mk_int(3), x), y))
if opt.check().is_sat():
    print("max =", opt.get_upper(obj))
```

## Real closed fields (`RcfNum`)

Z3 includes a real-closed-field arithmetic engine (`z3_rcf.h`) for exact
rationals, real algebraic roots, `pi`, `e`, and infinitesimals:

```mojo
var pi = ctx.mk_rcf_pi()
var e = ctx.mk_rcf_e()
assert_true(e.lt(pi))

var coeffs = List[RcfNum]()
coeffs.append(ctx.mk_rcf_int(-2))
coeffs.append(ctx.mk_rcf_int(0))
coeffs.append(ctx.mk_rcf_int(1))
var roots = RcfNum.mk_roots(ctx, coeffs)  # [-sqrt(2), +sqrt(2)]
assert_true(roots[1].mul(roots[1]).eq(ctx.mk_rcf_int(2)))
```

## Other theories

The rest of Z3's C API is exposed on `Context` and the corresponding handle
structs:

- **IEEE-754 floating point:** `mk_fpa_sort_64`, `mk_fpa_rne`, `mk_fpa_add`,
  `mk_fpa_fma`, `mk_fpa_eq`, `mk_fpa_is_nan`.
- **Bitvectors:** `mk_bv_const`, `mk_bvadd`, `mk_bvshl`, `mk_sign_ext`,
  `mk_extract`, `mk_concat`.
- **Strings and regular expressions:** `string_sort`, `mk_string`,
  `mk_seq_concat`, `mk_seq_contains`, `mk_re_star`, `mk_seq_in_re`,
  `get_string`.
- **Arrays and sets:** `array_sort`, `mk_select`, `mk_store`,
  `mk_const_array`, `mk_set_sort`.
- **Tuples, enums, and datatypes:** `mk_tuple_sort`, `mk_enumeration_sort`,
  `mk_list_sort`, `mk_constructor`, `mk_datatype`, `mk_datatypes`.
- **Polynomials and algebraic numbers:** `polynomial_subresultants`,
  `algebraic_roots`, `algebraic_add`.
- **Fixedpoint / Horn / Spacer:** `var fp = ctx.mk_fixedpoint()`,
  `fp.register_relation`, `fp.add_rule`, `fp.query`.
