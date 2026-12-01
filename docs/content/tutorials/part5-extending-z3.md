# Part 5: Extending Z3 — user propagators, callbacks, and the C API

In the final part of the series, you will hook directly into Z3's search loop
using safe Mojo callback traits (`UserPropagator`, `ClauseHandler`,
`ModelHandler`), and then drop down to the 1-to-1 low-level C API (`z3_mojo.c`)
with manual `Z3_mk_context_rc` reference counting.

Full runnable file: `docs/examples/tutorial_05_extending_z3.mojo`.

## 1. Building a custom `UserPropagator`

A `UserPropagator` lets you inject domain knowledge directly into Z3's CDCL(T)
engine without encoding every rule upfront as static clauses. Here we write a
propagator that tracks Boolean assignments across `push`/`pop` backtracking,
counts every even-parity assignment over three Boolean variables during
`final()`, and calls `cb.conflict(self.vars)` to keep Z3 searching until all
assignments have been explored:

```mojo
from std.memory import ArcPointer
from z3_mojo import Ast, Bools, Context, SimpleSolver, SolverCallback, UserPropagator, unsat

struct EvenParityEnumerator(UserPropagator):
    var vars: List[Ast]
    var vals: List[Bool]
    var limits: List[Int]
    var valid_models: Int

    def __init__(out self):
        self.vars = List[Ast]()
        self.vals = List[Bool]()
        self.limits = List[Int]()
        self.valid_models = 0

    def push(mut self) raises:
        self.limits.append(len(self.vars))

    def pop(mut self, num_scopes: Int) raises:
        var idx = len(self.limits) - num_scopes
        if idx < 0:
            idx = 0
        var n = self.limits[idx]
        while len(self.limits) > idx:
            _ = self.limits.pop()
        while len(self.vars) > n:
            _ = self.vars.pop()
            _ = self.vals.pop()

    def fixed(mut self, cb: SolverCallback, term: Ast, value: Ast) raises:
        self.vars.append(term)
        self.vals.append(value.is_true())

    def final(mut self, cb: SolverCallback) raises:
        var trues = 0
        for i in range(len(self.vals)):
            if self.vals[i]:
                trues += 1
        if trues % 2 == 0:
            self.valid_models += 1
        _ = cb.conflict(self.vars)
```

Attach the propagator with `s.set_propagator(prop, fixed=True, final=True)` and
register the variables to watch with `s.propagate_register(...)`:

```mojo
var ctx = Context()
var s = SimpleSolver(ctx)
var prop = ArcPointer(EvenParityEnumerator())
s.set_propagator(prop, fixed=True, final=True)

var bs = Bools("b0 b1 b2", ctx)
for i in range(3):
    s.propagate_register(bs[i])

assert_equal(s.check(), unsat)
assert_equal(prop[].valid_models, 4)  # 000, 011, 101, 110
```

Enable only the callbacks you actually implement (`fixed`, `final`, `eq`,
`diseq`, `created`, `decide`, `on_binding`) so Z3 skips unnecessary callbacks.
Any Mojo `Error` raised inside a callback is caught safely before returning to
C and re-raised as soon as `s.check()` returns.

## 2. Observing clauses (`OnClause`) and optimization progress (`set_on_model`)

Implement `ClauseHandler` to inspect asserted, learned, and deleted CDCL(T)
clauses, and `ModelHandler` to observe each improving model found by
`Optimize`:

```mojo
from apn_mojo import Integer
from z3_mojo import (
    ClauseHandler, IntVar, Model, ModelHandler, Not, OnClause, Optimize, Or, sat
)

struct ClauseStats(ClauseHandler):
    var clauses: Int

    def __init__(out self):
        self.clauses = 0

    def on_clause(mut self, proof_hint: Optional[Ast], deps: List[Int], literals: List[Ast]) raises:
        self.clauses += 1

struct BestTracker(ModelHandler):
    var target: Ast
    var best_seen: List[Integer]

    def __init__(out self, target: Ast):
        self.target = target
        self.best_seen = List[Integer]()

    def on_model(mut self, model: Model) raises:
        var ev = model.eval(self.target, model_completion=True)
        if ev:
            var iv = ev.value().as_integer()
            if iv:
                self.best_seen.append(iv.value())
```

