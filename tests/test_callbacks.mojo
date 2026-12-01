from std.memory import ArcPointer
from std.testing import TestSuite, assert_equal, assert_false, assert_true
from apn_mojo import Integer
from z3_mojo import (
    sat,
    unsat,
    Ast,
    BitVec,
    BitVecSort,
    BitVecVal,
    BoolSort,
    BoolVal,
    BoolVar,
    Bools,
    ClauseHandler,
    Context,
    Eq,
    ForAll,
    Function,
    IntSort,
    IntVal,
    IntVar,
    Lbool,
    Model,
    ModelHandler,
    Ne,
    Not,
    OnClause,
    Optimize,
    Or,
    PropagateFunction,
    SimpleSolver,
    Solver,
    SolverCallback,
    UserPropagator,
)


# ---------------------------------------------------------------------------
# 1. User Propagator: fixed + push/pop + conflict (forbid p == True && q == True)
# ---------------------------------------------------------------------------


struct ForbidBothTrueProp(UserPropagator):
    var fixed_stack: List[Ast]
    var fixed_vals: List[Bool]
    var trail_limits: List[Int]
    var push_count: Int
    var pop_count: Int
    var conflict_count: Int

    def __init__(out self):
        self.fixed_stack = List[Ast]()
        self.fixed_vals = List[Bool]()
        self.trail_limits = List[Int]()
        self.push_count = 0
        self.pop_count = 0
        self.conflict_count = 0

    def push(mut self) raises:
        self.push_count += 1
        self.trail_limits.append(len(self.fixed_stack))

    def pop(mut self, num_scopes: Int) raises:
        self.pop_count += num_scopes
        var target_idx = len(self.trail_limits) - num_scopes
        if target_idx < 0:
            target_idx = 0
        var new_len = self.trail_limits[target_idx]
        while len(self.trail_limits) > target_idx:
            _ = self.trail_limits.pop()
        while len(self.fixed_stack) > new_len:
            _ = self.fixed_stack.pop()
            _ = self.fixed_vals.pop()

    def fixed(mut self, cb: SolverCallback, term: Ast, value: Ast) raises:
        var v = value.is_true()
        self.fixed_stack.append(term)
        self.fixed_vals.append(v)
        # Count how many registered Boolean vars are currently fixed to True.
        var trues = List[Ast]()
        for i in range(len(self.fixed_stack)):
            if self.fixed_vals[i]:
                trues.append(self.fixed_stack[i])
        if len(trues) >= 2:
            self.conflict_count += 1
            _ = cb.conflict(trues)


def test_user_propagator_fixed_and_conflict() raises:
    var ctx = Context()
    var s = SimpleSolver(ctx)
    var prop = ArcPointer(ForbidBothTrueProp())
    s.set_propagator(prop, fixed=True)

    var p = BoolVar("p", ctx)
    var q = BoolVar("q", ctx)
    s.propagate_register(p)
    s.propagate_register(q)

    # At least one of p, q must be true, and our propagator forbids both true.
    s.add(Or(p, q))
    assert_equal(s.check(), sat)
    var m = s.model()
    var pv = m[p].value().is_true()
    var qv = m[q].value().is_true()
    assert_true(pv != qv)

    # Now force both true -> propagator must reject with conflict -> unsat!
    s.push()
    s.add(p, q)
    assert_equal(s.check(), unsat)
    assert_true(prop[].conflict_count >= 1)
    assert_true(prop[].push_count >= 1)
    s.pop()


# ---------------------------------------------------------------------------
# 2. User Propagator: cb.propagate(conseq, deps)
# ---------------------------------------------------------------------------


struct ImplyProp(UserPropagator):
    var trigger: Ast
    var implied: Ast
    var propagated: Int

    def __init__(out self, trigger: Ast, implied: Ast):
        self.trigger = trigger
        self.implied = implied
        self.propagated = 0

    def fixed(mut self, cb: SolverCallback, term: Ast, value: Ast) raises:
        if term == self.trigger and value.is_true():
            self.propagated += 1
            _ = cb.propagate(self.implied, [term])


