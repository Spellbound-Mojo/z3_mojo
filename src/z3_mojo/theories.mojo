"""Pythonic theory helpers for Strings/Regex, Arrays/Sets, BitVectors, IEEE-754 FPA, and Datatypes."""

from ._c.ffi import null
from ._c.raw import Z3_sort
from .api import App, Ast, Constructor, Context, FuncDecl, Sort, Symbol
from .pythonic import _check_all_same_ctx, _split_names


# ---------------------------------------------------------------------------
# Strings and regular expressions
# ---------------------------------------------------------------------------


def Length(s: Ast) raises -> Ast:
    """Return the length of String or Seq `s` as an `Int` AST."""
    return s.ctx().mk_seq_length(s)


def Contains(s: Ast, sub: Ast) raises -> Ast:
    """Return a `Bool` formula asserting `s` contains substring/subsequence `sub`."""
    s._check_same_ctx(sub)
    return s.ctx().mk_seq_contains(s, sub)


def Contains(s: Ast, sub: String) raises -> Ast:
    return Contains(s, s.ctx().mk_string(sub))


def PrefixOf(prefix: Ast, s: Ast) raises -> Ast:
    """Return a `Bool` formula asserting `prefix` is a prefix of `s`."""
    prefix._check_same_ctx(s)
    return s.ctx().mk_seq_prefix(prefix, s)


def PrefixOf(prefix: String, s: Ast) raises -> Ast:
    return PrefixOf(s.ctx().mk_string(prefix), s)


def SuffixOf(suffix: Ast, s: Ast) raises -> Ast:
    """Return a `Bool` formula asserting `suffix` is a suffix of `s`."""
    suffix._check_same_ctx(s)
    return s.ctx().mk_seq_suffix(suffix, s)


def SuffixOf(suffix: String, s: Ast) raises -> Ast:
    return SuffixOf(s.ctx().mk_string(suffix), s)


def IndexOf(s: Ast, sub: Ast, offset: Ast) raises -> Ast:
    """Return the first index of `sub` in `s` starting at `offset` (or `-1`)."""
    s._check_same_ctx(sub)
    s._check_same_ctx(offset)
    return s.ctx().mk_seq_index(s, sub, offset)


def IndexOf(s: Ast, sub: Ast, offset: Int = 0) raises -> Ast:
    return IndexOf(s, sub, s.ctx().mk_int(offset))


def IndexOf(s: Ast, sub: String, offset: Int = 0) raises -> Ast:
    var c = s.ctx()
    return IndexOf(s, c.mk_string(sub), c.mk_int(offset))


def SubString(s: Ast, offset: Ast, length: Ast) raises -> Ast:
    """Extract a substring/subsequence of `s` starting at `offset` with `length`."""
    s._check_same_ctx(offset)
    s._check_same_ctx(length)
    return s.ctx().mk_seq_extract(s, offset, length)


def SubString(s: Ast, offset: Int, length: Int) raises -> Ast:
    var c = s.ctx()
    return SubString(s, c.mk_int(offset), c.mk_int(length))


def SubString(s: Ast, offset: Ast, length: Int) raises -> Ast:
    return SubString(s, offset, s.ctx().mk_int(length))


def SubString(s: Ast, offset: Int, length: Ast) raises -> Ast:
    return SubString(s, s.ctx().mk_int(offset), length)


def Replace(s: Ast, src: Ast, dst: Ast) raises -> Ast:
    """Replace the first occurrence of `src` in `s` with `dst`."""
    s._check_same_ctx(src)
    s._check_same_ctx(dst)
    return s.ctx().mk_seq_replace(s, src, dst)


def Replace(s: Ast, src: String, dst: String) raises -> Ast:
    var c = s.ctx()
    return Replace(s, c.mk_string(src), c.mk_string(dst))


def StrToInt(s: Ast) raises -> Ast:
    """Convert non-negative decimal String `s` to `Int` (`-1` if invalid)."""
    return s.ctx().mk_str_to_int(s)


def IntToStr(n: Ast) raises -> Ast:
    """Convert non-negative `Int` `n` to its decimal String representation."""
    return n.ctx().mk_int_to_str(n)


def Re(s: Ast) raises -> Ast:
    """Lift String/Seq AST `s` into a regular expression matching `s`."""
    return s.ctx().mk_seq_to_re(s)