Attach them directly to a `SimpleSolver` and `Optimize`:

```mojo
var s_cl = SimpleSolver(ctx)
var stats = ArcPointer(ClauseStats())
OnClause(s_cl, stats)
var p = bs[0]
var q = bs[1]
s_cl.add(Or(p, q), Or(Not(p), q), Or(p, Not(q)), Or(Not(p), Not(q)))
assert_equal(s_cl.check(), unsat)
assert_true(stats[].clauses > 0)

var opt = Optimize(ctx)
var x = IntVar("x", ctx)
opt.add(x >= 0, x <= 15)
_ = opt.maximize(x)
var tracker = ArcPointer(BestTracker(x))
opt.set_on_model(tracker)
assert_equal(opt.check(), sat)
assert_equal(tracker[].best_seen[len(tracker[].best_seen) - 1], Integer(15))
```

## 3. Dropping down to the low-level C API (`z3_mojo.c`)

When you want explicit AST reference counting (`Z3_mk_context_rc`), raw
handles, or one of Z3's raw-only C functions, import `z3_mojo.c`. Everything
lives on `c_api()[]` with exact 1-to-1 `Z3_*` names:

```mojo
from z3_mojo.c import c_api, c_bytes, to_string, null, Lbool

var api = c_api()
var cfg = api[].Z3_mk_config()
var ctx = api[].Z3_mk_context_rc(cfg)
api[].Z3_del_config(cfg)
api[].Z3_set_error_handler(ctx, null[NoneType]())

var int_sort = api[].Z3_mk_int_sort(ctx)
var int_sort_ast = api[].Z3_sort_to_ast(ctx, int_sort)
api[].Z3_inc_ref(ctx, int_sort_ast)

var name = c_bytes("k")
var k = api[].Z3_mk_const(ctx, api[].Z3_mk_string_symbol(ctx, name.unsafe_ptr()), int_sort)
api[].Z3_inc_ref(ctx, k)
var ten = api[].Z3_mk_int(ctx, 10, int_sort)
api[].Z3_inc_ref(ctx, ten)
var fml = api[].Z3_mk_gt(ctx, k, ten)
api[].Z3_inc_ref(ctx, fml)

var solver = api[].Z3_mk_solver(ctx)
api[].Z3_solver_inc_ref(ctx, solver)
api[].Z3_solver_assert(ctx, solver, fml)
assert_equal(api[].Z3_solver_check(ctx, solver), Lbool.TRUE)

var model = api[].Z3_solver_get_model(ctx, solver)
api[].Z3_model_inc_ref(ctx, model)
print("Low-level C API model:", to_string(api[].Z3_model_to_string(ctx, model)).strip())

api[].Z3_model_dec_ref(ctx, model)
api[].Z3_solver_dec_ref(ctx, solver)
api[].Z3_dec_ref(ctx, fml)
api[].Z3_dec_ref(ctx, ten)
api[].Z3_dec_ref(ctx, k)
api[].Z3_dec_ref(ctx, int_sort_ast)
api[].Z3_del_context(ctx)
```

Running `tutorial_05_extending_z3.mojo` prints:

```text
UserPropagator even-parity models over 3 bits: 4
OnClause captured clauses: 10
Optimize final callback value: 15
Low-level C API model: k -> 11
```

## Try it yourself

1. Extend `EvenParityEnumerator` to stop as soon as it finds a valid assignment
   (only call `cb.conflict(self.vars)` when `trues % 2 != 0`) and inspect
   `s.model()` when `s.check()` returns `sat`.
2. Add a `decide` hook to the propagator that forces `b0` to be tried `True`
   first via `cb.next_split(term, bit_index, Lbool.TRUE)`.
3. In `run_low_level_c_api`, add a second constraint `k < 15` using
   `Z3_mk_lt` (remembering `Z3_inc_ref` / `Z3_dec_ref`) and verify the model
   satisfies `10 < k < 15`.

## Where to go next

- Look up any Pythonic helper, trait, or class method in the
  [Ported Python Z3 API Reference](../reference/python-api.md).
- Look up any of the 817 `Z3_*` C functions in the
  [Low-Level C API Reference](../reference/c-api.md).
- Read the deep-dive guides on [Callbacks](../guides/callbacks.md) and the
  [Low-level C API](../guides/c-api.md).
