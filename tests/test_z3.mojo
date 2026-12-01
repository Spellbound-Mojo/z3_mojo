"""Comprehensive unit tests for `z3_mojo` (QF_NRA / qfnra-nlsat, NRA, models, unsat cores, timeouts)."""

from std.testing import assert_true, assert_false, assert_equal, TestSuite
from std.time import perf_counter_ns
from apn_mojo import Integer, Rational
from z3_mojo import Context, Solver, Ast, CHECK_SAT, CHECK_UNSAT, CHECK_UNKNOWN


def test_version_and_rational_models() raises:
    var ctx = Context()
    var ver = ctx.version()
    assert_true(ver.byte_length() > 0)
    print("  [PASS] Z3 version:", ver)

    # Big-integer rational exact creation & model extraction!
    var s = Solver.for_logic(ctx, "QF_NRA")
    var x = ctx.mk_real_const("x")
    var big_r = Rational(Integer("123456789012345678901234567890"), Integer("9876543210987654321"))
    s.assert_formula(ctx.mk_eq(x, ctx.mk_real(big_r)))
    assert_true(s.check().is_sat())
    var m = s.get_model()
    assert_true(Bool(m))
    var got = m.value().get_rational(x)
    assert_true(Bool(got))
    assert_equal(got.value(), big_r)
    print("  [PASS] Exact big-integer apn_mojo.Rational round-trip")


def test_arthan1c_and_nlsat() raises:
    """Arthan1C 3-var nonlinear RCF (cvc5 12.5s UNKNOWN -> Z3 qfnra-nlsat <200ms UNSAT!)."""
    var ctx = Context()
    var s = Solver.from_tactic(ctx, "qfnra-nlsat")
    s.set_timeout_ms(3000)
    s.set_seed(0)
    var S = ctx.mk_real_const("S")
    var COSS = ctx.mk_real_const("COSS")
    var SINS = ctx.mk_real_const("SINS")
    var one = ctx.mk_real(1)
    var two = ctx.mk_real(2)
    var four = ctx.mk_real(4)

    s.assert_formula(ctx.mk_ge(S, ctx.mk_real(Rational(Integer(217), Integer(100)))))
    s.assert_formula(ctx.mk_eq(ctx.mk_add(ctx.mk_mul(SINS, SINS), ctx.mk_mul(COSS, COSS)), one))
    var t1 = ctx.mk_add([one, S, ctx.mk_mul(S, S), SINS])
    var t2 = ctx.mk_add([
        ctx.mk_mul(ctx.mk_add(one, S), ctx.mk_sub(two, SINS)),
        two,
        ctx.mk_mul(four, S),
        ctx.mk_mul(two, COSS),
    ])
    var t3 = ctx.mk_add([one, ctx.mk_mul(two, S), COSS])
    var lhs = ctx.mk_sub(ctx.mk_mul(t1, t2), ctx.mk_mul([two, ctx.mk_add(one, S), t3, t3]))
    s.assert_formula(ctx.mk_ge(lhs, ctx.mk_real(0)))

    var t0 = perf_counter_ns()
    var res = s.check()
    var ms = Float64(perf_counter_ns() - t0) / 1.0e6
    assert_true(res.is_unsat())
    print("  [PASS] Arthan1C 3-var UNSAT via qfnra-nlsat | ms:", Int(ms))


def test_quantified_nra_x2_exp2() raises:
    """Quantified NRA (`X2-exp2`): exists Y. forall X. (X <= 0 | 1 + X + X^2/2 <= Y*X) -> UNSAT!"""
    var ctx = Context()
    var s = Solver(ctx)
    s.set_timeout_ms(3000)
    s.set_seed(0)
    var X = ctx.mk_real_const("X")
    var Y = ctx.mk_real_const("Y")
    var half = ctx.mk_real(Rational(Integer(1), Integer(2)))
    var poly = ctx.mk_add([ctx.mk_real(1), X, ctx.mk_mul([half, X, X])])
    var body = ctx.mk_or(ctx.mk_le(X, ctx.mk_real(0)), ctx.mk_le(poly, ctx.mk_mul(Y, X)))
    s.assert_formula(ctx.mk_forall([X], body))
    var t0 = perf_counter_ns()
    var res = s.check()
    var ms = Float64(perf_counter_ns() - t0) / 1.0e6
    assert_true(res.is_unsat())
    print("  [PASS] X2-exp2 quantified NRA UNSAT | ms:", Int(ms))