def Re(s: String, ctx: Context) raises -> Ast:
    """Build a regular expression matching literal string `s`."""
    return ctx.mk_seq_to_re(ctx.mk_string(s))


def InRe(s: Ast, re: Ast) raises -> Ast:
    """Return a `Bool` formula asserting String/Seq `s` matches regex `re`."""
    s._check_same_ctx(re)
    return s.ctx().mk_seq_in_re(s, re)


def Union(*res: Ast) raises -> Ast:
    """Regular-expression union `(re.union r1 r2 ...)`."""
    var lst = List[Ast](capacity=len(res))
    for i in range(len(res)):
        lst.append(res[i])
    return Union(lst)


def Union(res: List[Ast]) raises -> Ast:
    """Regular-expression union from a non-empty list of regex ASTs."""
    var c = _check_all_same_ctx(res)
    if len(res) == 1:
        return res[0]
    return c.mk_re_union(res)


def Intersect(*res: Ast) raises -> Ast:
    """Regular-expression intersection `(re.inter r1 r2 ...)`."""
    var lst = List[Ast](capacity=len(res))
    for i in range(len(res)):
        lst.append(res[i])
    return Intersect(lst)


def Intersect(res: List[Ast]) raises -> Ast:
    """Regular-expression intersection from a non-empty list of regex ASTs."""
    var c = _check_all_same_ctx(res)
    if len(res) == 1:
        return res[0]
    return c.mk_re_intersect(res)


def Star(r: Ast) raises -> Ast:
    """Kleene star `r*`."""
    return r.ctx().mk_re_star(r)


def Plus(r: Ast) raises -> Ast:
    """Kleene plus `r+`."""
    return r.ctx().mk_re_plus(r)


def Option(r: Ast) raises -> Ast:
    """Optional regex `r?`."""
    return r.ctx().mk_re_option(r)


def Complement(r: Ast) raises -> Ast:
    """Regular-expression complement `~r`."""
    return r.ctx().mk_re_complement(r)


def Range(lo: Ast, hi: Ast) raises -> Ast:
    """Character-range regex matching characters between single-char strings `lo` and `hi`."""
    lo._check_same_ctx(hi)
    return lo.ctx().mk_re_range(lo, hi)


def Range(lo: String, hi: String, ctx: Context) raises -> Ast:
    """Character-range regex matching characters between `lo` and `hi` (e.g. `Range("a", "z", ctx)`)."""
    return ctx.mk_re_range(ctx.mk_string(lo), ctx.mk_string(hi))


def Loop(r: Ast, lo: Int, hi: Int = 0) raises -> Ast:
    """Bounded regex repetition `r{lo, hi}` (`hi = 0` means unbounded upper limit)."""
    if lo < 0 or hi < 0:
        raise Error("z3_mojo: Loop bounds must be non-negative")
    return r.ctx().mk_re_loop(r, UInt32(lo), UInt32(hi))


# ---------------------------------------------------------------------------
# Arrays and Sets
# ---------------------------------------------------------------------------


def K(domain: Sort, val: Ast) raises -> Ast:
    """Build a constant array mapping every key of `domain` to `val`."""
    return val.ctx().mk_const_array(domain, val)


def Default(arr: Ast) raises -> Ast:
    """Return the default value of an array (when defined)."""
    return arr.ctx().mk_array_default(arr)


def Lambda(bound: Ast, body: Ast) raises -> Ast:
    """Build an array lambda `lambda bound. body`."""
    bound._check_same_ctx(body)
    var c = bound.ctx()
    var apps: List[App] = [c.to_app(bound)]
    return c.mk_lambda_const(apps, body)


def Lambda(bounds: List[Ast], body: Ast) raises -> Ast:
    """Build a multi-variable array lambda over `bounds`."""
    var c = _check_all_same_ctx(bounds)
    bounds[0]._check_same_ctx(body)
    var apps = List[App](capacity=len(bounds))
    for i in range(len(bounds)):
        apps.append(c.to_app(bounds[i]))
    return c.mk_lambda_const(apps, body)


def EmptySet(elem_sort: Sort) raises -> Ast:
    """Create the empty set over `elem_sort`."""
    return elem_sort.ctx().mk_empty_set(elem_sort)


