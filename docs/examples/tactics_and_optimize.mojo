"""Composing custom Z3 Tactics with Params and solving linear optimization with Optimize."""

from std.testing import assert_true, assert_equal
from apn_mojo import Integer
from z3_mojo import Context, Params, Tactic, Optimize


def main() raises:
    var ctx = Context()

    # 1. Compose a custom bounded-conflict nonlinear tactic pipeline.
    var p = Params.create(ctx)
    p.set_uint("max_conflicts", 10)
    p.set_bool("factor", True)
    var tac = Tactic.create(ctx, "simplify").and_then(
        Tactic.create(ctx, "qfnra-nlsat").with_params(p)
    )
    var s = tac.to_solver()
    var r = ctx.mk_real_const("r")
    s.assert_formula(ctx.mk_lt(ctx.mk_add(ctx.mk_mul(r, r), ctx.mk_real(1)), ctx.mk_real(0)))
    assert_true(s.check().is_unsat())
    print("Custom tactic solver: unsat")

    # 2. Maximize 3x + 2y subject to x, y >= 0, x + y <= 10, 2x + y <= 14.
    var opt = Optimize.create(ctx)
    var x = ctx.mk_int_const("x")
    var y = ctx.mk_int_const("y")
    opt.assert_formula(ctx.mk_ge(x, ctx.mk_int(0)))
    opt.assert_formula(ctx.mk_ge(y, ctx.mk_int(0)))
    opt.assert_formula(ctx.mk_le(ctx.mk_add(x, y), ctx.mk_int(10)))
    opt.assert_formula(ctx.mk_le(ctx.mk_add(ctx.mk_mul(ctx.mk_int(2), x), y), ctx.mk_int(14)))
    var obj = opt.maximize(ctx.mk_add(ctx.mk_mul(ctx.mk_int(3), x), ctx.mk_mul(ctx.mk_int(2), y)))
    assert_true(opt.check().is_sat())
    var best = opt.get_upper(obj).as_integer().value()
    assert_equal(best, Integer(24))
    var m = opt.get_model()
    print("Optimal 3x + 2y =", best, "at x =", m.value().get_integer(x).value(), ", y =", m.value().get_integer(y).value())
