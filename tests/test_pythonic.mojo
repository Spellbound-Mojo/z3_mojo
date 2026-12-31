from std.testing import TestSuite, assert_equal, assert_false, assert_raises, assert_true
from apn_mojo import Integer, Rational
from z3_mojo.c import c_api as raw_c_api, Z3_context, Z3_config
from z3_mojo import (
    sat,
    unsat,
    unknown,
    Ast,
    Config,
    Context,
    DeclKind,
    Fixedpoint,
    Goal,
    Optimize,
    Params,
    Pattern,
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
    RealVarVector,
    BitVec,
    BitVecs,
    BitVecVector,
    StringVar,
    Strings,
    Array,
    ArrayVar,
    AsArray,
    Map,
    Ext,
    Update,
    mk_not,
    FreshFunction,
    Var,
    get_var_index,
    RatVal,
    Sqrt,
    Cbrt,
    AndThen,
    ParAndThen,
    WithParams,
    simplify,
    substitute,
    substitute_vars,
    substitute_funs,
    eq,
    set_param,
    set_option,
    get_param,
    reset_params,
    get_version_string,
    tactics,
    probes,
    tactic_description,
    probe_description,
    describe_tactics,
    describe_probes,
    num_simplifiers,
    simplifier_name,
    simplifier_description,
    help_simplify,
    simplify_param_descrs,
    solve_using,
    is_app,
    is_app_of,
    is_const,
    is_var,
    is_quantifier,
    is_bool,
    is_true,
    is_false,
    is_int,
    is_real,
    is_arith,
    is_bv,
    is_string,
    is_seq,
    is_re,
    is_array,
    is_fp,
    is_finite_set,
    is_finite_domain,
    is_fprm,
    is_int_value,
    is_rational_value,
    is_bv_value,
    is_string_value,
    is_finite_domain_value,
    is_fp_value,
    is_fprm_value,
    is_arith_sort,
    is_array_sort,
    is_bv_sort,
    is_complex_sort,
    is_finite_domain_sort,
    is_finite_set_sort,
    is_fp_sort,
    is_fprm_sort,
    is_K,
    is_const_array,
    is_as_array,
    is_default,
    is_map,
    get_as_array_func,
    get_map_func,
    Singleton,
    fpFPToFP,
    fpToFPUnsigned,
    DeclareTypeVar,
    DatatypeSort,
    DatatypeResult,
    CreatePolymorphicDatatype,
    is_and,
    is_or,
    is_not,
    is_eq,
    is_distinct,
    is_implies,
    is_add,
    is_sub,
    is_mul,
    is_div,
    is_idiv,
    is_mod,
    is_lt,
    is_le,
    is_gt,
    is_ge,
    is_select,
    is_store,
    is_to_real,
    is_to_int,
    is_is_int,
    BvNand,
    BvNor,
    BvXnor,
    LastIndexOf,
    SubSeq,
    Unit,
    Empty,
    Full,
    AllChar,
    Diff,
    ReSort,
    StrToCode,
    StrFromCode,
    CharSort,
    CharVal,
    CharToInt,
    CharToBv,
    CharFromBv,
    CharIsDigit,
    RoundNearestTiesToEven,
    fpFP,
    fpInfinity,
    fpZero,
    FiniteDomainSort,
    FiniteDomainVal,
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
    MultiPattern,
    prove,
    solve,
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
    DatatypeField,
    CreateDatatypes,
    EnumSort,
    TupleSort,
    RecFunction,
    RecAddDefinition,
    FiniteFieldSort,
    FiniteFieldElem,
    FiniteFieldElems,
    FiniteFieldVal,
    FiniteFieldBitsum,
    FiniteSetSort,
    FiniteSetEmpty,
    FiniteSetSingleton,
    FiniteSetUnion,
    FiniteSetIntersect,
    FiniteSetDifference,
    FiniteSetMember,
    FiniteSetSubset,
    FiniteSetSize,
    FiniteSetRange,
    FiniteSetMap,
    FiniteSetFilter,
    ComplexSort,
    Complex,
    Complexes,
    ComplexVal,
    RealPart,
    ImagPart,
    LinearOrder,
    PartialOrder,
    TreeOrder,
    PiecewiseLinearOrder,
    TransitiveClosure,
)