def test_user_propagator_propagate_consequence() raises:
    var ctx = Context()
    var s = SimpleSolver(ctx)
    var p = BoolVar("p_imp", ctx)
    var q = BoolVar("q_imp", ctx)
    var prop = ArcPointer(ImplyProp(p, q))
    s.set_propagator(prop, fixed=True)
    s.propagate_register(p)
    s.propagate_register(q)

    # Assert p and Not(q): Z3 doesn't know p => q, our propagator deduces q -> unsat!
    s.push()
    s.add(p, Not(q))
    assert_equal(s.check(), unsat)
    assert_true(prop[].propagated >= 1)
    s.pop()

    # Assert p alone: propagator forces q to True in the model.
    s.add(p)
    assert_equal(s.check(), sat)
    var m = s.model()
    assert_true(m[q].value().is_true())


# ---------------------------------------------------------------------------
# 3. User Propagator: final callback enumerating all models via conflict
# ---------------------------------------------------------------------------


struct AllModelsProp(UserPropagator):
    var vars: List[Ast]
    var current: List[Ast]
    var limits: List[Int]
    var models_seen: Int

    def __init__(out self, var vars: List[Ast]):
        self.vars = vars^
        self.current = List[Ast]()
        self.limits = List[Int]()
        self.models_seen = 0

    def push(mut self) raises:
        self.limits.append(len(self.current))

    def pop(mut self, num_scopes: Int) raises:
        var idx = len(self.limits) - num_scopes
        if idx < 0:
            idx = 0
        var n = self.limits[idx]
        while len(self.limits) > idx:
            _ = self.limits.pop()
        while len(self.current) > n:
            _ = self.current.pop()

    def fixed(mut self, cb: SolverCallback, term: Ast, value: Ast) raises:
        self.current.append(term)

    def final(mut self, cb: SolverCallback) raises:
        self.models_seen += 1
        _ = cb.conflict(self.current)


def test_user_propagator_final_model_enumeration() raises:
    var ctx = Context()
    var s = SimpleSolver(ctx)
    var xs = Bools("a b", ctx)
    var a = xs[0]
    var b = xs[1]
    var prop = ArcPointer(AllModelsProp([a, b]))
    s.set_propagator(prop, fixed=True, final=True)
    s.propagate_register(a)
    s.propagate_register(b)

    # (a | b) has exactly 3 satisfying Boolean assignments: (T,F), (F,T), (T,T).
    s.add(Or(a, b))
    assert_equal(s.check(), unsat)
    assert_equal(prop[].models_seen, 3)


# ---------------------------------------------------------------------------
# 4. User Propagator: eq, diseq, created (PropagateFunction), decide, on_binding
# ---------------------------------------------------------------------------


struct FullHooksProp(UserPropagator):
    var eq_count: Int
    var diseq_count: Int
    var created_count: Int
    var decide_count: Int
    var binding_count: Int
    var block_bindings: Bool
    var force_true_on_decide: Bool

    def __init__(out self, block_bindings: Bool = False, force_true_on_decide: Bool = False):
        self.eq_count = 0
        self.diseq_count = 0
        self.created_count = 0
        self.decide_count = 0
        self.binding_count = 0
        self.block_bindings = block_bindings
        self.force_true_on_decide = force_true_on_decide

    def eq(mut self, cb: SolverCallback, lhs: Ast, rhs: Ast) raises:
        self.eq_count += 1

    def diseq(mut self, cb: SolverCallback, lhs: Ast, rhs: Ast) raises:
        self.diseq_count += 1

    def created(mut self, cb: SolverCallback, term: Ast) raises:
        self.created_count += 1
        cb.add(term)

    def decide(mut self, cb: SolverCallback, term: Ast, bit_index: Int, phase: Bool) raises:
        self.decide_count += 1
        if self.force_true_on_decide:
            _ = cb.next_split(term, bit_index, Lbool.TRUE)

    def on_binding(mut self, cb: SolverCallback, quantifier: Ast, instance: Ast) raises -> Bool:
        self.binding_count += 1
        return not self.block_bindings


