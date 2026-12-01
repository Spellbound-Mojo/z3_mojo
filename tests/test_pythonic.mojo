from std.testing import TestSuite, assert_equal, assert_false, assert_raises, assert_true
from apn_mojo import Integer, Rational
from z3_mojo import (
    Ast,
    Context,
    DeclKind,
    Goal,
    Optimize,
    Params,
    Probe,
    RcfNum,
    Solver,
    Sort,
    Tactic,
    BoolVar,
    Bools,
    BoolVector,
    IntVar,
    Ints,
    IntVector,
    Real,
    RealVar,
    Reals,
    RealVector,
    BitVec,
    BitVecs,
    BitVecVector,
    StringVar,
    Strings,
    ArrayVar,
    Const,
    Consts,
    Function,
    FreshBool,
    FreshInt,
    FreshReal,
    FreshConst,
    BoolVal,
    IntVal,
    RealVal,
    Q,
    BitVecVal,
    StringVal,
    BoolSort,
    IntSort,
    RealSort,
    BitVecSort,
    StringSort,
    ArraySort,
    SeqSort,
    SetSort,
    DeclareSort,
    And,
    Or,
    Not,
    Implies,
    Xor,
    If,
    Eq,
    Ne,
    Distinct,
    Sum,
    Product,
    Abs,
    IsInt,
    AtMost,
    AtLeast,
    PbEq,
    PbLe,
    PbGe,
    ForAll,
    Exists,
    Select,
    Store,
    ToReal,
    ToInt,
    ULT,
    ULE,
    UGT,
    UGE,
    UDiv,
    URem,
    LShR,
    Concat,
    Extract,
    ZeroExt,
    SignExt,
    Simplify,
    Substitute,
    Then,
    OrElse,
    TryFor,
    With,
    FailIf,
    When,
    Cond,
    Repeat,
    ParOr,
    ParThen,
    SolverFor,
    SimpleSolver,
    parse_smt2_string,
    Length,
    Contains,
    PrefixOf,
    SuffixOf,
    IndexOf,
    SubString,
    Replace,
    StrToInt,
    IntToStr,
    Re,
    InRe,
    Union,
    Intersect,
    Star,
    Plus,
    Option,
    Complement,
    Range,
    Loop,
    K,
    Default,
    Lambda,
    EmptySet,
    FullSet,
    SetAdd,
    SetDel,
    SetUnion,
    SetIntersect,
    SetDifference,
    SetComplement,
    IsMember,
    IsSubset,
    BV2Int,
    Int2BV,
    RotateLeft,
    RotateRight,
    RepeatBitVec,
    SRem,
    BVRedAnd,
    BVRedOr,
    BVAddNoOverflow,
    BVAddNoUnderflow,
    BVSubNoOverflow,
    BVSubNoUnderflow,
    BVMulNoOverflow,
    BVMulNoUnderflow,
    BVSDivNoOverflow,
    BVSNegNoOverflow,
    Float16Sort,
    Float32Sort,
    Float64Sort,
    Float128Sort,
    FloatDouble,
    FPSort,
    RNE,
    RNA,
    RTP,
    RTN,
    RTZ,
    FP,
    FPs,
    FPVal,
    fpNaN,
    fpPlusInfinity,
    fpMinusInfinity,
    fpPlusZero,
    fpMinusZero,
    fpAdd,
    fpSub,
    fpMul,
    fpDiv,
    fpSqrt,
    fpFMA,
    fpRem,
    fpAbs,
    fpNeg,
    fpMin,
    fpMax,
    fpRoundToIntegral,
    fpEQ,
    fpNEQ,
    fpLT,
    fpLEQ,
    fpGT,
    fpGEQ,
    fpIsNaN,
    fpIsInf,
    fpIsZero,
    fpIsNormal,
    fpIsSubnormal,
    fpIsPositive,
    fpIsNegative,
    fpToReal,
    fpToFP,
    fpRealToFP,
    fpSignedToFP,
    fpUnsignedToFP,
    fpBVToFP,
    fpToIEEEBV,
    fpToSBV,
    fpToUBV,
    Datatype,
    EnumSort,
    TupleSort,
    RecFunction,
    RecAddDefinition,
)