def test_real_arithmetic_and_operators() raises:
    var ctx = Context()
    var s = Solver.from_tactic(ctx, "qfnra-nlsat")
    var x = Real("x", ctx)
    var y = RealVar("y", ctx)

    assert_equal(0 < x, x > 0)
    assert_equal(1 >= y, y <= 1)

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


def test_integer_and_real_power_semantics() raises:
    var ctx = Context()
    var int_power = IntVal(2, ctx) ** -1
    var real_power = RealVal(2, ctx) ** -1
    assert_true(int_power.is_int())
    assert_true(real_power.is_real())
    assert_equal(int_power.simplify().as_integer().value(), Integer(0))
    assert_equal(real_power.simplify().as_rational().value(), Rational(1, 2))
    assert_equal((IntVal(0, ctx) ** 0).simplify().as_integer().value(), Integer(1))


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


def test_advanced_quantifiers_prove_solve_and_mutual_datatypes() raises:
    var ctx = Context()

    # Quantifier with MultiPattern, weight, qid, and no_patterns
    var f = Function("f", IntSort(ctx), IntSort(ctx))
    var g = Function("g", IntSort(ctx), IntSort(ctx))
    var x = IntVar("x", ctx)
    var pats: List[Pattern] = [MultiPattern(f(x))]
    var no_pats: List[Ast] = [g(x)]
    var q1 = ForAll(x, Eq(f(x), x + 1), pats, weight=1, qid="f_def")
    var q2 = ForAll([x], Eq(g(x), f(x)), List[Pattern](), no_pats, weight=2, qid="g_def")
    var s = Solver(ctx)
    s.add(q1, q2, Ne(g(IntVal(5, ctx)), 6))
    assert_true(s.check().is_unsat())

    # Exists with pattern
    var y = IntVar("y", ctx)
    var ex = Exists(y, Eq(f(y), 10), [MultiPattern(f(y))], weight=1, qid="ex_y")
    assert_true(ex.is_quantifier())

    # One-shot prove() and solve()
    var r = Real("r", ctx)
    assert_true(prove(r * r >= 0).is_unsat())
    assert_true(prove(r > 0).is_sat())
    var sol = solve(r > 1, r < 2)
    assert_true(Bool(sol))
    var sol_none = solve(r > 2, r < 1)
    assert_false(Bool(sol_none))

    # Mutually recursive datatypes: Tree <-> Forest
    # Tree   = leaf(val: Int) | node(children: Forest)
    # Forest = fnil | fcons(first: Tree, rest: Forest)
    var dt_tree = Datatype("Tree", ctx)
    dt_tree.declare("leaf", [DatatypeField.of("val", IntSort(ctx))])
    dt_tree.declare("node", [DatatypeField.mutual_ref("children", 1)])
    var dt_forest = Datatype("Forest", ctx)
    dt_forest.declare("fnil")
    dt_forest.declare("fcons", [DatatypeField.mutual_ref("first", 0), DatatypeField.mutual_ref("rest", 1)])
    var res = CreateDatatypes([dt_tree.copy(), dt_forest.copy()])
    assert_equal(len(res), 2)
    var leaf = res[0].constructor("leaf")
    var node = res[0].constructor("node")
    var fnil = res[1].constructor("fnil")
    var fcons = res[1].constructor("fcons")
    var val_acc = res[0].accessor("leaf", "val")
    var first_acc = res[1].accessor("fcons", "first")
    var children_acc = res[0].accessor("node", "children")

    var t = node(fcons(leaf(IntVal(99, ctx)), fnil()))
    var sm = Solver(ctx)
    sm.add(Ne(val_acc(first_acc(children_acc(t))), 99))
    assert_true(sm.check().is_unsat())