def FullSet(elem_sort: Sort) raises -> Ast:
    """Create the universal (full) set over `elem_sort`."""
    return elem_sort.ctx().mk_full_set(elem_sort)


def SetAdd(s: Ast, elem: Ast) raises -> Ast:
    """Return `s U {elem}`."""
    s._check_same_ctx(elem)
    return s.ctx().mk_set_add(s, elem)


def SetDel(s: Ast, elem: Ast) raises -> Ast:
    """Return `s \\ {elem}`."""
    s._check_same_ctx(elem)
    return s.ctx().mk_set_del(s, elem)


def SetUnion(*sets: Ast) raises -> Ast:
    """Return the union of one or more sets."""
    var lst = List[Ast](capacity=len(sets))
    for i in range(len(sets)):
        lst.append(sets[i])
    return SetUnion(lst)


def SetUnion(sets: List[Ast]) raises -> Ast:
    """Return the union of a non-empty list of sets."""
    var c = _check_all_same_ctx(sets)
    if len(sets) == 1:
        return sets[0]
    return c.mk_set_union(sets)


def SetIntersect(*sets: Ast) raises -> Ast:
    """Return the intersection of one or more sets."""
    var lst = List[Ast](capacity=len(sets))
    for i in range(len(sets)):
        lst.append(sets[i])
    return SetIntersect(lst)


def SetIntersect(sets: List[Ast]) raises -> Ast:
    """Return the intersection of a non-empty list of sets."""
    var c = _check_all_same_ctx(sets)
    if len(sets) == 1:
        return sets[0]
    return c.mk_set_intersect(sets)


def SetDifference(s1: Ast, s2: Ast) raises -> Ast:
    """Return the set difference `s1 \\ s2`."""
    s1._check_same_ctx(s2)
    return s1.ctx().mk_set_difference(s1, s2)


def SetComplement(s: Ast) raises -> Ast:
    """Return the set complement of `s`."""
    return s.ctx().mk_set_complement(s)


def IsMember(elem: Ast, s: Ast) raises -> Ast:
    """Return a `Bool` formula asserting `elem in s`."""
    elem._check_same_ctx(s)
    return s.ctx().mk_set_member(elem, s)


def IsSubset(s1: Ast, s2: Ast) raises -> Ast:
    """Return a `Bool` formula asserting `s1 subseteq s2`."""
    s1._check_same_ctx(s2)
    return s1.ctx().mk_set_subset(s1, s2)


# ---------------------------------------------------------------------------
# BitVector extras and overflow / underflow predicates
# ---------------------------------------------------------------------------


def BV2Int(a: Ast, is_signed: Bool = False) raises -> Ast:
    """Convert BitVector `a` to `Int` (unsigned by default, or two's-complement if `is_signed`)."""
    return a.ctx().mk_bv2int(a, is_signed)


def Int2BV(a: Ast, bits: Int) raises -> Ast:
    """Convert `Int` `a` to a BitVector of width `bits`."""
    if bits <= 0:
        raise Error("z3_mojo: Int2BV width must be positive")
    return a.ctx().mk_int2bv(UInt32(bits), a)


def RotateLeft(a: Ast, n: Int) raises -> Ast:
    """Rotate BitVector `a` left by `n` bits."""
    if n < 0:
        raise Error("z3_mojo: RotateLeft amount must be non-negative")
    return a.ctx().mk_rotate_left(UInt32(n), a)


def RotateRight(a: Ast, n: Int) raises -> Ast:
    """Rotate BitVector `a` right by `n` bits."""
    if n < 0:
        raise Error("z3_mojo: RotateRight amount must be non-negative")
    return a.ctx().mk_rotate_right(UInt32(n), a)


def RepeatBitVec(n: Int, a: Ast) raises -> Ast:
    """Repeat BitVector `a` `n` times by concatenation."""
    if n <= 0:
        raise Error("z3_mojo: RepeatBitVec count must be positive")
    return a.ctx().mk_repeat(UInt32(n), a)


