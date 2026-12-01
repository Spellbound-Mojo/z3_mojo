"""Nonlinear real arithmetic (QF_NRA via qfnra-nlsat), exact Rational models, and quantified NRA."""

from std.testing import assert_true, assert_equal
from apn_mojo import Integer, Rational
from z3_mojo import Context, Solver


def main() raises:
    var ctx = Context()

    # 1. Exact arbitrary-precision Rational round-trip in QF_NRA.
    var s = Solver.from_tactic(ctx, "qfnra-nlsat")
    s.set_timeout_ms(2000)
    var x = ctx.mk_real_const("x")
    var y = ctx.mk_real_const("y")
    var target = Rational(Integer("355"), Integer("113"))
    s.assert_formula(ctx.mk_eq(x, ctx.mk_real(target)))
    s.assert_formula(ctx.mk_eq(y, ctx.mk_mul(x, x)))
    assert_true(s.check().is_sat())
    var m = s.get_model()
    assert_true(Bool(m))
    var xv = m.value().get_rational(x).value()
    var yv = m.value().get_rational(y).value()
    assert_equal(xv, target)
    assert_equal(yv, target * target)
    print("QF_NRA exact model: x =", xv, ", y = x^2 =", yv)

    # 2. Quantified NRA: there is no Y such that forall X > 0, 1 + X + X^2/2 <= Y * X.
    var sq = Solver(ctx)
    sq.set_timeout_ms(2000)
    var X = ctx.mk_real_const("X")
    var Y = ctx.mk_real_const("Y")
    var half = ctx.mk_real(Rational(Integer(1), Integer(2)))
    var poly = ctx.mk_add([ctx.mk_real(1), X, ctx.mk_mul([half, X, X])])
    var body = ctx.mk_or(ctx.mk_le(X, ctx.mk_real(0)), ctx.mk_le(poly, ctx.mk_mul(Y, X)))
    sq.assert_formula(ctx.mk_forall([X], body))
    var qres = sq.check()
    assert_true(qres.is_unsat())
    print("Quantified NRA result:", qres)
