"""Comprehensive unit tests for `z3_mojo` (QF_NRA/nlsat, quantified NRA, Tactics, Optimize, RcfNum, BV/Arrays, RAII lifetimes, error handling)."""

from std.testing import assert_true, assert_false, assert_equal, TestSuite
from std.time import perf_counter_ns
from apn_mojo import Integer, Rational
from z3_mojo import (
    Context, Config, Solver, Ast, Params, Tactic, Goal, Optimize, RcfNum,
    SortKind, AstKind, Lbool, get_version, global_param_set, global_param_get,
)


def test_version_and_rational_models() raises:
    var ctx = Context()
    var ver = ctx.version()
    assert_true(ver.startswith("5.5.0."))
    print("  [PASS] Z3 version:", ver)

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

    var k = ctx.mk_int_const("k")
    var big_i = Integer("999999999999999999999999999999999999")
    var s2 = Solver(ctx)
    s2.assert_formula(ctx.mk_eq(k, ctx.mk_integer(big_i)))
    assert_true(s2.check().is_sat())
    var m2 = s2.get_model()
    assert_true(Bool(m2))
    assert_equal(m2.value().get_integer(k).value(), big_i)
    print("  [PASS] Exact big-integer apn_mojo.Integer & Rational round-trip")


def test_exact_numeral_extraction() raises:
    var ctx = Context()
    var fraction = ctx.mk_real_frac(-7, 3)
    var decimal = ctx.mk_numeral("-0.125", ctx.real_sort())
    assert_equal(fraction.as_rational().value(), Rational(-7, 3))
    assert_equal(decimal.as_rational().value(), Rational(-1, 8))
    assert_false(Bool(fraction.as_integer()))
    assert_false(Bool(decimal.as_integer()))
    assert_false(Bool(ctx.mk_real_const("x").as_rational()))
    assert_equal(ctx.mk_int(-42).as_integer().value(), Integer(-42))


def test_arthan1c_and_nlsat() raises:
    """Arthan1C 3-var nonlinear RCF via qfnra-nlsat."""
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
    """Quantified NRA (`X2-exp2`): exists Y. forall X. (X <= 0 | 1 + X + X^2/2 <= Y*X) -> UNSAT."""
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
    s.assert_and_track(ctx.mk_ge(y, ctx.mk_real(0)), p3)
    assert_true(s.check().is_unsat())
    var core = s.get_unsat_core()
    assert_equal(len(core), 2)
    var has_p3 = False
    for i in range(len(core)):
        if core[i] == p3:
            has_p3 = True
    assert_false(has_p3)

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


def test_tactics_and_goals() raises:
    """Compose custom tactics (`simplify` -> `nlsat` with params) and apply to Goals."""
    var ctx = Context()
    var p = Params.create(ctx)
    p.set_uint("max_conflicts", 5)
    p.set_bool("factor", True)
    var t = Tactic.create(ctx, "simplify").and_then(Tactic.create(ctx, "qfnra-nlsat").with_params(p))
    var s = t.to_solver()
    var x = ctx.mk_real_const("x")
    s.assert_formula(ctx.mk_lt(ctx.mk_mul(x, x), ctx.mk_real(0)))
    assert_true(s.check().is_unsat())

    var g = Goal.create(ctx)
    g.assert_formula(ctx.mk_eq(ctx.mk_add(ctx.mk_int(2), ctx.mk_int(3)), ctx.mk_int(5)))
    var ar = Tactic.create(ctx, "simplify").apply(g)
    assert_equal(ar.num_subgoals(), 1)
    assert_equal(ar.subgoal(0).size(), 0)
    print("  [PASS] Tactic composition (`and_then`, `with_params`, `Goal`, `ApplyResult`)")


def test_keep_sat_subgoals_is_local_to_apply_ex() raises:
    var ctx = Context()
    var goal = Goal.create(ctx)
    goal.assert_formula(ctx.mk_or(ctx.mk_bool_const("p"), ctx.mk_bool_const("q")))
    var tactic = Tactic.create(ctx, "split-clause").and_then(Tactic.create(ctx, "smt"))
    var options = Params.create(ctx)
    options.set_bool("keep_sat_subgoals", True)
    assert_equal(tactic.apply(goal).num_subgoals(), 1)
    assert_equal(tactic.apply_ex(goal, options).num_subgoals(), 2)
    assert_equal(tactic.apply(goal).num_subgoals(), 1)
    assert_equal(goal.size(), 1)