def test_user_propagator_eq_diseq_created_decide_binding() raises:
    var ctx = Context()

    # eq + diseq + created + decide
    var s = SimpleSolver(ctx)
    var prop = ArcPointer(FullHooksProp(block_bindings=False, force_true_on_decide=True))
    s.set_propagator(prop, fixed=True, eq=True, diseq=True, created=True, decide=True)

    var x = BitVec("x_eq", 4, ctx)
    var y = BitVec("y_eq", 4, ctx)
    var z = BitVec("z_eq", 4, ctx)
    s.propagate_register(x)
    s.propagate_register(y)
    s.propagate_register(z)

    var pf = PropagateFunction("tracked_pred", IntSort(ctx), BoolSort(ctx))
    var t1 = pf(IntVal(1, ctx))
    var p = BoolVar("p_dec", ctx)
    s.propagate_register(p)

    s.add(Eq(x, y), Ne(x, z), Or(t1, p))
    assert_equal(s.check(), sat)
    assert_true(prop[].eq_count >= 1)
    assert_true(prop[].diseq_count >= 1)
    assert_true(prop[].created_count >= 1)
    assert_true(prop[].decide_count >= 1)

    # on_binding blocking quantifier instantiation
    var sq = SimpleSolver(ctx)
    var prop_q = ArcPointer(FullHooksProp(block_bindings=True))
    sq.set_propagator(prop_q, on_binding=True)
    var f = Function("f_bind", IntSort(ctx), BoolSort(ctx))
    var iv = IntVar("iv", ctx)
    # Without blocking, ForAll(iv, f(iv)) & Not(f(0)) is unsat; blocking binding prevents instantiation.
    sq.add(ForAll(iv, f(iv)), Not(f(IntVal(0, ctx))))
    var res = sq.check()
    assert_true(prop_q[].binding_count >= 1)
    assert_false(res.is_unsat())


# ---------------------------------------------------------------------------
# 5. User Propagator with default Solver (tests fresh_eh if Z3 spawns sub-solver)
# ---------------------------------------------------------------------------


def test_user_propagator_with_default_solver() raises:
    var ctx = Context()
    var s = Solver(ctx)
    var prop = ArcPointer(ForbidBothTrueProp())
    s.set_propagator(prop, fixed=True)
    var p = BoolVar("p_def", ctx)
    var q = BoolVar("q_def", ctx)
    s.propagate_register(p)
    s.propagate_register(q)
    s.add(p, q)
    assert_equal(s.check(), unsat)
    assert_true(prop[].conflict_count >= 1)


# ---------------------------------------------------------------------------
# 6. Callback Error Propagation (no unwinding across C!)
# ---------------------------------------------------------------------------


struct FailingProp(UserPropagator):
    def __init__(out self):
        pass

    def fixed(mut self, cb: SolverCallback, term: Ast, value: Ast) raises:
        raise Error("boom from fixed callback")


def test_user_propagator_error_propagation() raises:
    var ctx = Context()
    var s = SimpleSolver(ctx)
    var prop = ArcPointer(FailingProp())
    s.set_propagator(prop, fixed=True)
    var p = BoolVar("p_err", ctx)
    s.propagate_register(p)
    s.add(p)

    var caught = False
    var msg = String()
    try:
        _ = s.check()
    except e:
        caught = True
        msg = String(e)
    assert_true(caught)
    assert_true("boom from fixed callback" in msg)


# ---------------------------------------------------------------------------
# 7. OnClause callback + error propagation
# ---------------------------------------------------------------------------