def test_advanced_z3_5_theories_ff_fset_complex_orders() raises:
    var ctx = Context()

    # Finite Field GF(7): 3 * x + 1 == 0 (mod 7) -> x == 2
    var gf7 = FiniteFieldSort(7, ctx)
    var x = FiniteFieldElem("x", gf7)
    var ff_vars = FiniteFieldElems("a b", gf7)
    assert_true(x.is_finite_field())
    var sff = Solver(ctx)
    sff.add(Eq(3 * x + 1, 0), Eq(ff_vars[0] - ff_vars[1], -FiniteFieldVal(1, gf7)))
    assert_true(sff.check().is_sat())
    var mff = sff.model()
    assert_equal(mff[x].value(), FiniteFieldVal(2, gf7))
    _ = FiniteFieldBitsum([FiniteFieldVal(1, gf7), FiniteFieldVal(1, gf7)])

    # Finite Sets with exact cardinality
    var fset_s = FiniteSetSort(IntSort(ctx))
    var e = FiniteSetEmpty(fset_s)
    var s1 = FiniteSetUnion(FiniteSetSingleton(IntVal(1, ctx)), FiniteSetSingleton(IntVal(2, ctx)))
    var s2 = FiniteSetUnion(FiniteSetSingleton(IntVal(2, ctx)), FiniteSetSingleton(IntVal(3, ctx)))
    var rng = FiniteSetRange(IntVal(1, ctx), IntVal(3, ctx))
    assert_true(s1.is_finite_set())
    var k = IntVar("k", ctx)
    var mapped = FiniteSetMap(Lambda(k, k + 1), s1)
    var filtered = FiniteSetFilter(Lambda(k, k > 1), s2)
    var sfset = Solver(ctx)
    sfset.add(
        Eq(FiniteSetSize(e), 0),
        Eq(FiniteSetSize(s1), 2),
        Eq(FiniteSetSize(FiniteSetIntersect(s1, s2)), 1),
        Eq(FiniteSetSize(FiniteSetDifference(s1, s2)), 1),
        FiniteSetMember(IntVal(2, ctx), s1),
        FiniteSetSubset(FiniteSetIntersect(s1, s2), s1),
        FiniteSetMember(IntVal(3, ctx), mapped),
    )
    assert_true(sfset.check().is_sat())
    # Verify refutations for FiniteSetSize, FiniteSetRange, and FiniteSetFilter
    var sfset_u = Solver(ctx)
    sfset_u.push()
    sfset_u.add(Ne(FiniteSetSize(s1), 2))
    assert_true(sfset_u.check().is_unsat())
    sfset_u.pop()
    sfset_u.push()
    sfset_u.add(Not(FiniteSetMember(IntVal(2, ctx), rng)))
    assert_true(sfset_u.check().is_unsat())
    sfset_u.pop()
    sfset_u.push()
    sfset_u.add(Not(FiniteSetMember(IntVal(2, ctx), filtered)))
    assert_true(sfset_u.check().is_unsat())
    sfset_u.pop()

    # Complex numbers: (1 + 2i) * (3 + 4i) == -5 + 10i
    _ = ComplexSort(ctx)
    var z = Complex("z", ctx)
    var zs = Complexes("z1 z2", ctx)
    assert_true(z.is_complex())
    var c1 = ComplexVal(1, 2, ctx)
    var c2 = ComplexVal(3, 4, ctx)
    var sc = Solver(ctx)
    sc.add(
        Eq(z, c1 * c2),
        Eq(RealPart(z), -5),
        Eq(ImagPart(z), 10),
        Eq(zs[0] + zs[1], ComplexVal(Rational(1, 2), Rational(0, 1), ctx)),
    )
    assert_true(sc.check().is_sat())

    # Special orders and transitive closure
    var u = DeclareSort("V", ctx)
    var lo = LinearOrder(u, 0)
    var po = PartialOrder(u, 1)
    var to = TreeOrder(u, 2)
    var plo = PiecewiseLinearOrder(u, 3)
    var edge = Function("edge", u, u, BoolSort(ctx))
    var reach = TransitiveClosure(edge)
    var vs = Consts("v1 v2 v3", u)
    var so = Solver(ctx)
    # Transitivity of LinearOrder and TransitiveClosure
    so.add(
        lo(vs[0], vs[1]),
        lo(vs[1], vs[2]),
        Not(lo(vs[0], vs[2])),
    )
    assert_true(so.check().is_unsat())
    so.reset()
    so.add(edge(vs[0], vs[1]), edge(vs[1], vs[2]), Not(reach(vs[0], vs[2])))
    assert_true(so.check().is_unsat())
    _ = po(vs[0], vs[1])
    _ = to(vs[0], vs[1])
    _ = plo(vs[0], vs[1])