def test_optimize() raises:
    var ctx = Context()
    var opt = Optimize.create(ctx)
    var x = ctx.mk_int_const("x")
    var y = ctx.mk_int_const("y")
    opt.assert_formula(ctx.mk_ge(x, ctx.mk_int(0)))
    opt.assert_formula(ctx.mk_ge(y, ctx.mk_int(0)))
    opt.assert_formula(ctx.mk_le(ctx.mk_add(x, y), ctx.mk_int(10)))
    opt.assert_formula(ctx.mk_le(ctx.mk_add(ctx.mk_mul(ctx.mk_int(2), x), y), ctx.mk_int(14)))
    var h = opt.maximize(ctx.mk_add(ctx.mk_mul(ctx.mk_int(3), x), ctx.mk_mul(ctx.mk_int(2), y)))
    assert_true(opt.check().is_sat())
    assert_equal(opt.get_upper(h).as_integer().value(), Integer(24))
    var m_opt = opt.get_model()
    assert_true(Bool(m_opt))
    assert_equal(m_opt.value().get_integer(x).value(), Integer(4))
    assert_equal(m_opt.value().get_integer(y).value(), Integer(6))
    print("  [PASS] Optimize linear maximization (3x + 2y = 24 at x=4, y=6)")


def test_rcf_num_exact_real_closed_field() raises:
    """Exercise Z3's native Real Closed Field (`z3_rcf.h`): roots, pi, e, infinitesimals."""
    var ctx = Context()
    var pi = ctx.mk_rcf_pi()
    var e = ctx.mk_rcf_e()
    var bound = ctx.mk_rcf_rational(Rational(Integer(22), Integer(7)))
    assert_true(e.lt(pi))
    assert_true(pi.lt(bound))
    assert_true(pi.is_transcendental())

    var eps = ctx.mk_rcf_infinitesimal()
    var zero = ctx.mk_rcf_int(0)
    var tiny = ctx.mk_rcf_rational(Rational(Integer(1), Integer(1_000_000)))
    assert_true(eps.is_infinitesimal())
    assert_true(zero.lt(eps))
    assert_true(eps.lt(tiny))

    # Roots of -2 + 0*x + 1*x^2 = 0 -> -sqrt(2) and +sqrt(2).
    var coeffs = List[RcfNum]()
    coeffs.append(ctx.mk_rcf_int(-2))
    coeffs.append(ctx.mk_rcf_int(0))
    coeffs.append(ctx.mk_rcf_int(1))
    var roots = RcfNum.mk_roots(ctx, coeffs)
    assert_equal(len(roots), 2)
    assert_true(roots[0].is_algebraic())
    assert_true(roots[1].is_algebraic())
    var sq = roots[1].mul(roots[1])
    assert_true(sq.eq(ctx.mk_rcf_int(2)))
    print("  [PASS] Native Z3 RcfNum (e < pi < 22/7, infinitesimals, exact sqrt(2)^2 == 2)")


def test_bitvectors_arrays_and_uf() raises:
    var ctx = Context()
    var s = Solver(ctx)
    var bv_x = ctx.mk_bv_const("x", 8)
    var bv_y = ctx.mk_bv_const("y", 8)
    s.assert_formula(ctx.mk_eq(ctx.mk_bvadd(bv_x, bv_y), ctx.mk_bv(10, 8)))
    s.assert_formula(ctx.mk_bvult(ctx.mk_bv(0, 8), bv_x))
    s.assert_formula(ctx.mk_bvult(ctx.mk_bv(0, 8), bv_y))
    assert_true(s.check().is_sat())

    var arr_sort = ctx.array_sort(ctx.int_sort(), ctx.int_sort())
    var arr = ctx.mk_const("A", arr_sort)
    var i = ctx.mk_int_const("i")
    var arr2 = ctx.mk_store(arr, i, ctx.mk_int(42))
    var s2 = Solver(ctx)
    s2.assert_formula(ctx.mk_not(ctx.mk_eq(ctx.mk_select(arr2, i), ctx.mk_int(42))))
    assert_true(s2.check().is_unsat())

    var f = ctx.mk_func_decl("f", [ctx.int_sort()], ctx.int_sort())
    var a = ctx.mk_int_const("a")
    var b = ctx.mk_int_const("b")
    var s3 = Solver(ctx)
    s3.assert_formula(ctx.mk_eq(a, b))
    s3.assert_formula(ctx.mk_not(ctx.mk_eq(ctx.mk_app(f, [a]), ctx.mk_app(f, [b]))))
    assert_true(s3.check().is_unsat())
    print("  [PASS] BitVectors, Arrays (read-over-write), and Uninterpreted Functions")