def test_unsat_core_and_incremental_push_pop() raises:
    var ctx = Context()
    var s = Solver.for_logic(ctx, "QF_NRA")
    s.set_timeout_ms(2000)
    s.set_seed(0)
    s.set_unsat_core(True)
    var x = ctx.mk_real_const("x")
    var y = ctx.mk_real_const("y")
    var p1 = ctx.mk_bool_const("p1")
    var p2 = ctx.mk_bool_const("p2")
    var p3 = ctx.mk_bool_const("p3")
    s.assert_and_track(ctx.mk_gt(x, ctx.mk_real(2)), p1)
    s.assert_and_track(ctx.mk_lt(ctx.mk_mul(x, x), ctx.mk_real(4)), p2)
    s.assert_and_track(ctx.mk_ge(y, ctx.mk_real(0)), p3)  # irrelevant!
    assert_true(s.check().is_unsat())
    var core = s.get_unsat_core()
    assert_equal(len(core), 2)
    var has_p3 = False
    for i in range(len(core)):
        if core[i] == p3:
            has_p3 = True
    assert_false(has_p3)

    # Incremental push/pop check!
    var s2 = Solver.for_logic(ctx, "QF_NRA")
    s2.assert_formula(ctx.mk_gt(x, ctx.mk_real(0)))
    assert_true(s2.check().is_sat())
    s2.push()
    s2.assert_formula(ctx.mk_lt(x, ctx.mk_real(0)))
    assert_true(s2.check().is_unsat())
    s2.pop()
    assert_true(s2.check().is_sat())
    print("  [PASS] Unsat core minimization + incremental push/pop")


def test_millisecond_timeout_precision() raises:
    """Verify Z3 honors millisecond timeout cleanly without hanging."""
    var ctx = Context()
    var s = Solver.from_tactic(ctx, "qfnra-nlsat")
    s.set_timeout_ms(200)
    var a = ctx.mk_real_const("a")
    var b = ctx.mk_real_const("b")
    var c = ctx.mk_real_const("c")
    var d = ctx.mk_real_const("d")
    var z = ctx.mk_real(0)
    s.assert_formula(ctx.mk_gt(a, z))
    s.assert_formula(ctx.mk_gt(b, z))
    s.assert_formula(ctx.mk_gt(c, z))
    s.assert_formula(ctx.mk_gt(d, z))
    var s1 = ctx.mk_add([a, b, c, d])
    var s2 = ctx.mk_add([ctx.mk_mul(a, a), ctx.mk_mul(b, b), ctx.mk_mul(c, c), ctx.mk_mul(d, d)])
    var s3 = ctx.mk_add([
        ctx.mk_mul([a, a, a]), ctx.mk_mul([b, b, b]),
        ctx.mk_mul([c, c, c]), ctx.mk_mul([d, d, d]),
    ])
    s.assert_formula(ctx.mk_lt(ctx.mk_mul(s3, s1), ctx.mk_mul(s2, s2)))
    var t0 = perf_counter_ns()
    var res = s.check()
    var ms = Float64(perf_counter_ns() - t0) / 1.0e6
    assert_true(res.is_unknown() or res.is_unsat())
    assert_true(ms < 1500.0)
    print("  [PASS] Timeout responsiveness | ms:", Int(ms))


def main() raises:
    TestSuite.discover_tests[__functions_in_module()]().run()
