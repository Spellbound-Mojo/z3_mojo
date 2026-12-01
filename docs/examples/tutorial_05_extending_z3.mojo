"""Tutorial Part 5: Extending Z3 — UserPropagator, Callbacks, and Low-Level C API (z3_mojo.c)."""

from std.memory import ArcPointer
from std.testing import assert_equal, assert_true
from apn_mojo import Integer
from z3_mojo import (
    sat,
    unsat,
    Ast,
    Bools,
    ClauseHandler,
    Context,
    IntVar,
    Model,
    ModelHandler,
    Not,
    OnClause,
    Optimize,
    Or,
    SimpleSolver,
    SolverCallback,
    UserPropagator,
)
from z3_mojo.c import c_api, c_bytes, to_string, null, Lbool


# Custom propagator: enforce that an even number of registered Booleans are True,
# and count every valid assignment during final().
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
        # Block this assignment so Z3 keeps searching for all solutions.
        _ = cb.conflict(self.vars)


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


def run_low_level_c_api() raises:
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


def main() raises:
    var ctx = Context()

    # 1. UserPropagator enumerating all even-parity assignments over 3 Booleans (4 total).
    var s = SimpleSolver(ctx)
    var prop = ArcPointer(EvenParityEnumerator())
    s.set_propagator(prop, fixed=True, final=True)
    var bs = Bools("b0 b1 b2", ctx)
    for i in range(3):
        s.propagate_register(bs[i])
    assert_equal(s.check(), unsat)
    assert_equal(prop[].valid_models, 4)
    print("UserPropagator even-parity models over 3 bits:", prop[].valid_models)

    # 2. OnClause listener
    var s_cl = SimpleSolver(ctx)
    var stats = ArcPointer(ClauseStats())
    OnClause(s_cl, stats)
    var p = bs[0]
    var q = bs[1]
    s_cl.add(Or(p, q), Or(Not(p), q), Or(p, Not(q)), Or(Not(p), Not(q)))
    assert_equal(s_cl.check(), unsat)
    assert_true(stats[].clauses > 0)
    print("OnClause captured clauses:", stats[].clauses)

    # 3. Optimize.set_on_model
    var opt = Optimize(ctx)
    var x = IntVar("x", ctx)
    opt.add(x >= 0, x <= 15)
    _ = opt.maximize(x)
    var tracker = ArcPointer(BestTracker(x))
    opt.set_on_model(tracker)
    assert_equal(opt.check(), sat)
    assert_equal(tracker[].best_seen[len(tracker[].best_seen) - 1], Integer(15))
    print("Optimize final callback value:", tracker[].best_seen[len(tracker[].best_seen) - 1])

    # 4. Dropping down to z3_mojo.c
    run_low_level_c_api()