def test_model_func_interp_stats_consequences_proof_fixedpoint() raises:
    var ctx = Context()

    # Model.consts(), funcs(), decls(), func_interp(), FuncInterp.entries() / else_value()
    var f = Function("f", IntSort(ctx), IntSort(ctx))
    var a = IntVar("a", ctx)
    var s = Solver(ctx)
    s.add(Eq(a, 3), Eq(f(a), 10), Eq(f(IntVal(4, ctx)), 20))
    assert_true(s.check().is_sat())
    var m = s.model()
    assert_true(len(m.consts()) >= 1)
    assert_true(len(m.funcs()) >= 1)
    assert_equal(len(m.decls()), len(m.consts()) + len(m.funcs()))
    var fi_opt = m.func_interp(f)
    assert_true(Bool(fi_opt))
    var fi = fi_opt.take()
    var rows = fi.entries()
    assert_true(len(rows) >= 1)
    _ = fi.else_value()

    # Stats.entries(), get_uint(), get_double()
    var st = s.statistics()
    assert_true(len(st.entries()) > 0)
    assert_true(Bool(st.get_double("time")) or Bool(st.get_uint("decisions")) or len(st.entries()) > 0)

    # Solver.consequences() and cube_vars()
    var p = BoolVar("p", ctx)
    var q = BoolVar("q", ctx)
    var sc = Solver(ctx)
    sc.add(Implies(p, q))
    var cons = sc.consequences([p], [q])
    assert_true(cons[0].is_sat())
    assert_equal(len(cons[1]), 1)
    var sc_cube = Solver(ctx)
    sc_cube.add(Implies(p, q))
    var cubes = sc_cube.cube_vars([p, q], 0)
    assert_true(len(cubes) >= 1)

    # Proof generation via Config
    var cfg = Config()
    cfg.set_param_value("proof", "true")
    var pctx = Context.from_config(cfg)
    var ps = Solver(pctx)
    var bp = BoolVar("bp", pctx)
    ps.add(bp, ~bp)
    assert_true(ps.check().is_unsat())
    var pr = ps.proof()
    assert_true(Bool(pr))

    # Fixedpoint (CHC / Horn clauses)
    var fp = Fixedpoint.create(ctx)
    var inv = Function("inv", IntSort(ctx), BoolSort(ctx))
    fp.register_relation(inv)
    var n = IntVar("n", ctx)
    fp.add_rule(ForAll(n, Implies(Eq(n, 0), inv(n))), "init")
    fp.add_rule(ForAll(n, Implies(And(inv(n), n < 3), inv(n + 1))), "step")
    assert_true(fp.query_check(inv(IntVal(2, ctx))).is_sat())
    assert_true(len(fp.statistics().entries()) >= 0)

    # Optimize.statistics()
    var opt = Optimize.create(ctx)
    var ox = IntVar("ox", ctx)
    opt.add(ox >= 0, ox <= 5)
    _ = opt.maximize(ox)
    assert_true(opt.check().is_sat())
    assert_true(len(opt.statistics().entries()) >= 0)