def test_real_arithmetic_and_operators() raises:
    var ctx = Context()
    var s = Solver.from_tactic(ctx, "qfnra-nlsat")
    var x = Real("x", ctx)
    var y = RealVar("y", ctx)

    # x^2 < 0 is unsat over reals
    s.push()
    s.add(x * x < 0)
    assert_true(s.check().is_unsat())
    s.pop()

    # Exact rational literals (both left & right) and power/div/unary minus
    var half = Rational(1, 2)
    s.push()
    s.add(
        (2 * x + 1).eq(y),
        (x - half).eq(Rational(3, 4)),
        (y / 2) > 1,
        (-x) < 0,
        (+x) > 0,
        (x ** 2) > 1,
    )
    assert_true(s.check().is_sat())
    var m = s.model()
    assert_equal(m.get_rational(x).value(), Rational(5, 4))
    assert_equal(m.get_rational(y).value(), Rational(7, 2))
    assert_true(Bool(m[x]))
    assert_equal(m[x].value().as_rational().value(), Rational(5, 4))
    s.pop()

    # Reverse arithmetic operators: 10 - x, 6 / x, 2 ** x
    s.push()
    var z = Real("z", ctx)
    s.add(Eq(10 - z, 3), Eq(14 / z, 2), Eq(Rational(7, 1) - z, 0))
    assert_true(s.check().is_sat())
    var m2 = s.model()
    assert_equal(m2.get_rational(z).value(), Rational(7, 1))
    s.pop()


