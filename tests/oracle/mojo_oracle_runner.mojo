"""Mojo side of the differential oracle test comparing `z3_mojo` vs official Python `z3-solver`."""

from apn_mojo import Integer, Rational
from z3_mojo import Context, Solver, Optimize, RcfNum


def main() raises:
    var ctx = Context()

    # 1. Exact version major.minor.patch prefix
    var ver = ctx.version().split(" ")[0]
    print("version=" + String(ver))

    # 2. QF_NRA (Arthan1C 3-var UNSAT)
    var s1 = Solver.from_tactic(ctx, "qfnra-nlsat")
    var S = ctx.mk_real_const("S")
    var C = ctx.mk_real_const("C")
    var SI = ctx.mk_real_const("SI")
    var one = ctx.mk_real(1)
    var two = ctx.mk_real(2)
    var four = ctx.mk_real(4)
    s1.assert_formula(ctx.mk_ge(S, ctx.mk_real(Rational(Integer(217), Integer(100)))))
    s1.assert_formula(ctx.mk_eq(ctx.mk_add(ctx.mk_mul(SI, SI), ctx.mk_mul(C, C)), one))
    var t1 = ctx.mk_add([one, S, ctx.mk_mul(S, S), SI])
    var t2 = ctx.mk_add([ctx.mk_mul(ctx.mk_add(one, S), ctx.mk_sub(two, SI)), two, ctx.mk_mul(four, S), ctx.mk_mul(two, C)])
    var t3 = ctx.mk_add([one, ctx.mk_mul(two, S), C])
    s1.assert_formula(ctx.mk_ge(ctx.mk_sub(ctx.mk_mul(t1, t2), ctx.mk_mul([two, ctx.mk_add(one, S), t3, t3])), ctx.mk_real(0)))
    print("arthan1c=" + String(s1.check()))

    # 3. Quantified NRA (X2-exp2 UNSAT)
    var s2 = Solver(ctx)
    var X = ctx.mk_real_const("X")
    var Y = ctx.mk_real_const("Y")
    var half = ctx.mk_real(Rational(Integer(1), Integer(2)))
    var poly = ctx.mk_add([ctx.mk_real(1), X, ctx.mk_mul([half, X, X])])
    s2.assert_formula(ctx.mk_forall([X], ctx.mk_or(ctx.mk_le(X, ctx.mk_real(0)), ctx.mk_le(poly, ctx.mk_mul(Y, X)))))
    print("x2_exp2=" + String(s2.check()))

    # 4. Optimize (maximize 3x + 2y s.t. x,y >= 0, x+y <= 10, 2x+y <= 14)
    var opt = Optimize.create(ctx)
    var ox = ctx.mk_int_const("ox")
    var oy = ctx.mk_int_const("oy")
    opt.assert_formula(ctx.mk_ge(ox, ctx.mk_int(0)))
    opt.assert_formula(ctx.mk_ge(oy, ctx.mk_int(0)))
    opt.assert_formula(ctx.mk_le(ctx.mk_add(ox, oy), ctx.mk_int(10)))
    opt.assert_formula(ctx.mk_le(ctx.mk_add(ctx.mk_mul(ctx.mk_int(2), ox), oy), ctx.mk_int(14)))
    var oh = opt.maximize(ctx.mk_add(ctx.mk_mul(ctx.mk_int(3), ox), ctx.mk_mul(ctx.mk_int(2), oy)))
    print("opt_status=" + String(opt.check()))
    print("opt_val=" + String(opt.get_upper(oh).as_integer().value()))

    # 5. Unsat core size
    var s3 = Solver.for_logic(ctx, "QF_NRA")
    s3.set_unsat_core(True)
    var ux = ctx.mk_real_const("ux")
    var uy = ctx.mk_real_const("uy")
    s3.assert_and_track(ctx.mk_gt(ux, ctx.mk_real(2)), ctx.mk_bool_const("p1"))
    s3.assert_and_track(ctx.mk_lt(ctx.mk_mul(ux, ux), ctx.mk_real(4)), ctx.mk_bool_const("p2"))
    s3.assert_and_track(ctx.mk_ge(uy, ctx.mk_real(0)), ctx.mk_bool_const("p3"))
    print("core_status=" + String(s3.check()))
    print("core_len=" + String(len(s3.get_unsat_core())))