struct ClauseRecorder(ClauseHandler):
    var count: Int
    var total_literals: Int
    var saved_literals: List[Ast]
    var fail_on_first: Bool

    def __init__(out self, fail_on_first: Bool = False):
        self.count = 0
        self.total_literals = 0
        self.saved_literals = List[Ast]()
        self.fail_on_first = fail_on_first

    def on_clause(mut self, proof_hint: Optional[Ast], deps: List[Int], literals: List[Ast]) raises:
        self.count += 1
        self.total_literals += len(literals)
        if len(literals) > 0 and len(self.saved_literals) < 4:
            self.saved_literals.append(literals[0])
        if self.fail_on_first:
            raise Error("boom from on_clause")


def test_on_clause_callback() raises:
    var ctx = Context()
    var s = SimpleSolver(ctx)
    var rec = ArcPointer(ClauseRecorder())
    OnClause(s, rec)

    var p = BoolVar("c_p", ctx)
    var q = BoolVar("c_q", ctx)
    var r = BoolVar("c_r", ctx)
    # Contradictory 2-SAT clauses forcing resolution / learned clauses.
    s.add(Or(p, q), Or(Not(p), q), Or(p, Not(q)), Or(Not(p), Not(q)), Or(r, p))
    assert_equal(s.check(), unsat)
    assert_true(rec[].count > 0)
    assert_true(rec[].total_literals > 0)
    # Verify saved ASTs from callback remain valid after check() returns!
    assert_true(len(rec[].saved_literals) > 0)
    assert_true(rec[].saved_literals[0].to_string().byte_length() > 0)

    # Error propagation from OnClause
    var s2 = SimpleSolver(ctx)
    var failing = ArcPointer(ClauseRecorder(fail_on_first=True))
    s2.on_clause(failing)
    s2.add(Or(p, q), Or(Not(p), q), Or(p, Not(q)), Or(Not(p), Not(q)))
    var caught = False
    var msg = String()
    try:
        _ = s2.check()
    except e:
        caught = True
        msg = String(e)
    assert_true(caught)
    assert_true("boom from on_clause" in msg)


# ---------------------------------------------------------------------------
# 8. Optimize.set_on_model callback + error propagation
# ---------------------------------------------------------------------------


struct ModelRecorder(ModelHandler):
    var target: Ast
    var seen_values: List[Integer]
    var fail_on_first: Bool

    def __init__(out self, target: Ast, fail_on_first: Bool = False):
        self.target = target
        self.seen_values = List[Integer]()
        self.fail_on_first = fail_on_first

    def on_model(mut self, model: Model) raises:
        var ev = model.eval(self.target, model_completion=True)
        if ev:
            var iv = ev.value().as_integer()
            if iv:
                self.seen_values.append(iv.value())
        if self.fail_on_first:
            raise Error("boom from optimize on_model")


def test_optimize_set_on_model() raises:
    var ctx = Context()
    var opt = Optimize(ctx)
    var x = IntVar("ox", ctx)
    var y = IntVar("oy", ctx)
    var obj = x + 2 * y
    opt.add(x >= 0, x <= 10, y >= 0, y <= 10, x + y <= 12)
    _ = opt.maximize(obj)

    var rec = ArcPointer(ModelRecorder(obj))
    opt.set_on_model(rec)
    assert_equal(opt.check(), sat)
    assert_true(len(rec[].seen_values) >= 1)
    # Final optimal value of x + 2*y with x+y <= 12, y <= 10 is x=2, y=10 -> 22.
    var m = opt.model()
    assert_equal(m.eval(obj).value().as_integer().value(), Integer(22))
    assert_equal(rec[].seen_values[len(rec[].seen_values) - 1], Integer(22))

    # Error propagation from Optimize.set_on_model
    var opt2 = Optimize(ctx)
    opt2.add(x >= 0, x <= 5)
    _ = opt2.maximize(x)
    var failing = ArcPointer(ModelRecorder(x, fail_on_first=True))
    opt2.set_on_model(failing)
    var caught = False
    var msg = String()
    try:
        _ = opt2.check()
    except e:
        caught = True
        msg = String(e)
    assert_true(caught)
    assert_true("boom from optimize on_model" in msg)


def main() raises:
    TestSuite.discover_tests[__functions_in_module()]().run()