def SRem(a: Ast, b: Ast) raises -> Ast:
    """Signed BitVector remainder (`Z3_mk_bvsrem`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvsrem(a, b)


def SRem(a: Ast, b: Int) raises -> Ast:
    return SRem(a, a._coerce_int(b))


def BVRedAnd(a: Ast) raises -> Ast:
    """Bitwise AND reduction of all bits of `a` to a 1-bit BitVector."""
    return a.ctx().mk_bvredand(a)


def BVRedOr(a: Ast) raises -> Ast:
    """Bitwise OR reduction of all bits of `a` to a 1-bit BitVector."""
    return a.ctx().mk_bvredor(a)


def BVAddNoOverflow(a: Ast, b: Ast, is_signed: Bool) raises -> Ast:
    """Predicate asserting `a + b` does not overflow."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvadd_no_overflow(a, b, is_signed)


def BVAddNoUnderflow(a: Ast, b: Ast) raises -> Ast:
    """Predicate asserting signed `a + b` does not underflow."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvadd_no_underflow(a, b)


def BVSubNoOverflow(a: Ast, b: Ast) raises -> Ast:
    """Predicate asserting signed `a - b` does not overflow."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvsub_no_overflow(a, b)


def BVSubNoUnderflow(a: Ast, b: Ast, is_signed: Bool) raises -> Ast:
    """Predicate asserting `a - b` does not underflow."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvsub_no_underflow(a, b, is_signed)


def BVMulNoOverflow(a: Ast, b: Ast, is_signed: Bool) raises -> Ast:
    """Predicate asserting `a * b` does not overflow."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvmul_no_overflow(a, b, is_signed)


