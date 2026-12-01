"""User propagator, OnClause, and Optimize.set_on_model callback example."""

from std.memory import ArcPointer
from std.testing import assert_equal, assert_true
from apn_mojo import Integer
from z3_mojo import (
    sat,
    unsat,
    Ast,
    BoolVar,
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


struct AtMostOneTrue(UserPropagator):
    var fixed_vars: List[Ast]
    var fixed_vals: List[Bool]
    var limits: List[Int]

    def __init__(out self):
        self.fixed_vars = List[Ast]()
        self.fixed_vals = List[Bool]()
        self.limits = List[Int]()

    def push(mut self) raises:
        self.limits.append(len(self.fixed_vars))

    def pop(mut self, num_scopes: Int) raises:
        var idx = len(self.limits) - num_scopes
        if idx < 0:
            idx = 0
        var n = self.limits[idx]
        while len(self.limits) > idx:
            _ = self.limits.pop()
        while len(self.fixed_vars) > n:
            _ = self.fixed_vars.pop()
            _ = self.fixed_vals.pop()

    def fixed(mut self, cb: SolverCallback, term: Ast, value: Ast) raises:
        self.fixed_vars.append(term)
        self.fixed_vals.append(value.is_true())
        var trues = List[Ast]()
        for i in range(len(self.fixed_vars)):
            if self.fixed_vals[i]:
                trues.append(self.fixed_vars[i])
        if len(trues) >= 2:
            _ = cb.conflict(trues)


struct ClauseCounter(ClauseHandler):
    var count: Int

    def __init__(out self):
        self.count = 0

    def on_clause(mut self, proof_hint: Optional[Ast], deps: List[Int], literals: List[Ast]) raises:
        self.count += 1


struct OptProgress(ModelHandler):
    var obj: Ast
    var values: List[Integer]

    def __init__(out self, obj: Ast):
        self.obj = obj
        self.values = List[Integer]()

    def on_model(mut self, model: Model) raises:
        var ev = model.eval(self.obj, model_completion=True)
        if ev:
            var iv = ev.value().as_integer()
            if iv:
                self.values.append(iv.value())


def main() raises:
    var ctx = Context()

    # 1. UserPropagator enforcing at-most-one-true over (p, q).
    var s = SimpleSolver(ctx)
    var prop = ArcPointer(AtMostOneTrue())
    s.set_propagator(prop, fixed=True)
    var p = BoolVar("p", ctx)
    var q = BoolVar("q", ctx)
    s.propagate_register(p)
    s.propagate_register(q)
    s.add(p, q)
    assert_equal(s.check(), unsat)
    print("UserPropagator conflict check:", unsat)

    # 2. OnClause listener on a contradictory 2-SAT instance.
    var s_cl = SimpleSolver(ctx)
    var counter = ArcPointer(ClauseCounter())
    OnClause(s_cl, counter)
    s_cl.add(Or(p, q), Or(Not(p), q), Or(p, Not(q)), Or(Not(p), Not(q)))
    assert_equal(s_cl.check(), unsat)
    assert_true(counter[].count > 0)
    print("OnClause recorded clauses:", counter[].count)

    # 3. Optimize.set_on_model tracking improving objective values.
    var opt = Optimize(ctx)
    var x = IntVar("x", ctx)
    var y = IntVar("y", ctx)
    var obj = x + 2 * y
    opt.add(x >= 0, x <= 10, y >= 0, y <= 10, x + y <= 12)
    _ = opt.maximize(obj)
    var prog = ArcPointer(OptProgress(obj))
    opt.set_on_model(prog)
    assert_equal(opt.check(), sat)
    assert_true(len(prog[].values) >= 1)
    assert_equal(prog[].values[len(prog[].values) - 1], Integer(22))
    print("Optimize final model value:", prog[].values[len(prog[].values) - 1])