def test_int_arithmetic_and_aggregates() raises:
    var ctx = Context()
    var s = Solver(ctx)
    var vars = Ints("a b c", ctx)
    var a = vars[0]
    var b = vars[1]
    var c = vars[2]

    s.add(
        a >= 1,
        b >= 1,
        c >= 1,
        Distinct(a, b, c),
        Sum(a, b, c).eq(6),
        Product(a, b, c).eq(6),
        a < b,
        b < c,
    )
    assert_true(s.check().is_sat())
    var m = s.model()
    assert_equal(m.get_integer(a).value(), Integer(1))
    assert_equal(m.get_integer(b).value(), Integer(2))
    assert_equal(m.get_integer(c).value(), Integer(3))

    # Floor division, modulo, big Integer literals, ToReal/ToInt
    var k = IntVar("k", ctx)
    var big = Integer("1000000000000000000000000000000")
    s.push()
    s.add(
        (k // 7).eq(3),
        (k % 7).eq(2),
        (k + big).eq(big + 23),
        Eq(ToInt(ToReal(k)), k),
    )
    assert_true(s.check().is_sat())
    var m2 = s.model()
    assert_equal(m2.get_integer(k).value(), Integer(23))
    s.pop()


def test_boolean_operators_and_ite() raises:
    var ctx = Context()
    var s = Solver(ctx)
    var ps = Bools("p q r", ctx)
    var p = ps[0]
    var q = ps[1]
    var r = ps[2]

    # Verify De Morgan via operators: ~(p & q) <-> (~p | ~q)
    s.push()
    var lhs = ~(p & q)
    var rhs = (~p) | (~q)
    s.add(Ne(lhs, rhs))
    assert_true(s.check().is_unsat())
    s.pop()

    # And, Or, Not, Implies, Xor, If with literal overloads
    var x = IntVar("x", ctx)
    s.add(
        And(p, Implies(p, q), Xor(q, r)),
        Or(r, Not(r)),
        Eq(x, If(p, 10, 20)),
        Eq(p & True, p),
        Eq(False | r, r),
    )
    assert_true(s.check().is_sat())
    var m = s.model()
    assert_equal(m.get_bool(p).value(), True)
    assert_equal(m.get_bool(q).value(), True)
    assert_equal(m.get_bool(r).value(), False)
    assert_equal(m.get_integer(x).value(), Integer(10))


def test_bitvectors_and_unsigned_helpers() raises:
    var ctx = Context()
    var s = Solver(ctx)
    var x = BitVec("x", 8, ctx)
    var y = BitVec("y", 8, ctx)

    # Signed vs unsigned comparison: 0xFF (-1 signed, 255 unsigned)
    var ff = BitVecVal(255, 8, ctx)
    s.push()
    s.add(Eq(x, ff), x < 0, UGT(x, 200), ULE(x, 255), UGE(x, 255))
    assert_true(s.check().is_sat())
    s.pop()

    # Bitwise ops, shifts, Concat, Extract, ZeroExt, SignExt, UDiv, URem, LShR
    s.push()
    var bvs = BitVecs("u v", 8, ctx)
    var u = bvs[0]
    var v = bvs[1]
    s.add(
        Eq(u, 0x12),
        Eq(v, 0x34),
        Eq(Extract(15, 8, Concat(u, v)), u),
        Eq(Extract(7, 0, Concat(u, v)), v),
        Eq(ZeroExt(8, u), BitVecVal(0x0012, 16, ctx)),
        Eq(SignExt(8, BitVecVal(-1, 8, ctx)), BitVecVal(-1, 16, ctx)),
        Eq((u << 1) & 0xFF, 0x24),
        Eq(LShR(BitVecVal(0x80, 8, ctx), 1), 0x40),
        Eq(BitVecVal(0x80, 8, ctx) >> 1, BitVecVal(0xC0, 8, ctx)),
        Eq(UDiv(BitVecVal(200, 8, ctx), 10), 20),
        Eq(URem(BitVecVal(203, 8, ctx), 10), 3),
        Eq(y, (~u) ^ 0xFF),
        Eq(y, u),
    )
    assert_true(s.check().is_sat())
    s.pop()


def test_strings_arrays_functions_quantifiers() raises:
    var ctx = Context()
    var s = Solver(ctx)

    # Strings with '+' concatenation and Eq/Ne
    var a = StringVar("a", ctx)
    var b = StringVar("b", ctx)
    s.add(Eq(a + " " + b, StringVal("hello world", ctx)), Eq(a, "hello"), Ne(b, "mars"))
    assert_true(s.check().is_sat())
    var m = s.model()
    assert_equal(m[b].value().to_string(), "\"world\"")

    # Arrays with arr[i] and Select/Store
    var arr = ArrayVar("arr", ctx.int_sort(), ctx.int_sort())
    var arr2 = Store(arr, 3, 42)
    var idx = IntVar("idx", ctx)
    s.push()
    s.add(Eq(idx, 3), Ne(arr2[idx], 42))
    assert_true(s.check().is_unsat())
    s.pop()
    s.push()
    s.add(Ne(Select(arr2, 3), 42))
    assert_true(s.check().is_unsat())
    s.pop()

    # Uninterpreted Function with f(x) call syntax
    var f = Function("f", ctx.int_sort(), ctx.int_sort())
    var g = Function("g", ctx.int_sort(), ctx.int_sort(), ctx.int_sort())
    var x = IntVar("x", ctx)
    s.push()
    s.add(Eq(f(x), x + 1), Eq(g(x, f(x)), 11), Eq(x, 5))
    assert_true(s.check().is_sat())
    s.pop()

    # Quantifiers: forall x. x^2 >= 0 is valid (its negation is unsat)
    var rx = Real("rx", ctx)
    s.push()
    s.add(Not(ForAll(rx, rx * rx >= 0)))
    assert_true(s.check().is_unsat())
    s.pop()

    # Exists: exists y. y^2 == 2
    var ry = Real("ry", ctx)
    s.push()
    s.add(Exists(ry, Eq(ry * ry, 2)))
    assert_true(s.check().is_sat())
    s.pop()

    # Simplify and Substitute
    var expr = (rx + 1) * 2
    var sub = Simplify(Substitute(expr, rx, RealVal(3, ctx)))
    assert_equal(sub.as_rational().value(), Rational(8, 1))
    assert_true(expr == expr)  # Ast Equatable still checks structural identity!
    assert_false(expr == sub)


def test_optimize_goal_and_rcf_operators() raises:
    var ctx = Context()

    # Optimize.add variadic
    var opt = Optimize.create(ctx)
    var rs = Reals("x y", ctx)
    var x = rs[0]
    var y = rs[1]
    opt.add(x >= 0, y >= 0, x + y <= 10, x <= 6)
    var h = opt.maximize(3 * x + 2 * y)
    assert_true(opt.check().is_sat())
    assert_equal(opt.get_upper(h).as_rational().value(), Rational(26, 1))

    # Goal.add variadic
    var goal = Goal.create(ctx)
    goal.add(x > 0, y > 0)
    assert_equal(goal.size(), 2)

    # RcfNum operators
    var two = ctx.mk_rcf_int(2)
    var three = ctx.mk_rcf_int(3)
    var five = two + three
    var neg_two = -two
    assert_true(two < three)
    assert_true(three > two)
    assert_true(two <= two)
    assert_true(five >= three)
    assert_equal(five.to_string(), "5")
    assert_equal((three - two).to_string(), "1")
    assert_equal((two * three).to_string(), "6")
    assert_equal((two ** 3).to_string(), "8")
    assert_equal((three / two).to_string(), "3/2")
    assert_equal(neg_two.to_string(), "-2")


def test_pythonic_error_checks() raises:
    var ctx1 = Context()
    var ctx2 = Context()
    var x1 = Real("x", ctx1)
    var x2 = Real("x", ctx2)

    # Cross-context operations must raise cleanly
    with assert_raises():
        _ = x1 + x2
    with assert_raises():
        _ = And(BoolVar("p", ctx1), BoolVar("q", ctx2))

    # Sort-invalid operators must raise cleanly
    var p = BoolVar("p", ctx1)
    with assert_raises():
        _ = p + 1
    with assert_raises():
        _ = ~x1
    with assert_raises():
        _ = x1 & x1

    # Non-integer Rational coerced to Int sort must raise
    var n = IntVar("n", ctx1)
    with assert_raises():
        _ = n + Rational(1, 2)

    # Empty variadic/list combinators must raise
    with assert_raises():
        _ = And(List[Ast]())
    with assert_raises():
        _ = Sum(List[Ast]())

    # Const helper with custom sort
    var u = Const("u", ctx1.uninterpreted_sort("U"))
    assert_equal(u.to_string(), "u")


def test_tier1_inspection_vectors_pb_tactics_smt2() raises:
    var ctx = Context()

    # AST inspection
    var x = Real("x", ctx)
    var n = IntVar("n", ctx)
    var p = BoolVar("p", ctx)
    var bv = BitVec("b", 8, ctx)
    var st = StringVar("s", ctx)
    var ar = ArrayVar("a", IntSort(ctx), IntSort(ctx))
    var fl = FP("f", Float64Sort(ctx))

    assert_true(x.is_real() and x.is_app() and x.is_const())
    assert_true(n.is_int() and p.is_bool() and bv.is_bv() and st.is_string() and ar.is_array() and fl.is_fp())
    assert_true(BoolVal(True, ctx).is_true())
    assert_true(BoolVal(False, ctx).is_false())

    var expr = x + 2
    assert_true(expr.is_app())
    assert_false(expr.is_const())
    assert_equal(expr.decl_kind(), DeclKind.ADD)
    assert_equal(expr.num_args(), 2)
    assert_equal(expr.arg(0), x)
    assert_equal(len(expr.children()), 2)

    var qf = ForAll(x, x * x >= 0)
    assert_true(qf.is_quantifier())
    assert_equal(qf.num_args(), 0)
    assert_equal(len(qf.children()), 0)

    # Vectors, Fresh, Consts, Strings, Q, Abs, IsInt, Sorts
    var xs = IntVector("x", 3, ctx)
    var rs = RealVector("r", 2, ctx)
    var bs = BoolVector("b", 4, ctx)
    var bvs = BitVecVector("v", 2, 16, ctx)
    assert_equal(len(xs), 3)
    assert_equal(len(rs), 2)
    assert_equal(len(bs), 4)
    assert_equal(len(bvs), 2)
    assert_true(FreshBool(ctx) != FreshBool(ctx))
    assert_true(FreshInt(ctx) != FreshInt(ctx))
    assert_true(FreshReal(ctx) != FreshReal(ctx))
    var u_sort = DeclareSort("Node", ctx)
    assert_true(FreshConst(u_sort) != FreshConst(u_sort))
    assert_equal(len(Consts("n1 n2", u_sort)), 2)
    assert_equal(len(Strings("s1 s2", ctx)), 2)
    _ = ArraySort(IntSort(ctx), RealSort(ctx))
    _ = SeqSort(IntSort(ctx))
    _ = SetSort(IntSort(ctx))
    _ = BitVecSort(32, ctx)
    _ = StringSort(ctx)
    _ = BoolSort(ctx)

    var s = SolverFor("QF_NRA", ctx)
    s.add(Eq(Abs(x), Q(3, 2, ctx)), x < 0, Not(IsInt(x)))
    assert_true(s.check().is_sat())
    var m = s.model()
    assert_equal(m.get_rational(x).value(), Rational(-3, 2))

    # Cardinality and Pseudo-Boolean constraints
    var spb = SimpleSolver(ctx)
    var weights: List[Int] = [2, 3, 5, 7]
    spb.add(AtLeast(bs, 2), AtMost(bs, 2), PbEq(bs, weights, 8), PbLe(bs, weights, 10), PbGe(bs, weights, 8))
    assert_true(spb.check().is_sat())
    var mpb = spb.model()
    # Only 3 + 5 == 8 with exactly 2 true vars -> bs[1]=True, bs[2]=True
    assert_equal(mpb.get_bool(bs[0]).value(), False)
    assert_equal(mpb.get_bool(bs[1]).value(), True)
    assert_equal(mpb.get_bool(bs[2]).value(), True)
    assert_equal(mpb.get_bool(bs[3]).value(), False)

    # Tactics & Probe operators
    var p_consts = Probe.create(ctx, "num-consts")
    var g = Goal.create(ctx)
    g.add(x > 0, rs[0] > 0)
    assert_true((p_consts >= 2).apply(g) > 0.0)
    assert_true(((p_consts > 1) & ~(p_consts < 1)).apply(g) > 0.0)
    assert_true(((p_consts > 100) | (p_consts <= 5)).apply(g) > 0.0)

    var t_simp = Tactic.create(ctx, "simplify")
    var t_nlsat = Tactic.create(ctx, "qfnra-nlsat")
    var par_params = Params.create(ctx)
    var t_pipe = Then(With(t_simp, par_params), TryFor(OrElse(t_nlsat, t_simp), 1000))
    _ = Repeat(t_simp, 2)
    _ = When(p_consts > 0, t_simp)
    _ = Cond(p_consts > 0, t_simp, t_nlsat)
    _ = FailIf(p_consts > 1000)
    _ = ParThen(t_simp, t_nlsat)
    _ = ParOr(t_nlsat, t_simp)
    var ts = t_pipe.to_solver()
    ts.add(x * x < 0)
    assert_true(ts.check().is_unsat())

    # SMT-LIB2 string parsing
    var parsed = parse_smt2_string("(declare-const k Int) (assert (= (+ k 2) 5))", ctx)
    assert_equal(len(parsed), 1)
    var ss = Solver(ctx)
    ss.add(parsed)
    assert_true(ss.check().is_sat())


def test_tier2_strings_regex_sets_arrays() raises:
    var ctx = Context()
    var s = Solver(ctx)

    # Strings & Regex
    var w = StringVar("w", ctx)
    var digit = Range("0", "9", ctx)
    var pat = Concat(Re("id-", ctx), Loop(digit, 2, 2))
    s.add(
        InRe(w, pat),
        PrefixOf("id-", w),
        SuffixOf("42", w),
        Contains(w, "4"),
        Eq(Length(w), 5),
        Eq(IndexOf(w, "42", 0), 3),
        Eq(SubString(w, 3, 2), "42"),
        Eq(Replace(w, "id", "ID"), "ID-42"),
        Eq(StrToInt(SubString(w, 3, 2)), 42),
        Eq(IntToStr(IntVal(42, ctx)), "42"),
    )
    assert_true(s.check().is_sat())
    var m = s.model()
    assert_equal(m[w].value().to_string(), "\"id-42\"")

    # Union, Intersect, Star, Plus, Option, Complement
    var w2 = StringVar("w2", ctx)
    var r_ab = Union(Re("a", ctx), Re("b", ctx))
    var r_any = Intersect(Plus(r_ab), Complement(Re("a", ctx)))
    _ = Star(r_ab)
    _ = Option(r_ab)
    s.push()
    s.add(InRe(w2, r_any), Eq(Length(w2), 1))
    assert_true(s.check().is_sat())
    var m2 = s.model()
    assert_equal(m2[w2].value().to_string(), "\"b\"")
    s.pop()

    # Arrays: K, Default, Lambda
    var k5 = K(IntSort(ctx), IntVal(5, ctx))
    var i = IntVar("i", ctx)
    var lam = Lambda(i, i + 1)
    s.push()
    s.add(Ne(k5[99], 5))
    assert_true(s.check().is_unsat())
    s.pop()
    s.push()
    s.add(Ne(Default(k5), 5))
    assert_true(s.check().is_unsat())
    s.pop()
    s.push()
    s.add(Ne(lam[10], 11))
    assert_true(s.check().is_unsat())
    s.pop()

    # Sets
    var s0 = EmptySet(IntSort(ctx))
    var s1 = SetAdd(SetAdd(s0, IntVal(1, ctx)), IntVal(2, ctx))
    var s2 = SetAdd(SetAdd(s0, IntVal(2, ctx)), IntVal(3, ctx))
    var su = SetUnion(s1, s2)
    var si = SetIntersect(s1, s2)
    var sd = SetDifference(s1, s2)
    var sdel = SetDel(s1, IntVal(1, ctx))
    var scomp = SetComplement(FullSet(IntSort(ctx)))
    s.push()
    s.add(
        IsMember(IntVal(2, ctx), si),
        IsMember(IntVal(1, ctx), sd),
        IsSubset(si, su),
        IsMember(IntVal(2, ctx), sdel),
        Not(IsMember(IntVal(1, ctx), sdel)),
        Not(IsMember(IntVal(0, ctx), scomp)),
    )
    assert_true(s.check().is_sat())
    s.pop()


def test_tier2_bv_fpa_datatypes_recfun() raises:
    var ctx = Context()
    var s = Solver(ctx)

    # BitVector extras
    var b = BitVecVal(0x81, 8, ctx)
    s.push()
    s.add(
        Eq(BV2Int(b, False), 129),
        Eq(BV2Int(b, True), -127),
        Eq(Int2BV(IntVal(129, ctx), 8), b),
        Eq(RotateLeft(BitVecVal(0x81, 8, ctx), 1), BitVecVal(0x03, 8, ctx)),
        Eq(RotateRight(BitVecVal(0x03, 8, ctx), 1), BitVecVal(0x81, 8, ctx)),
        Eq(RepeatBitVec(2, BitVecVal(0xAB, 8, ctx)), BitVecVal(0xABAB, 16, ctx)),
        Eq(SRem(BitVecVal(-7, 8, ctx), 3), BitVecVal(-1, 8, ctx)),
        Eq(BVRedAnd(BitVecVal(0xFF, 8, ctx)), BitVecVal(1, 1, ctx)),
        Eq(BVRedOr(BitVecVal(0x00, 8, ctx)), BitVecVal(0, 1, ctx)),
        BVAddNoOverflow(BitVecVal(100, 8, ctx), BitVecVal(20, 8, ctx), True),
        Not(BVAddNoOverflow(BitVecVal(100, 8, ctx), BitVecVal(50, 8, ctx), True)),
        BVAddNoUnderflow(BitVecVal(-50, 8, ctx), BitVecVal(-50, 8, ctx)),
        BVSubNoOverflow(BitVecVal(50, 8, ctx), BitVecVal(-50, 8, ctx)),
        BVSubNoUnderflow(BitVecVal(10, 8, ctx), BitVecVal(5, 8, ctx), False),
        BVMulNoOverflow(BitVecVal(10, 8, ctx), BitVecVal(10, 8, ctx), True),
        BVMulNoUnderflow(BitVecVal(-10, 8, ctx), BitVecVal(10, 8, ctx)),
        BVSDivNoOverflow(BitVecVal(10, 8, ctx), BitVecVal(-1, 8, ctx)),
        BVSNegNoOverflow(BitVecVal(10, 8, ctx)),
    )
    assert_true(s.check().is_sat())
    s.pop()

    # IEEE-754 Floating Point
    var f32 = Float32Sort(ctx)
    var f64 = FloatDouble(ctx)
    _ = Float16Sort(ctx)
    _ = Float128Sort(ctx)
    _ = FPSort(8, 24, ctx)
    var rm = RNE(ctx)
    _ = RNA(ctx)
    _ = RTP(ctx)
    _ = RTN(ctx)
    _ = RTZ(ctx)
    var a = FPVal(Float64(1.5), f64)
    var c = FPVal(Float64(2.5), f64)
    var fs = FPs("fx fy", f64)
    var fx = fs[0]
    s.push()
    s.add(
        fpEQ(fpAdd(rm, a, c), FPVal(4, f64)),
        fpEQ(fpSub(rm, c, a), FPVal(Float64(1.0), f64)),
        fpEQ(fpMul(rm, a, FPVal(2, f64)), FPVal(3, f64)),
        fpEQ(fpDiv(rm, FPVal(3, f64), FPVal(2, f64)), a),
        fpEQ(fpSqrt(rm, FPVal(9, f64)), FPVal(3, f64)),
        fpEQ(fpFMA(rm, a, FPVal(2, f64), FPVal(1, f64)), FPVal(4, f64)),
        fpEQ(fpAbs(fpNeg(a)), a),
        fpEQ(fpMin(a, c), a),
        fpEQ(fpMax(a, c), c),
        fpEQ(fpRoundToIntegral(rm, a), FPVal(2, f64)),
        fpLT(a, c),
        fpLEQ(a, c),
        fpGT(c, a),
        fpGEQ(c, a),
        fpNEQ(a, c),
        fpIsNaN(fpNaN(f64)),
        fpIsInf(fpPlusInfinity(f64)),
        fpIsInf(fpMinusInfinity(f64)),
        fpIsZero(fpPlusZero(f64)),
        fpIsZero(fpMinusZero(f64)),
        fpIsNormal(a),
        fpIsPositive(a),
        fpIsNegative(fpNeg(a)),
        Not(fpIsSubnormal(a)),
        Eq(fpToReal(a), Q(3, 2, ctx)),
        fpEQ(fpToFP(rm, FPVal(Float32(1.5), f32), f64), a),
        fpEQ(fpRealToFP(rm, Q(3, 2, ctx), f64), a),
        fpEQ(fpSignedToFP(rm, BitVecVal(-3, 32, ctx), f64), FPVal(-3, f64)),
        fpEQ(fpUnsignedToFP(rm, BitVecVal(3, 32, ctx), f64), FPVal(3, f64)),
        fpEQ(fpBVToFP(fpToIEEEBV(a), f64), a),
        Eq(fpToSBV(rm, FPVal(-3, f64), 32), BitVecVal(-3, 32, ctx)),
        Eq(fpToUBV(rm, FPVal(3, f64), 32), BitVecVal(3, 32, ctx)),
        fpEQ(fpRem(FPVal(5, f64), FPVal(2, f64)), FPVal(1, f64)),
        fpEQ(fx, a),
    )
    assert_true(s.check().is_sat())
    s.pop()

    # Self-recursive Datatype: IntList = nil | cons(head: Int, tail: IntList)
    var dt = Datatype("IntList", ctx)
    dt.declare("nil")
    var cons_fields: List[String] = ["head", "tail"]
    var cons_sorts: List[Optional[Sort]] = [Optional[Sort](IntSort(ctx)), Optional[Sort](None)]
    dt.declare("cons", cons_fields, cons_sorts)
    var list_dt = dt.create()
    var nil_val = list_dt.constructor("nil")()
    var cons = list_dt.constructor("cons")
    var is_cons = list_dt.recognizer("cons")
    var head = list_dt.accessor("cons", "head")
    var lst = cons(IntVal(42, ctx), nil_val)
    s.push()
    s.add(is_cons(lst), Eq(head(lst), 42))
    assert_true(s.check().is_sat())
    s.pop()

    # EnumSort
    var color_names: List[String] = ["red", "green", "blue"]
    var enum_res = EnumSort("Color", color_names, ctx)
    var cvar = Const("c", enum_res[0])
    s.push()
    s.add(Ne(cvar, enum_res[1][0]), Ne(cvar, enum_res[1][1]), Ne(cvar, enum_res[1][2]))
    assert_true(s.check().is_unsat())
    s.pop()

    # TupleSort
    var tnames: List[String] = ["fst", "snd"]
    var tsorts: List[Sort] = [IntSort(ctx), RealSort(ctx)]
    var tup = TupleSort("Pair", tnames, tsorts, ctx)
    var pval = tup[1](IntVal(7, ctx), Q(1, 2, ctx))
    s.push()
    s.add(Eq(tup[2][0](pval), 7), Eq(tup[2][1](pval), Rational(1, 2)))
    assert_true(s.check().is_sat())
    s.pop()

    # RecFunction + RecAddDefinition: fact(n)
    var fact = RecFunction("fact", IntSort(ctx), IntSort(ctx))
    var k = IntVar("k", ctx)
    RecAddDefinition(fact, k, If(k <= 1, IntVal(1, ctx), k * fact(k - 1)))
    s.push()
    s.add(Ne(fact(IntVal(4, ctx)), 24))
    assert_true(s.check().is_unsat())
    s.pop()


def main() raises:
    TestSuite.discover_tests[__functions_in_module()]().run()
