"""Native Real Closed Fields (RcfNum), IEEE-754 Floating-Point, Strings/Regex, and Tuples."""

from std.testing import assert_true, assert_equal
from apn_mojo import Integer, Rational
from z3_mojo import Context, Solver, Ast, RcfNum


def main() raises:
    var ctx = Context()

    # 1. Native Real Closed Field: exact algebraic roots of x^2 - 2 = 0 and e < pi < 22/7.
    var pi = ctx.mk_rcf_pi()
    var e = ctx.mk_rcf_e()
    var approx = ctx.mk_rcf_rational(Rational(Integer(22), Integer(7)))
    assert_true(e.lt(pi) and pi.lt(approx))

    var coeffs = List[RcfNum]()
    coeffs.append(ctx.mk_rcf_int(-2))
    coeffs.append(ctx.mk_rcf_int(0))
    coeffs.append(ctx.mk_rcf_int(1))
    var roots = RcfNum.mk_roots(ctx, coeffs)
    assert_equal(len(roots), 2)
    assert_true(roots[1].mul(roots[1]).eq(ctx.mk_rcf_int(2)))
    print("sqrt(2) ~= ", roots[1].to_decimal(12))

    # 2. IEEE-754 double arithmetic: 0.5 + 0.25 == 0.75 exactly.
    var f64 = ctx.mk_fpa_sort_64()
    var rm = ctx.mk_fpa_rne()
    var s_fp = Solver(ctx)
    s_fp.assert_formula(
        ctx.mk_not(
            ctx.mk_fpa_eq(
                ctx.mk_fpa_add(rm, ctx.mk_fpa_numeral_double(0.5, f64), ctx.mk_fpa_numeral_double(0.25, f64)),
                ctx.mk_fpa_numeral_double(0.75, f64),
            )
        )
    )
    assert_true(s_fp.check().is_unsat())
    print("IEEE-754 FPA check: verified")

    # 3. Strings & Regular Expressions.
    var s_str = Solver(ctx)
    var word = ctx.mk_const("word", ctx.string_sort())
    var z3_lit = ctx.mk_string("z3")
    var mojo_lit = ctx.mk_string("_mojo")
    s_str.assert_formula(ctx.mk_eq(word, ctx.mk_seq_concat([z3_lit, mojo_lit])))
    assert_true(s_str.check().is_sat())
    var m = s_str.get_model()
    var val = ctx.get_string(m.value().eval(word).value())
    assert_equal(val, "z3_mojo")
    print("String model:", val)