def _make_detached_solver() raises -> Solver:
    """Create a Solver whose local Context drops before the Solver is used."""
    var ctx = Context()
    var s = Solver.for_logic(ctx, "QF_NRA")
    var x = ctx.mk_real_const("x")
    s.assert_formula(ctx.mk_lt(ctx.mk_mul(x, x), ctx.mk_real(0)))
    return s^


def test_raii_lifetimes_and_error_handling() raises:
    # Solver retains ArcPointer[_ContextOwner], so dropping local Context is 100% safe.
    var detached = _make_detached_solver()
    assert_true(detached.check().is_unsat())

    # Invalid tactic name must raise a clean Mojo Error("z3: ..."), never abort!
    var ctx = Context()
    var caught = False
    try:
        _ = Tactic.create(ctx, "definitely-not-a-real-z3-tactic")
    except e:
        assert_true(String(e).startswith("z3:"))
        caught = True
    assert_true(caught)

    # Sort mismatch in BV operator (`Z3_mk_bvadd` on Real args) must raise Mojo Error("z3: ...").
    var caught_sort = False
    try:
        _ = ctx.mk_bvadd(ctx.mk_real(1), ctx.mk_real(2))
    except e:
        assert_true(String(e).startswith("z3:"))
        caught_sort = True
    assert_true(caught_sort)

    # Popping past scope depth must raise Mojo Error("z3: ...").
    var s_err = Solver(ctx)
    var caught_pop = False
    try:
        s_err.pop(5)
    except e:
        assert_true(String(e).startswith("z3:"))
        caught_pop = True
    assert_true(caught_pop)

    # Valid SMT-LIB2 parsing via `from_string`.
    var s_smt = Solver(ctx)
    s_smt.from_string("(declare-const a Int)(assert (> a 0))(assert (< a 2))")
    assert_true(s_smt.check().is_sat())
    assert_equal(len(s_smt.assertions()), 2)
    print("  [PASS] RAII outliving-Context safety + Z3 error-to-Mojo-Error translation")


def test_fpa_strings_and_regex() raises:
    """Exercise auto-generated IEEE-754 FPA (`z3_fpa.h`) and Strings/Regex APIs."""
    var ctx = Context()

    # IEEE-754 double: 1.5 + 2.5 == 4.0 under RNE.
    var f64 = ctx.mk_fpa_sort_64()
    var rm = ctx.mk_fpa_rne()
    var a = ctx.mk_fpa_numeral_double(1.5, f64)
    var b = ctx.mk_fpa_numeral_double(2.5, f64)
    var c = ctx.mk_fpa_numeral_double(4.0, f64)
    var s = Solver(ctx)
    s.assert_formula(ctx.mk_not(ctx.mk_fpa_eq(ctx.mk_fpa_add(rm, a, b), c)))
    assert_true(s.check().is_unsat())

    # Strings & regex: concat("mo", "jo") == "mojo" and matches ("mo"|"jo")*
    var x = ctx.mk_const("s", ctx.string_sort())
    var mo = ctx.mk_string("mo")
    var jo = ctx.mk_string("jo")
    var mojo = ctx.mk_string("mojo")
    var s2 = Solver(ctx)
    s2.assert_formula(ctx.mk_eq(x, ctx.mk_seq_concat([mo, jo])))
    s2.assert_formula(ctx.mk_seq_contains(x, jo))
    var re = ctx.mk_re_star(ctx.mk_re_union([ctx.mk_seq_to_re(mo), ctx.mk_seq_to_re(jo)]))
    s2.assert_formula(ctx.mk_seq_in_re(x, re))
    assert_true(s2.check().is_sat())
    var m = s2.get_model()
    assert_equal(ctx.get_string(m.value().eval(x).value()), "mojo")
    assert_equal(len(ctx.get_string_contents(mojo)), 4)
    print("  [PASS] Auto-generated IEEE-754 FPA + Strings/Regex APIs")


