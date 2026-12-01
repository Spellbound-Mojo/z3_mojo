"""Tutorial Part 4: Quantifiers, Reachability (Fixedpoint), and Real Closed Fields (RcfNum)."""

from std.testing import assert_equal, assert_true
from apn_mojo import Integer
from z3_mojo import (
    sat,
    unsat,
    And,
    BoolSort,
    Context,
    Eq,
    Fixedpoint,
    ForAll,
    Function,
    If,
    Implies,
    IntSort,
    IntVal,
    IntVar,
    Lbool,
    MultiPattern,
    RcfNum,
    RecAddDefinition,
    RecFunction,
    Solver,
    prove,
)


def main() raises:
    var ctx = Context()

    # 1. Quantifiers with explicit trigger patterns and weights
    var f = Function("f", IntSort(ctx), IntSort(ctx))
    var x = IntVar("x", ctx)
    var y = IntVar("y", ctx)
    # Axiom: forall x. f(x) >= x, guided by pattern f(x)
    var ax = ForAll(
        [x],
        f(x) >= x,
        patterns=[MultiPattern([f(x)])],
        weight=1,
        qid="f_ge_id",
    )
    var s = Solver(ctx)
    s.add(ax, f(IntVal(10, ctx)) < 5)
    assert_equal(s.check(), unsat)
    print("Quantifier with MultiPattern: unsat (axiom triggered)")

    # 2. Recursive function definition + prove()
    var tri = RecFunction("tri", IntSort(ctx), IntSort(ctx))
    var n = IntVar("n", ctx)
    RecAddDefinition(tri, n, If(n <= 0, 0, n + tri(n - 1)))
    assert_equal(prove(Eq(tri(IntVal(4, ctx)), 10)), unsat)
    print("RecFunction prove(tri(4) == 10): proved (negation is unsat)")

    # 3. Model-based quantifier elimination via Model.project
    var sm = Solver(ctx)
    sm.add(y > x, y < x + 4, Eq(x, 10))
    assert_equal(sm.check(), sat)
    var proj = sm.model().project([y], And(y > x, y < x + 4))
    print("Model.project eliminating y:", proj)

    # 4. Fixedpoint / Spacer reachability on a small directed graph:
    #    edges: 0->1, 1->2, 2->3; query: is 3 reachable from 0?
    var fp = Fixedpoint(ctx)
    var edge = Function("edge", IntSort(ctx), IntSort(ctx), BoolSort(ctx))
    var reach = Function("reach", IntSort(ctx), IntSort(ctx), BoolSort(ctx))
    fp.register_relation(edge)
    fp.register_relation(reach)

    var u = IntVar("u", ctx)
    var v = IntVar("v", ctx)
    var w = IntVar("w", ctx)
    fp.add_rule(edge(IntVal(0, ctx), IntVal(1, ctx)), "e01")
    fp.add_rule(edge(IntVal(1, ctx), IntVal(2, ctx)), "e12")
    fp.add_rule(edge(IntVal(2, ctx), IntVal(3, ctx)), "e23")
    fp.add_rule(ForAll([u, v], Implies(edge(u, v), reach(u, v))), "base")
    fp.add_rule(
        ForAll([u, v, w], Implies(And(reach(u, v), edge(v, w)), reach(u, w))),
        "step",
    )
    assert_equal(fp.query(reach(IntVal(0, ctx), IntVal(3, ctx))), Lbool.TRUE)
    assert_equal(fp.query(reach(IntVal(3, ctx), IntVal(0, ctx))), Lbool.FALSE)
    print("Fixedpoint reach(0, 3): TRUE | reach(3, 0): FALSE")

    # 5. Exact Real Closed Fields (RcfNum): roots of x^2 - 2 = 0, pi, e, infinitesimals
    var coeffs: List[RcfNum] = [ctx.mk_rcf_int(-2), ctx.mk_rcf_int(0), ctx.mk_rcf_int(1)]
    var roots = RcfNum.mk_roots(ctx, coeffs)
    assert_equal(len(roots), 2)
    assert_true((roots[1] * roots[1]).eq(ctx.mk_rcf_int(2)))

    var pi = ctx.mk_rcf_pi()
    var e = ctx.mk_rcf_e()
    var eps = ctx.mk_rcf_infinitesimal()
    assert_true(e < pi)
    assert_true(pi < pi + eps)
    print("RcfNum sqrt(2) ~=", roots[1].to_decimal(10), "| e < pi < pi + eps: verified")