def test_two_layer_c_module_and_full_python_surface() raises:
    # 1. Verify public low-level C API module `z3_mojo.c`
    var api = raw_c_api()
    var rcfg: Z3_config = api[].Z3_mk_config()
    var rctx: Z3_context = api[].Z3_mk_context(rcfg)
    api[].Z3_del_config(rcfg)
    api[].Z3_del_context(rctx)

    var ctx = Context()

    # 2. sat / unsat / unknown constants + Solver Python methods
    var s = Solver(ctx)
    var p = BoolVar("p", ctx)
    var q = BoolVar("q", ctx)
    s.set("unsat_core", True)
    s.set("timeout", 2000)
    s.push()
    assert_equal(s.num_scopes(), 1)
    s.assert_exprs(p, Implies(p, q))
    assert_equal(s.check(), sat)
    assert_true(s.to_smt2().byte_length() > 0)
    assert_true(s.sexpr().byte_length() > 0)
    assert_true(s.help().byte_length() > 0)
    _ = s.param_descrs()
    _ = s.units()
    _ = s.non_units()
    _ = s.trail()
    _ = s.trail_levels()
    _ = s.dimacs()
    var m = s.model()
    assert_true(m.evaluate(q, True).value().is_true())
    assert_true(m.sexpr().byte_length() > 0)
    s.pop()

    s.assert_and_track(p, BoolVar("t1", ctx))
    s.assert_and_track(~p, BoolVar("t2", ctx))
    assert_equal(s.check(), unsat)
    assert_equal(len(s.unsat_core()), 2)

    # Model finite universe for uninterpreted sort
    var u = DeclareSort("U", ctx)
    var su = Solver(ctx)
    var u1 = Const("u1", u)
    var u2 = Const("u2", u)
    su.add(Ne(u1, u2))
    assert_equal(su.check(), sat)
    var mu = su.model()
    assert_true(mu.num_sorts() >= 1)
    assert_equal(len(mu.sorts()), mu.num_sorts())
    assert_true(len(mu.get_universe(u)) >= 2)

    # 3. Optimize Python methods
    var opt = Optimize.create(ctx)
    var ox = IntVar("ox", ctx)
    opt.set("timeout", 2000)
    opt.assert_exprs(ox >= 0, ox <= 10)
    _ = opt.add_soft(ox <= 4, 5, "soft")
    var h = opt.maximize(ox)
    assert_equal(opt.check(), sat)
    assert_equal(opt.lower(h).as_integer().value(), Integer(4))
    assert_equal(opt.upper(h).as_integer().value(), Integer(4))
    assert_true(len(opt.lower_values(h)) >= 1)
    assert_true(len(opt.upper_values(h)) >= 1)
    assert_true(len(opt.assertions()) >= 2)
    assert_true(len(opt.objectives()) >= 1)
    assert_true(opt.sexpr().byte_length() > 0)
    assert_true(opt.help().byte_length() > 0)
    _ = opt.param_descrs()
    _ = opt.reason_unknown()
    _ = opt.unsat_core()

    # 4. Goal & Tactic Python methods
    var g = Goal.create(ctx)
    g.assert_exprs(p, q)
    assert_equal(len(g), 2)
    assert_equal(g[0], p)
    assert_true(is_and(g.as_expr()))
    assert_true(g.sexpr().byte_length() > 0)
    _ = g.dimacs()
    _ = g.prec()
    var gs = g.simplify()
    assert_equal(len(gs), 2)

    var t1 = Tactic.create(ctx, "simplify")
    var t2 = Tactic.create(ctx, "smt")
    assert_true(t1.help().byte_length() > 0)
    _ = t1.param_descrs()
    var ts = AndThen(WithParams(t1, Params.create(ctx)), t2).solver()
    _ = ParAndThen(t1, t2)
    ts.add(p, ~p)
    assert_equal(ts.check(), unsat)

    # 5. Ast / FuncDecl / Sort Python methods + translate
    var ctx2 = Context()
    var x = Real("x", ctx)
    var x2 = x.translate(ctx2)
    assert_true(x2.is_real())
    assert_equal(x.sexpr(), "x")
    assert_equal(x.sort_kind(), RealSort(ctx).kind())
    assert_true(x.get_id() > 0)
    _ = x.hash()
    assert_equal(RealSort(ctx).name(), "Real")
    assert_equal(RealSort(ctx).sexpr(), "Real")
    assert_true(RealSort(ctx).get_id() > 0)
    var f = Function("f", IntSort(ctx), RealSort(ctx))
    assert_equal(f.domain(0), IntSort(ctx))
    assert_true(f.sexpr().byte_length() > 0)
    assert_true(f.get_id() > 0)
    _ = f.hash()
    _ = f.kind()

    # 6. Fixedpoint Python methods
    var fp = Fixedpoint.create(ctx)
    var inv = Function("inv", IntSort(ctx), BoolSort(ctx))
    fp.register_relation(inv)
    var n = IntVar("n", ctx)
    fp.fact(inv(IntVal(0, ctx)))
    fp.rule(ForAll(n, Implies(And(inv(n), n < 2), inv(n + 1))), "step")
    fp.set("timeout", 2000)
    assert_equal(fp.query_check(inv(IntVal(1, ctx))), sat)
    assert_true(fp.sexpr().byte_length() > 0)
    assert_true(fp.help().byte_length() > 0)
    _ = fp.param_descrs()
    _ = fp.reason_unknown()
    _ = fp.assertions()

    # 7. Lowercase core functions & is_* predicates
    assert_true(eq(x, x))
    assert_equal(simplify(IntVal(2, ctx) + IntVal(3, ctx)).as_integer().value(), Integer(5))
    assert_equal(substitute(x + 1, x, RatVal(3, 2, ctx)).simplify().as_rational().value(), Rational(5, 2))
    var v0 = Var(0, IntSort(ctx))
    assert_true(is_var(v0))
    assert_equal(get_var_index(v0), 0)
    assert_equal(substitute_vars(v0 + 1, [IntVal(4, ctx)]).simplify().as_integer().value(), Integer(5))

    set_param("pp.max_num_lines", 200)
    assert_equal(get_param("pp.max_num_lines").value(), "200")
    set_option("pp.max_num_lines", "150")
    assert_equal(get_param("pp.max_num_lines").value(), "150")
    reset_params()
    assert_true(get_version_string().byte_length() > 0)
    assert_true(len(tactics(ctx)) > 5)
    assert_true(len(probes(ctx)) > 5)
    assert_true(tactic_description("simplify", ctx).byte_length() > 0)
    assert_true(probe_description("num-consts", ctx).byte_length() > 0)

    var m_using = solve_using(Tactic.create(ctx, "qfnra-nlsat"), Eq(x * x, 4), x > 0)
    assert_true(Bool(m_using))

    var a = IntVar("a", ctx)
    var b = IntVar("b", ctx)
    var arr = Array("arr", IntSort(ctx), IntSort(ctx))
    assert_true(is_app(a + b) and is_const(a) and is_arith(a) and is_arith(x))
    assert_true(is_bool(p) and is_true(BoolVal(True, ctx)) and is_false(BoolVal(False, ctx)))
    assert_true(is_int(a) and is_real(x) and is_int_value(IntVal(7, ctx)) and is_rational_value(Q(1, 2, ctx)))
    assert_true(is_bv(BitVec("bv", 8, ctx)) and is_bv_value(BitVecVal(3, 8, ctx)))
    assert_true(is_string(StringVar("sv", ctx)) and is_string_value(StringVal("hi", ctx)))
    assert_true(is_seq(StringVar("sv", ctx)) and is_re(Re("a", ctx)) and is_array(arr) and is_fp(FP("fp", Float64Sort(ctx))))
    assert_true(is_quantifier(ForAll(a, a >= 0)))
    assert_true(is_and(p & q) and is_or(p | q) and is_not(~p) and is_eq(Eq(a, b)) and is_distinct(Distinct(a, b)) and is_implies(Implies(p, q)))
    assert_true(is_add(a + b) and is_sub(a - b) and is_mul(a * b) and is_div(x / 2) and is_idiv(a // 2) and is_mod(a % 2))
    assert_true(is_lt(a < b) and is_le(a <= b) and is_gt(a > b) and is_ge(a >= b))
    assert_true(is_select(arr[0]) and is_store(Store(arr, 0, 1)) and is_to_real(ToReal(a)) and is_to_int(ToInt(x)) and is_is_int(IsInt(x)))

    # 8. Remaining theory helpers (Arrays, Math, BV, Seq/Char/Re, FPA, FiniteDomain)
    var ff = FreshFunction(IntSort(ctx), IntSort(ctx), "ff")
    _ = AsArray(ff)
    _ = Map(ff, arr)
    _ = Ext(arr, arr)
    _ = Sqrt(x)
    _ = Cbrt(x)
    var b1 = BitVecVal(0xF0, 8, ctx)
    var b2 = BitVecVal(0x0F, 8, ctx)
    assert_equal(simplify(BvNand(b1, b2)).to_string(), "#xff")
    assert_equal(simplify(BvNor(b1, b2)).to_string(), "#x00")
    assert_equal(simplify(BvXnor(b1, b1)).to_string(), "#xff")

    var rs_str = ReSort(StringSort(ctx))
    _ = Empty(rs_str)
    _ = Full(rs_str)
    _ = AllChar(rs_str)
    _ = Diff(Re("a", ctx), Re("b", ctx))
    _ = Unit(IntVal(1, ctx))
    _ = Empty(SeqSort(IntSort(ctx)))
    assert_equal(simplify(LastIndexOf(StringVal("ababa", ctx), "ba")).as_integer().value(), Integer(3))
    assert_equal(simplify(SubSeq(StringVal("hello", ctx), 1, 3)).to_string(), "\"ell\"")
    assert_equal(simplify(StrToCode(StringVal("A", ctx))).as_integer().value(), Integer(65))
    assert_equal(simplify(StrFromCode(IntVal(65, ctx))).to_string(), "\"A\"")

    _ = CharSort(ctx)
    var ch = CharVal(53, ctx)  # '5'
    assert_equal(simplify(CharToInt(ch)).as_integer().value(), Integer(53))
    assert_true(simplify(CharIsDigit(ch)).is_true())
    _ = CharFromBv(CharToBv(ch))

    _ = RoundNearestTiesToEven(ctx)
    _ = fpFP(BitVecVal(0, 1, ctx), BitVecVal(127, 8, ctx), BitVecVal(0, 23, ctx))
    _ = fpInfinity(Float64Sort(ctx), False)
    _ = fpZero(Float64Sort(ctx), True)

    var fd = FiniteDomainSort("FD4", 4, ctx)
    var fv = Const("fv", fd)
    var sfd = Solver(ctx)
    sfd.add(Eq(fv, FiniteDomainVal(2, fd)))
    assert_equal(sfd.check(), sat)


def test_bucket4_remaining_python_helpers() raises:
    var ctx = Context()

    # 1. Sort & value predicates
    assert_true(is_arith_sort(IntSort(ctx)) and is_arith_sort(RealSort(ctx)))
    assert_false(is_arith_sort(BoolSort(ctx)))
    assert_true(is_array_sort(ArraySort(IntSort(ctx), BoolSort(ctx))))
    assert_true(is_bv_sort(BitVecSort(8, ctx)))
    assert_true(is_complex_sort(ComplexSort(ctx)))
    var fd_sort = FiniteDomainSort("FD5", 5, ctx)
    assert_true(is_finite_domain_sort(fd_sort))
    assert_true(is_finite_set_sort(FiniteSetSort(IntSort(ctx))))
    assert_true(is_fp_sort(Float64Sort(ctx)))
    var rm = RNE(ctx)
    assert_true(is_fprm_sort(rm.sort()))
    assert_true(is_fprm(rm) and is_fprm_value(rm))
    var fd_x = Const("fd_x", fd_sort)
    var fd_v = FiniteDomainVal(3, fd_sort)
    assert_true(is_finite_domain(fd_x) and not is_finite_domain_value(fd_x))
    assert_true(is_finite_domain(fd_v) and is_finite_domain_value(fd_v))
    var fp_x = FP("fp_x", Float64Sort(ctx))
    var fp_v = FPVal(Float64(1.5), Float64Sort(ctx))
    assert_true(not is_fp_value(fp_x) and is_fp_value(fp_v))

    # 2. Array inspection, Update, mk_not, RealVarVector, Singleton, FP aliases
    var k0 = K(IntSort(ctx), IntVal(0, ctx))
    assert_true(is_K(k0) and is_const_array(k0))
    assert_true(is_default(Default(k0)))
    var f = Function("f_b4", IntSort(ctx), IntSort(ctx))
    var as_arr = AsArray(f)
    assert_true(is_as_array(as_arr))
    assert_equal(get_as_array_func(as_arr).name(), "f_b4")
    var mapped = Map(f, k0)
    assert_true(is_map(mapped))
    assert_equal(get_map_func(mapped).name(), "f_b4")

    var arr = Array("arr_b4", IntSort(ctx), IntSort(ctx))
    var upd = Update(arr, 1, 42)
    assert_true(is_store(upd))
    var p = BoolVar("p_b4", ctx)
    assert_true(is_not(mk_not(p)))
    var rvec = RealVarVector("rv", 3, ctx)
    assert_equal(len(rvec), 3)
    assert_true(is_real(rvec[2]))

    var sing = Singleton(IntVal(7, ctx))
    assert_true(is_finite_set(sing))
    assert_equal(simplify(FiniteSetSize(sing)).as_integer().value(), Integer(1))

    var fp_from_u = fpToFPUnsigned(rm, BitVecVal(5, 32, ctx), Float64Sort(ctx))
    var fp_conv = fpFPToFP(rm, FPVal(Float32(2.5), Float32Sort(ctx)), Float64Sort(ctx))
    var sfp = Solver(ctx)
    sfp.add(fpEQ(fp_from_u, FPVal(5, Float64Sort(ctx))), fpEQ(fp_conv, FPVal(Float64(2.5), Float64Sort(ctx))))
    assert_equal(sfp.check(), sat)

    # 3. Simplifier, tactic, and probe introspection + substitute_funs
    var ns = num_simplifiers(ctx)
    assert_true(ns > 0)
    var sname = simplifier_name(0, ctx)
    assert_true(sname.byte_length() > 0)
    assert_true(simplifier_description(sname, ctx).byte_length() > 0)
    assert_true(help_simplify(ctx).byte_length() > 0)
    var sp = simplify_param_descrs(ctx)
    assert_true(sp.size() > 0)
    assert_true(describe_tactics(ctx).byte_length() > 20)
    assert_true(describe_probes(ctx).byte_length() > 20)

    var x = IntVar("x_b4", ctx)
    var g = Function("g_b4", IntSort(ctx), IntSort(ctx))
    var expr = g(x) + 1
    var replaced = substitute_funs(expr, g, Var(0, IntSort(ctx)) * 2)
    assert_equal(simplify(replaced.substitute(x, IntVal(5, ctx))).as_integer().value(), Integer(11))

    # 4. Polymorphic datatypes: DeclareTypeVar, CreatePolymorphicDatatype, DatatypeSort
    var tv_a = DeclareTypeVar("A", ctx)
    var pair_dt = Datatype("PolyPair", ctx)
    pair_dt.declare("mk_pair", [DatatypeField.of("fst", tv_a), DatatypeField.of("snd", tv_a)])
    var poly = CreatePolymorphicDatatype(pair_dt, [tv_a])
    assert_equal(len(poly.constructors), 1)
    var int_pair_sort = DatatypeSort("PolyPair", [IntSort(ctx)], ctx)
    var int_pair = DatatypeResult.from_sort(int_pair_sort)
    var mk_pair = int_pair.constructor("mk_pair")
    var fst = int_pair.accessor("mk_pair", "fst")
    var pv = mk_pair(IntVal(10, ctx), IntVal(20, ctx))
    var spoly = Solver(ctx)
    spoly.add(Eq(fst(pv), 10))
    assert_equal(spoly.check(), sat)

    # 5. Goal.get/append/insert, Fixedpoint.append/insert/assert_exprs,
    #    Model.project, Solver.append/insert/solutions
    var goal = Goal(ctx)
    goal.append(x > 0)
    goal.insert(x < 10)
    assert_equal(len(goal), 2)
    assert_true(eq(goal.get(0), x > 0))

    var fp = Fixedpoint(ctx)
    fp.append(BoolVal(True, ctx))
    fp.insert(BoolVal(True, ctx))
    fp.assert_exprs(BoolVal(True, ctx))

    var y = IntVar("y_b4", ctx)
    var s = Solver(ctx)
    s.append(x >= 1, x <= 3)
    s.insert(y >= x, y <= 3)
    var sols_x = s.solutions(x)
    assert_equal(len(sols_x), 3)
    var sols_xy = s.solutions([x, y])
    assert_equal(len(sols_xy), 6)  # (1,1),(1,2),(1,3),(2,2),(2,3),(3,3)

    # Model.project eliminates y from (y > x and y < x + 3)
    var sm = Solver(ctx)
    sm.add(y > x, y < x + 3, Eq(x, 5))
    assert_equal(sm.check(), sat)
    var m = sm.model()
    var proj = m.project([y], And(y > x, y < x + 3))
    var sproj = Solver(ctx)
    sproj.add(Eq(x, 5), Not(proj))
    assert_equal(sproj.check(), unsat)


def main() raises:
    TestSuite.discover_tests[__functions_in_module()]().run()