def test_datatypes_algebraic_poly_and_fixedpoint() raises:
    """Exercise auto-generated Tuples, Enums, Algebraic numbers, Polynomials, Fixedpoint, Stats, Config, Translate."""
    # Global version & Config -> Context.from_config
    var ver_t = get_version()
    assert_equal(Int(ver_t[0]), 5)
    assert_equal(Int(ver_t[1]), 5)
    assert_equal(Int(ver_t[2]), 0)
    global_param_set("timeout", "5000")
    assert_equal(global_param_get("timeout").value(), "5000")
    global_param_set("timeout", "4294967295")

    var cfg = Config()
    cfg.set_param_value("model", "true")
    var ctx = Context.from_config(cfg)

    # Tuple & Enumeration sorts
    var enum_res = ctx.mk_enumeration_sort(ctx.mk_symbol("Color"), [ctx.mk_symbol("Red"), ctx.mk_symbol("Blue")])
    var red = ctx.mk_app(enum_res[1][0], List[Ast]())
    var blue = ctx.mk_app(enum_res[1][1], List[Ast]())
    var s_enum = Solver(ctx)
    s_enum.assert_formula(ctx.mk_eq(red, blue))
    assert_true(s_enum.check().is_unsat())

    var tup_res = ctx.mk_tuple_sort(
        ctx.mk_symbol("Pair"),
        [ctx.mk_symbol("fst"), ctx.mk_symbol("snd")],
        [ctx.int_sort(), ctx.int_sort()],
    )
    var pair = ctx.mk_app(tup_res[1], [ctx.mk_int(7), ctx.mk_int(9)])
    var fst_p = ctx.mk_app(tup_res[2][0], [pair])
    var s_tup = Solver(ctx)
    s_tup.assert_formula(ctx.mk_not(ctx.mk_eq(fst_p, ctx.mk_int(7))))
    assert_true(s_tup.check().is_unsat())
    var stats = s_tup.get_statistics()
    assert_true(Int(stats.size()) >= 0)

    # Polynomial subresultants (`z3_polynomial.h`)
    var vx = ctx.mk_real_const("vx")
    var p1 = ctx.mk_sub(ctx.mk_mul(vx, vx), ctx.mk_real(1))
    var p2 = ctx.mk_sub(vx, ctx.mk_real(1))
    var subres = ctx.polynomial_subresultants(p1, p2, vx)
    assert_true(Int(subres.size()) >= 1)

    # AstMap, Probe, Fixedpoint
    var amap = ctx.mk_ast_map()
    amap.insert(vx, ctx.mk_real(42))
    assert_true(amap.contains(vx))
    assert_equal(amap.find(vx), ctx.mk_real(42))

    var probe = ctx.mk_probe("num-consts")
    var g = Goal.create(ctx)
    g.assert_formula(ctx.mk_gt(vx, ctx.mk_real(0)))
    assert_true(probe.apply(g) >= 1.0)

    var fp = ctx.mk_fixedpoint()
    var p_decl = ctx.mk_func_decl("P", [ctx.int_sort()], ctx.bool_sort())
    fp.register_relation(p_decl)
    fp.add_rule(ctx.mk_app(p_decl, [ctx.mk_int(1)]), ctx.mk_symbol("fact1"))
    assert_equal(fp.query(ctx.mk_app(p_decl, [ctx.mk_int(1)])), Lbool.TRUE)

    # Cross-context translation: translated AST retains target Context owner cleanly.
    var ctx2 = Context()
    var translated = ctx.translate(ctx.mk_gt(vx, ctx.mk_real(0)), ctx2)
    assert_true(translated.to_string().byte_length() > 0)
    print("  [PASS] Tuples, Enums, Polynomial subresultants, AstMap, Probe, Fixedpoint, Config, Translate")


def main() raises:
    TestSuite.discover_tests[__functions_in_module()]().run()
