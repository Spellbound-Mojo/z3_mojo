"""Tutorial Part 3: Theories in Practice — BitVectors, FPA, Strings, Arrays, Datatypes, Z3 5.x."""

from std.testing import assert_equal, assert_true
from apn_mojo import Integer
from z3_mojo import (
    sat,
    unsat,
    And,
    Array,
    BVAddNoOverflow,
    BitVec,
    BitVecVal,
    Concat,
    Context,
    CreatePolymorphicDatatype,
    Datatype,
    DatatypeField,
    DatatypeResult,
    DatatypeSort,
    DeclareTypeVar,
    Eq,
    FP,
    FiniteFieldElem,
    FiniteFieldSort,
    FiniteFieldVal,
    FiniteSetMember,
    FiniteSetSize,
    FiniteSetUnion,
    Float32Sort,
    InRe,
    IntSort,
    IntVal,
    IntVar,
    K,
    Lambda,
    Length,
    Loop,
    Ne,
    Not,
    RNE,
    Range,
    Re,
    Singleton,
    Solver,
    SolverFor,
    Store,
    StrToInt,
    StringVar,
    SubString,
    ULE,
    fpAdd,
    fpEQ,
    fpIsInf,
    fpIsNaN,
)


def main() raises:
    var ctx = Context()

    # 1. BitVectors: verify a bit-twiddling overflow check
    var s_bv = Solver(ctx)
    var a = BitVec("a", 8, ctx)
    var b = BitVec("b", 8, ctx)
    # Prove: if unsigned a <= 100 and b <= 100, then a + b never overflows 8-bit unsigned.
    s_bv.add(ULE(a, BitVecVal(100, 8, ctx)), ULE(b, BitVecVal(100, 8, ctx)))
    s_bv.add(Not(BVAddNoOverflow(a, b, False)))
    assert_equal(s_bv.check(), unsat)
    print("BitVector unsigned overflow safety: proved")

    # 2. IEEE-754 Floating Point: find a finite non-associativity counterexample
    var s_fp = Solver(ctx)
    var f32 = Float32Sort(ctx)
    var rm = RNE(ctx)
    var fa = FP("fa", f32)
    var fb = FP("fb", f32)
    var fc = FP("fc", f32)
    var lhs = fpAdd(rm, fpAdd(rm, fa, fb), fc)
    var rhs = fpAdd(rm, fa, fpAdd(rm, fb, fc))
    s_fp.add(
        Not(fpIsNaN(fa)), Not(fpIsInf(fa)),
        Not(fpIsNaN(fb)), Not(fpIsInf(fb)),
        Not(fpIsNaN(fc)), Not(fpIsInf(fc)),
        Not(fpIsNaN(lhs)), Not(fpIsNaN(rhs)),
        Not(fpEQ(lhs, rhs)),
    )
    assert_equal(s_fp.check(), sat)
    var m_fp = s_fp.model()
    print("Float32 non-associativity found: fa =", m_fp[fa].value())

    # 3. Strings & Regex: synthesize an invoice ID matching "INV-[0-9]{4}" with number > 2025
    var s_str = Solver(ctx)
    var code = StringVar("code", ctx)
    var digit = Range("0", "9", ctx)
    var pat = Concat(Re("INV-", ctx), Loop(digit, 4, 4))
    var num_part = SubString(code, 4, 4)
    s_str.add(InRe(code, pat), Eq(Length(code), 8), StrToInt(num_part) > 2025)
    assert_equal(s_str.check(), sat)
    print("Synthesized string:", s_str.model()[code].value())

    # 4. Arrays & Lambda
    var s_arr = Solver(ctx)
    var idx = IntVar("idx", ctx)
    var base = K(IntSort(ctx), IntVal(0, ctx))
    var updated = Store(base, 7, 99)
    var shifted = Lambda(idx, updated[idx] + 1)
    s_arr.add(Ne(shifted[7], 100))
    assert_equal(s_arr.check(), unsat)
    print("Array + Lambda property: proved")

    # 5. Polymorphic Datatype: Pair[A] instantiated at Int
    var tv = DeclareTypeVar("A", ctx)
    var pair_dt = Datatype("Pair", ctx)
    pair_dt.declare("mk_pair", [DatatypeField.of("fst", tv), DatatypeField.of("snd", tv)])
    _ = CreatePolymorphicDatatype(pair_dt, [tv])

    var int_pair = DatatypeResult.from_sort(DatatypeSort("Pair", [IntSort(ctx)], ctx))
    var mk_pair = int_pair.constructor("mk_pair")
    var fst = int_pair.accessor("mk_pair", "fst")
    var snd = int_pair.accessor("mk_pair", "snd")
    var pval = mk_pair(IntVal(10, ctx), IntVal(32, ctx))
    var s_dt = Solver(ctx)
    s_dt.add(Ne(fst(pval) + snd(pval), 42))
    assert_equal(s_dt.check(), unsat)
    print("Polymorphic Pair[Int] check: proved")

    # 6. Z3 5.x: Finite Sets (with exact cardinality) + Finite Field GF(17)
    var s_fs = Solver(ctx)
    var u = FiniteSetUnion(Singleton(IntVal(1, ctx)), Singleton(IntVal(2, ctx)))
    s_fs.add(FiniteSetMember(IntVal(2, ctx), u), Eq(FiniteSetSize(u), 2))
    assert_equal(s_fs.check(), sat)

    var gf17 = FiniteFieldSort(17, ctx)
    var fx = FiniteFieldElem("fx", gf17)
    var s_ff = SolverFor("QF_FF", ctx)
    # Solve fx^2 == 2 (mod 17) -> fx = 6 or 11
    s_ff.add(Eq(fx * fx, FiniteFieldVal(2, gf17)))
    assert_equal(s_ff.check(), sat)
    print("GF(17) root of x^2 = 2:", s_ff.model()[fx].value())