def BVMulNoUnderflow(a: Ast, b: Ast) raises -> Ast:
    """Predicate asserting signed `a * b` does not underflow."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvmul_no_underflow(a, b)


def BVSDivNoOverflow(a: Ast, b: Ast) raises -> Ast:
    """Predicate asserting signed `a / b` does not overflow (`MIN_INT / -1`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvsdiv_no_overflow(a, b)


def BVSNegNoOverflow(a: Ast) raises -> Ast:
    """Predicate asserting signed `-a` does not overflow (`-MIN_INT`)."""
    return a.ctx().mk_bvneg_no_overflow(a)


# ---------------------------------------------------------------------------
# IEEE-754 Floating-Point Arithmetic (FPA)
# ---------------------------------------------------------------------------


def Float16Sort(ctx: Context) raises -> Sort:
    """IEEE-754 binary16 (half-precision) floating-point sort."""
    return ctx.mk_fpa_sort_16()


def Float32Sort(ctx: Context) raises -> Sort:
    """IEEE-754 binary32 (single-precision) floating-point sort."""
    return ctx.mk_fpa_sort_32()


def Float64Sort(ctx: Context) raises -> Sort:
    """IEEE-754 binary64 (double-precision) floating-point sort."""
    return ctx.mk_fpa_sort_64()


def Float128Sort(ctx: Context) raises -> Sort:
    """IEEE-754 binary128 (quadruple-precision) floating-point sort."""
    return ctx.mk_fpa_sort_128()


def FloatHalf(ctx: Context) raises -> Sort:
    """Alias for `Float16Sort(ctx)` (IEEE-754 binary16)."""
    return ctx.mk_fpa_sort_16()


def FloatSingle(ctx: Context) raises -> Sort:
    """Alias for `Float32Sort(ctx)` (IEEE-754 binary32)."""
    return ctx.mk_fpa_sort_32()


def FloatDouble(ctx: Context) raises -> Sort:
    """Alias for `Float64Sort(ctx)` (IEEE-754 binary64)."""
    return ctx.mk_fpa_sort_64()


def FloatQuadruple(ctx: Context) raises -> Sort:
    """Alias for `Float128Sort(ctx)` (IEEE-754 binary128)."""
    return ctx.mk_fpa_sort_128()


def FPSort(ebits: Int, sbits: Int, ctx: Context) raises -> Sort:
    """IEEE-754 floating-point sort with `ebits` exponent bits and `sbits` significand bits."""
    if ebits <= 0 or sbits <= 0:
        raise Error("z3_mojo: FPSort ebits and sbits must be positive")
    return ctx.mk_fpa_sort(UInt32(ebits), UInt32(sbits))


def RNE(ctx: Context) raises -> Ast:
    """Rounding mode: Round Nearest Ties to Even."""
    return ctx.mk_fpa_rne()


def RNA(ctx: Context) raises -> Ast:
    """Rounding mode: Round Nearest Ties to Away."""
    return ctx.mk_fpa_rna()


def RTP(ctx: Context) raises -> Ast:
    """Rounding mode: Round Toward Positive."""
    return ctx.mk_fpa_rtp()


def RTN(ctx: Context) raises -> Ast:
    """Rounding mode: Round Toward Negative."""
    return ctx.mk_fpa_rtn()


def RTZ(ctx: Context) raises -> Ast:
    """Rounding mode: Round Toward Zero."""
    return ctx.mk_fpa_rtz()


def FP(name: String, sort: Sort) raises -> Ast:
    """Create a floating-point constant of `sort` named `name`."""
    return sort.ctx().mk_const(name, sort)


def FPs(names: String, sort: Sort) raises -> List[Ast]:
    """Create whitespace-separated floating-point variables of `sort`."""
    var c = sort.ctx()
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(c.mk_const(parts[i], sort))
    return out^


def FPVal(v: Float64, sort: Sort) raises -> Ast:
    """Create an IEEE-754 floating-point numeral from `Float64`."""
    return sort.ctx().mk_fpa_numeral_double(v, sort)


def FPVal(v: Float32, sort: Sort) raises -> Ast:
    """Create an IEEE-754 floating-point numeral from `Float32`."""
    return sort.ctx().mk_fpa_numeral_float(v, sort)


def FPVal(v: Int, sort: Sort) raises -> Ast:
    """Create an IEEE-754 floating-point numeral from `Int`."""
    return sort.ctx().mk_fpa_numeral_int(Int32(v), sort)


def fpNaN(sort: Sort) raises -> Ast:
    """Create an IEEE-754 NaN numeral of `sort`."""
    return sort.ctx().mk_fpa_nan(sort)


def fpPlusInfinity(sort: Sort) raises -> Ast:
    """Create `+oo` of `sort`."""
    return sort.ctx().mk_fpa_inf(sort, False)


def fpMinusInfinity(sort: Sort) raises -> Ast:
    """Create `-oo` of `sort`."""
    return sort.ctx().mk_fpa_inf(sort, True)


def fpPlusZero(sort: Sort) raises -> Ast:
    """Create `+0.0` of `sort`."""
    return sort.ctx().mk_fpa_zero(sort, False)


def fpMinusZero(sort: Sort) raises -> Ast:
    """Create `-0.0` of `sort`."""
    return sort.ctx().mk_fpa_zero(sort, True)


def fpAdd(rm: Ast, a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 addition with rounding mode `rm`."""
    rm._check_same_ctx(a)
    rm._check_same_ctx(b)
    return rm.ctx().mk_fpa_add(rm, a, b)


def fpSub(rm: Ast, a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 subtraction with rounding mode `rm`."""
    rm._check_same_ctx(a)
    rm._check_same_ctx(b)
    return rm.ctx().mk_fpa_sub(rm, a, b)


def fpMul(rm: Ast, a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 multiplication with rounding mode `rm`."""
    rm._check_same_ctx(a)
    rm._check_same_ctx(b)
    return rm.ctx().mk_fpa_mul(rm, a, b)


def fpDiv(rm: Ast, a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 division with rounding mode `rm`."""
    rm._check_same_ctx(a)
    rm._check_same_ctx(b)
    return rm.ctx().mk_fpa_div(rm, a, b)


def fpSqrt(rm: Ast, a: Ast) raises -> Ast:
    """IEEE-754 square root with rounding mode `rm`."""
    rm._check_same_ctx(a)
    return rm.ctx().mk_fpa_sqrt(rm, a)


def fpFMA(rm: Ast, a: Ast, b: Ast, c: Ast) raises -> Ast:
    """IEEE-754 fused multiply-add `a * b + c` with rounding mode `rm`."""
    rm._check_same_ctx(a)
    rm._check_same_ctx(b)
    rm._check_same_ctx(c)
    return rm.ctx().mk_fpa_fma(rm, a, b, c)


def fpRem(a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 remainder."""
    a._check_same_ctx(b)
    return a.ctx().mk_fpa_rem(a, b)


def fpAbs(a: Ast) raises -> Ast:
    """IEEE-754 absolute value."""
    return a.ctx().mk_fpa_abs(a)


def fpNeg(a: Ast) raises -> Ast:
    """IEEE-754 negation."""
    return a.ctx().mk_fpa_neg(a)


def fpMin(a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 minimum."""
    a._check_same_ctx(b)
    return a.ctx().mk_fpa_min(a, b)


def fpMax(a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 maximum."""
    a._check_same_ctx(b)
    return a.ctx().mk_fpa_max(a, b)


def fpRoundToIntegral(rm: Ast, a: Ast) raises -> Ast:
    """Round IEEE-754 float `a` to an integral float under rounding mode `rm`."""
    rm._check_same_ctx(a)
    return rm.ctx().mk_fpa_round_to_integral(rm, a)


def fpEQ(a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 numerical equality (NaN != NaN, +0.0 == -0.0)."""
    a._check_same_ctx(b)
    return a.ctx().mk_fpa_eq(a, b)


def fpNEQ(a: Ast, b: Ast) raises -> Ast:
    """Negation of IEEE-754 numerical equality."""
    return ~fpEQ(a, b)


def fpLT(a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 less-than."""
    a._check_same_ctx(b)
    return a.ctx().mk_fpa_lt(a, b)


def fpLEQ(a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 less-than-or-equal."""
    a._check_same_ctx(b)
    return a.ctx().mk_fpa_leq(a, b)


def fpGT(a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 greater-than."""
    a._check_same_ctx(b)
    return a.ctx().mk_fpa_gt(a, b)


def fpGEQ(a: Ast, b: Ast) raises -> Ast:
    """IEEE-754 greater-than-or-equal."""
    a._check_same_ctx(b)
    return a.ctx().mk_fpa_geq(a, b)


def fpIsNaN(a: Ast) raises -> Ast:
    return a.ctx().mk_fpa_is_nan(a)


def fpIsInf(a: Ast) raises -> Ast:
    return a.ctx().mk_fpa_is_infinite(a)


def fpIsZero(a: Ast) raises -> Ast:
    return a.ctx().mk_fpa_is_zero(a)


def fpIsNormal(a: Ast) raises -> Ast:
    return a.ctx().mk_fpa_is_normal(a)


def fpIsSubnormal(a: Ast) raises -> Ast:
    return a.ctx().mk_fpa_is_subnormal(a)


def fpIsPositive(a: Ast) raises -> Ast:
    return a.ctx().mk_fpa_is_positive(a)


def fpIsNegative(a: Ast) raises -> Ast:
    return a.ctx().mk_fpa_is_negative(a)


def fpToReal(a: Ast) raises -> Ast:
    """Convert IEEE-754 float `a` to `Real`."""
    return a.ctx().mk_fpa_to_real(a)


def fpToFP(rm: Ast, a: Ast, sort: Sort) raises -> Ast:
    """Convert an IEEE-754 float to target `sort` under rounding mode `rm`."""
    rm._check_same_ctx(a)
    return rm.ctx().mk_fpa_to_fp_float(rm, a, sort)


def fpRealToFP(rm: Ast, a: Ast, sort: Sort) raises -> Ast:
    """Convert a `Real` AST to IEEE-754 `sort` under rounding mode `rm`."""
    rm._check_same_ctx(a)
    return rm.ctx().mk_fpa_to_fp_real(rm, a, sort)


def fpSignedToFP(rm: Ast, bv: Ast, sort: Sort) raises -> Ast:
    """Convert a signed BitVector to IEEE-754 `sort` under rounding mode `rm`."""
    rm._check_same_ctx(bv)
    return rm.ctx().mk_fpa_to_fp_signed(rm, bv, sort)


def fpUnsignedToFP(rm: Ast, bv: Ast, sort: Sort) raises -> Ast:
    """Convert an unsigned BitVector to IEEE-754 `sort` under rounding mode `rm`."""
    rm._check_same_ctx(bv)
    return rm.ctx().mk_fpa_to_fp_unsigned(rm, bv, sort)


def fpBVToFP(bv: Ast, sort: Sort) raises -> Ast:
    """Reinterpret IEEE-754 bit pattern `bv` as floating-point `sort`."""
    return bv.ctx().mk_fpa_to_fp_bv(bv, sort)


def fpToIEEEBV(a: Ast) raises -> Ast:
    """Reinterpret IEEE-754 float `a` as its bit-vector representation."""
    return a.ctx().mk_fpa_to_ieee_bv(a)


def fpToSBV(rm: Ast, a: Ast, bits: Int) raises -> Ast:
    """Convert IEEE-754 float `a` to signed BitVector of width `bits`."""
    if bits <= 0:
        raise Error("z3_mojo: fpToSBV width must be positive")
    rm._check_same_ctx(a)
    return rm.ctx().mk_fpa_to_sbv(rm, a, UInt32(bits))


def fpToUBV(rm: Ast, a: Ast, bits: Int) raises -> Ast:
    """Convert IEEE-754 float `a` to unsigned BitVector of width `bits`."""
    if bits <= 0:
        raise Error("z3_mojo: fpToUBV width must be positive")
    rm._check_same_ctx(a)
    return rm.ctx().mk_fpa_to_ubv(rm, a, UInt32(bits))


# ---------------------------------------------------------------------------
# Algebraic Datatypes, EnumSort, TupleSort, and Recursive Functions
# ---------------------------------------------------------------------------


struct DatatypeResult(Movable):
    """Result of `Datatype.create()`, holding the sort, constructors, recognizers, and accessors."""

    var sort: Sort
    var ctor_names: List[String]
    var constructors: List[FuncDecl]
    var recognizers: List[FuncDecl]
    var field_names: List[List[String]]
    var accessors: List[List[FuncDecl]]

    def __init__(
        out self,
        sort: Sort,
        var ctor_names: List[String],
        var constructors: List[FuncDecl],
        var recognizers: List[FuncDecl],
        var field_names: List[List[String]],
        var accessors: List[List[FuncDecl]],
    ):
        self.sort = sort
        self.ctor_names = ctor_names^
        self.constructors = constructors^
        self.recognizers = recognizers^
        self.field_names = field_names^
        self.accessors = accessors^

    def _ctor_index(self, name: String) raises -> Int:
        for i in range(len(self.ctor_names)):
            if self.ctor_names[i] == name:
                return i
        raise Error(String("z3_mojo: unknown datatype constructor '", name, "'"))

    def constructor(self, name: String) raises -> FuncDecl:
        """Look up constructor `FuncDecl` by name."""
        return self.constructors[self._ctor_index(name)]

    def recognizer(self, name: String) raises -> FuncDecl:
        """Look up recognizer (`is_<name>`) `FuncDecl` by constructor name."""
        return self.recognizers[self._ctor_index(name)]

    def accessor(self, ctor_name: String, field_name: String) raises -> FuncDecl:
        """Look up field accessor `FuncDecl` by constructor and field name."""
        var ci = self._ctor_index(ctor_name)
        for j in range(len(self.field_names[ci])):
            if self.field_names[ci][j] == field_name:
                return self.accessors[ci][j]
        raise Error(String("z3_mojo: unknown field '", field_name, "' on constructor '", ctor_name, "'"))


struct Datatype(Movable):
    """Builder for single (optionally self-recursive) algebraic datatypes.

    Pass `None` as a field sort in `declare` to reference the datatype itself.
    """

    var _ctx: Context
    var name: String
    var _ctor_names: List[String]
    var _field_names: List[List[String]]
    var _field_sorts: List[List[Optional[Sort]]]

    def __init__(out self, name: String, ctx: Context):
        self._ctx = ctx.copy()
        self.name = name
        self._ctor_names = List[String]()
        self._field_names = List[List[String]]()
        self._field_sorts = List[List[Optional[Sort]]]()

    def declare(mut self, ctor_name: String):
        """Declare a nullary constructor (e.g. `dt.declare("nil")`)."""
        self._ctor_names.append(ctor_name)
        self._field_names.append(List[String]())
        self._field_sorts.append(List[Optional[Sort]]())

    def declare(mut self, ctor_name: String, field_names: List[String], field_sorts: List[Optional[Sort]]) raises:
        """Declare a constructor with named fields (`None` sort denotes self-recursion)."""
        if len(field_names) != len(field_sorts):
            raise Error("z3_mojo: Datatype.declare requires equal-length field_names and field_sorts")
        self._ctor_names.append(ctor_name)
        self._field_names.append(field_names.copy())
        self._field_sorts.append(field_sorts.copy())

    def create(self) raises -> DatatypeResult:
        """Finalize the datatype in Z3 and return its sort, constructors, recognizers, and accessors."""
        var nc = len(self._ctor_names)
        if nc == 0:
            raise Error("z3_mojo: Datatype requires at least one declared constructor")
        var ctors = List[Constructor](capacity=nc)
        var null_sort = Sort(self._ctx._owner, Z3_sort(null[NoneType]()))
        for i in range(nc):
            var cname = self._ctor_names[i]
            var fnames = self._field_names[i].copy()
            var fsorts_opt = self._field_sorts[i].copy()
            var nf = len(fnames)
            var fsym = List[Symbol](capacity=nf)
            var fsort = List[Sort](capacity=nf)
            var frefs = List[UInt32](capacity=nf)
            for j in range(nf):
                fsym.append(self._ctx.mk_symbol(fnames[j]))
                if fsorts_opt[j]:
                    fsort.append(fsorts_opt[j].value())
                else:
                    fsort.append(null_sort)
                frefs.append(UInt32(0))
            ctors.append(
                self._ctx.mk_constructor(
                    self._ctx.mk_symbol(cname),
                    self._ctx.mk_symbol(String("is_", cname)),
                    fsym,
                    fsort,
                    frefs,
                )
            )

        var sort = self._ctx.mk_datatype(self._ctx.mk_symbol(self.name), ctors)
        var c_decls = List[FuncDecl](capacity=nc)
        var r_decls = List[FuncDecl](capacity=nc)
        var a_decls = List[List[FuncDecl]](capacity=nc)
        for i in range(nc):
            var q = self._ctx.query_constructor(ctors[i], len(self._field_names[i]))
            c_decls.append(q[0])
            r_decls.append(q[1])
            a_decls.append(q[2].copy())
        return DatatypeResult(
            sort,
            self._ctor_names.copy(),
            c_decls^,
            r_decls^,
            self._field_names.copy(),
            a_decls^,
        )


def EnumSort(name: String, values: List[String], ctx: Context) raises -> Tuple[Sort, List[Ast]]:
    """Create a finite enumeration sort returning `(sort, value_asts)`."""
    var n = len(values)
    var syms = List[Symbol](capacity=n)
    for i in range(n):
        syms.append(ctx.mk_symbol(values[i]))
    var res = ctx.mk_enumeration_sort(ctx.mk_symbol(name), syms)
    var asts = List[Ast](capacity=n)
    for i in range(n):
        asts.append(res[1][i]())
    return (res[0], asts^)


def TupleSort(
    name: String, field_names: List[String], field_sorts: List[Sort], ctx: Context
) raises -> Tuple[Sort, FuncDecl, List[FuncDecl]]:
    """Create a tuple sort returning `(sort, constructor_decl, projection_decls)`."""
    var n = len(field_names)
    var syms = List[Symbol](capacity=n)
    for i in range(n):
        syms.append(ctx.mk_symbol(field_names[i]))
    return ctx.mk_tuple_sort(ctx.mk_symbol(name), syms, field_sorts)


def RecFunction(name: String, domain: Sort, range_: Sort) raises -> FuncDecl:
    """Declare a unary recursive function `name: domain -> range_`."""
    var c = domain.ctx()
    var dom: List[Sort] = [domain]
    return c.mk_rec_func_decl(c.mk_symbol(name), dom, range_)


def RecFunction(name: String, d1: Sort, d2: Sort, range_: Sort) raises -> FuncDecl:
    """Declare a binary recursive function `name: (d1, d2) -> range_`."""
    var c = d1.ctx()
    var dom: List[Sort] = [d1, d2]
    return c.mk_rec_func_decl(c.mk_symbol(name), dom, range_)


def RecFunction(name: String, domain: List[Sort], range_: Sort) raises -> FuncDecl:
    """Declare an n-ary recursive function `name: domain -> range_`."""
    var c = range_.ctx()
    return c.mk_rec_func_decl(c.mk_symbol(name), domain, range_)


def RecAddDefinition(f: FuncDecl, arg: Ast, body: Ast) raises:
    """Add the defining equation `f(arg) = body` for recursive function `f`."""
    var args: List[Ast] = [arg]
    f.ctx().add_rec_def(f, args, body)


def RecAddDefinition(f: FuncDecl, args: List[Ast], body: Ast) raises:
    """Add the defining equation `f(args...) = body` for recursive function `f`."""
    f.ctx().add_rec_def(f, args, body)
