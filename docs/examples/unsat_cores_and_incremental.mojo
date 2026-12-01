"""Incremental push/pop solving and tracked unsat-core minimization."""

from std.testing import assert_true, assert_equal
from z3_mojo import Context, Solver


def main() raises:
    var ctx = Context()

    # Use `Solver.for_logic("QF_NRA")` (not `from_tactic`) when requesting unsat cores.
    var s = Solver.for_logic(ctx, "QF_NRA")
    s.set_unsat_core(True)
    s.set_timeout_ms(2000)

    var x = ctx.mk_real_const("x")
    var y = ctx.mk_real_const("y")
    var p_gt = ctx.mk_bool_const("x_gt_2")
    var p_sq = ctx.mk_bool_const("x2_lt_4")
    var p_y = ctx.mk_bool_const("y_ge_0")

    s.assert_and_track(ctx.mk_gt(x, ctx.mk_real(2)), p_gt)
    s.assert_and_track(ctx.mk_lt(ctx.mk_mul(x, x), ctx.mk_real(4)), p_sq)
    s.assert_and_track(ctx.mk_ge(y, ctx.mk_real(0)), p_y)  # irrelevant

    assert_true(s.check().is_unsat())
    var core = s.get_unsat_core()
    assert_equal(len(core), 2)
    print("Minimal unsat core:", core[0], core[1])

    # Incremental push / pop on a fresh solver.
    var inc = Solver.for_logic(ctx, "QF_NRA")
    inc.assert_formula(ctx.mk_gt(x, ctx.mk_real(0)))
    assert_true(inc.check().is_sat())
    inc.push()
    inc.assert_formula(ctx.mk_lt(x, ctx.mk_real(0)))
    assert_true(inc.check().is_unsat())
    inc.pop()
    assert_true(inc.check().is_sat())
    print("Incremental push/pop: OK")
