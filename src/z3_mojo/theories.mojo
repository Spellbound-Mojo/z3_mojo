"""Pythonic theory helpers for Strings/Regex, Arrays/Sets, BitVectors, IEEE-754 FPA, and Datatypes."""

from apn_mojo import Integer, Rational
from ._c.ffi import null
from ._c.raw import Z3_sort
from .api import App, Ast, Constructor, ConstructorList, Context, FuncDecl, Sort, Symbol
from .pythonic import _check_all_same_ctx, _split_names


# ---------------------------------------------------------------------------
# Strings and regular expressions
# ---------------------------------------------------------------------------


def Length(s: Ast) raises -> Ast:
    """Return the length of String or Seq `s` as an `Int` AST."""
    return s.ctx().mk_seq_length(s)


def Contains(s: Ast, sub: Ast) raises -> Ast:
    """Return a `Bool` formula asserting `s` contains substring/subsequence `sub` (`Ast` or `String`)."""
    s._check_same_ctx(sub)
    return s.ctx().mk_seq_contains(s, sub)


def Contains(s: Ast, sub: String) raises -> Ast:
    """Return a `Bool` formula asserting String `s` contains literal substring `sub`."""
    return Contains(s, s.ctx().mk_string(sub))


def PrefixOf(prefix: Ast, s: Ast) raises -> Ast:
    """Return a `Bool` formula asserting `prefix` (`Ast` or `String`) is a prefix of `s`."""
    prefix._check_same_ctx(s)
    return s.ctx().mk_seq_prefix(prefix, s)


def PrefixOf(prefix: String, s: Ast) raises -> Ast:
    """Return a `Bool` formula asserting literal `prefix` is a prefix of String `s`."""
    return PrefixOf(s.ctx().mk_string(prefix), s)


def SuffixOf(suffix: Ast, s: Ast) raises -> Ast:
    """Return a `Bool` formula asserting `suffix` (`Ast` or `String`) is a suffix of `s`."""
    suffix._check_same_ctx(s)
    return s.ctx().mk_seq_suffix(suffix, s)


def SuffixOf(suffix: String, s: Ast) raises -> Ast:
    """Return a `Bool` formula asserting literal `suffix` is a suffix of String `s`."""
    return SuffixOf(s.ctx().mk_string(suffix), s)


def IndexOf(s: Ast, sub: Ast, offset: Ast) raises -> Ast:
    """Return the first index of `sub` (`Ast` or `String`) in `s` starting at `offset` (`Ast` or `Int`), or `-1`."""
    s._check_same_ctx(sub)
    s._check_same_ctx(offset)
    return s.ctx().mk_seq_index(s, sub, offset)


def IndexOf(s: Ast, sub: Ast, offset: Int = 0) raises -> Ast:
    """Return the first index of `sub` in `s` starting at integer `offset` (or `-1`)."""
    return IndexOf(s, sub, s.ctx().mk_int(offset))


def IndexOf(s: Ast, sub: String, offset: Int = 0) raises -> Ast:
    """Return the first index of literal substring `sub` in `s` starting at integer `offset` (or `-1`)."""
    var c = s.ctx()
    return IndexOf(s, c.mk_string(sub), c.mk_int(offset))


def SubString(s: Ast, offset: Ast, length: Ast) raises -> Ast:
    """Extract a substring/subsequence of `s` starting at `offset` with `length` (`Ast` or `Int`)."""
    s._check_same_ctx(offset)
    s._check_same_ctx(length)
    return s.ctx().mk_seq_extract(s, offset, length)


def SubString(s: Ast, offset: Int, length: Int) raises -> Ast:
    """Extract a substring/subsequence of `s` starting at integer `offset` with integer `length`."""
    var c = s.ctx()
    return SubString(s, c.mk_int(offset), c.mk_int(length))


def SubString(s: Ast, offset: Ast, length: Int) raises -> Ast:
    """Extract a substring/subsequence of `s` starting at `Ast` `offset` with integer `length`."""
    return SubString(s, offset, s.ctx().mk_int(length))


def SubString(s: Ast, offset: Int, length: Ast) raises -> Ast:
    """Extract a substring/subsequence of `s` starting at integer `offset` with `Ast` `length`."""
    return SubString(s, s.ctx().mk_int(offset), length)


def Replace(s: Ast, src: Ast, dst: Ast) raises -> Ast:
    """Replace the first occurrence of `src` in `s` with `dst` (accepts `Ast` or `String` arguments)."""
    s._check_same_ctx(src)
    s._check_same_ctx(dst)
    return s.ctx().mk_seq_replace(s, src, dst)


def Replace(s: Ast, src: String, dst: String) raises -> Ast:
    """Replace the first occurrence of literal `src` in String `s` with literal `dst`."""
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
    """Signed BitVector remainder (`Z3_mk_bvsrem`; RHS may be `Ast` or `Int`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvsrem(a, b)


def SRem(a: Ast, b: Int) raises -> Ast:
    """Signed BitVector remainder with `Int` literal RHS coerced to the sort of `a`."""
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
    """Predicate asserting IEEE-754 float `a` is NaN (`Z3_mk_fpa_is_nan`)."""
    return a.ctx().mk_fpa_is_nan(a)


def fpIsInf(a: Ast) raises -> Ast:
    """Predicate asserting IEEE-754 float `a` is infinite (`Z3_mk_fpa_is_infinite`)."""
    return a.ctx().mk_fpa_is_infinite(a)


def fpIsZero(a: Ast) raises -> Ast:
    """Predicate asserting IEEE-754 float `a` is `+0.0` or `-0.0` (`Z3_mk_fpa_is_zero`)."""
    return a.ctx().mk_fpa_is_zero(a)


def fpIsNormal(a: Ast) raises -> Ast:
    """Predicate asserting IEEE-754 float `a` is a normal floating-point number (`Z3_mk_fpa_is_normal`)."""
    return a.ctx().mk_fpa_is_normal(a)


def fpIsSubnormal(a: Ast) raises -> Ast:
    """Predicate asserting IEEE-754 float `a` is a subnormal floating-point number (`Z3_mk_fpa_is_subnormal`)."""
    return a.ctx().mk_fpa_is_subnormal(a)


def fpIsPositive(a: Ast) raises -> Ast:
    """Predicate asserting IEEE-754 float `a` is positive (`Z3_mk_fpa_is_positive`)."""
    return a.ctx().mk_fpa_is_positive(a)


def fpIsNegative(a: Ast) raises -> Ast:
    """Predicate asserting IEEE-754 float `a` is negative (`Z3_mk_fpa_is_negative`)."""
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


def fpToFPUnsigned(rm: Ast, bv: Ast, sort: Sort) raises -> Ast:
    """Python Z3 alias for `fpUnsignedToFP(rm, bv, sort)`."""
    return fpUnsignedToFP(rm, bv, sort)


def fpFPToFP(rm: Ast, a: Ast, sort: Sort) raises -> Ast:
    """Python Z3 alias for `fpToFP(rm, a, sort)` (FP-to-FP conversion)."""
    return fpToFP(rm, a, sort)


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
        """Initialize a `DatatypeResult` from finalized sort, constructor, recognizer, and accessor metadata."""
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

    @staticmethod
    def from_sort(sort: Sort) raises -> DatatypeResult:
        """Inspect any finalized or instantiated datatype `Sort` into a `DatatypeResult`."""
        var c = sort.ctx()
        var nc = Int(c.get_datatype_sort_num_constructors(sort))
        var c_names = List[String](capacity=nc)
        var c_decls = List[FuncDecl](capacity=nc)
        var r_decls = List[FuncDecl](capacity=nc)
        var f_names = List[List[String]](capacity=nc)
        var a_decls = List[List[FuncDecl]](capacity=nc)
        for i in range(nc):
            var cdecl = c.get_datatype_sort_constructor(sort, UInt32(i))
            var rdecl = c.get_datatype_sort_recognizer(sort, UInt32(i))
            c_names.append(cdecl.name())
            c_decls.append(cdecl)
            r_decls.append(rdecl)
            var ar = Int(cdecl.arity())
            var fns = List[String](capacity=ar)
            var accs = List[FuncDecl](capacity=ar)
            for j in range(ar):
                var acc = c.get_datatype_sort_constructor_accessor(sort, UInt32(i), UInt32(j))
                fns.append(acc.name())
                accs.append(acc)
            f_names.append(fns^)
            a_decls.append(accs^)
        return DatatypeResult(sort, c_names^, c_decls^, r_decls^, f_names^, a_decls^)


struct DatatypeField(Copyable, Movable):
    """Field descriptor for `Datatype` and mutually recursive `CreateDatatypes`."""

    var name: String
    var sort: Optional[Sort]
    var sort_ref: UInt32

    def __init__(out self, name: String, sort: Optional[Sort], sort_ref: UInt32 = UInt32(0)):
        """Initialize a datatype field descriptor with `name`, optional `sort`, and recursive `sort_ref` index."""
        self.name = name
        self.sort = sort
        self.sort_ref = sort_ref

    def __init__(out self, *, copy: Self):
        """Copy-construct a `DatatypeField` descriptor."""
        self.name = copy.name
        self.sort = copy.sort
        self.sort_ref = copy.sort_ref

    @staticmethod
    def of(name: String, sort: Sort) -> DatatypeField:
        """Create a field with an ordinary existing `Sort`."""
        return DatatypeField(name, Optional[Sort](sort), UInt32(0))

    @staticmethod
    def self_ref(name: String) -> DatatypeField:
        """Create a self-recursive field referencing this datatype (index 0)."""
        return DatatypeField(name, Optional[Sort](None), UInt32(0))

    @staticmethod
    def mutual_ref(name: String, datatype_index: Int) raises -> DatatypeField:
        """Create a field referencing datatype `datatype_index` in a `CreateDatatypes` group."""
        if datatype_index < 0:
            raise Error("z3_mojo: DatatypeField.mutual_ref index must be non-negative")
        return DatatypeField(name, Optional[Sort](None), UInt32(datatype_index))


struct Datatype(Copyable, Movable):
    """Builder for single (optionally self-recursive) or mutually recursive algebraic datatypes.

    Pass `None` as a field sort in `declare`, or use `DatatypeField.self_ref` /
    `DatatypeField.mutual_ref`, to express self- or mutual recursion.
    """

    var _ctx: Context
    var name: String
    var _ctor_names: List[String]
    var _field_names: List[List[String]]
    var _field_sorts: List[List[Optional[Sort]]]
    var _field_refs: List[List[UInt32]]

    def __init__(out self, name: String, ctx: Context):
        """Create a new algebraic datatype builder named `name` in `ctx`."""
        self._ctx = ctx.copy()
        self.name = name
        self._ctor_names = List[String]()
        self._field_names = List[List[String]]()
        self._field_sorts = List[List[Optional[Sort]]]()
        self._field_refs = List[List[UInt32]]()

    def __init__(out self, *, copy: Self):
        """Copy-construct a `Datatype` builder."""
        self._ctx = copy._ctx.copy()
        self.name = copy.name
        self._ctor_names = copy._ctor_names.copy()
        self._field_names = copy._field_names.copy()
        self._field_sorts = copy._field_sorts.copy()
        self._field_refs = copy._field_refs.copy()

    def declare(mut self, ctor_name: String):
        """Declare a nullary constructor (e.g. `dt.declare("nil")`)."""
        self._ctor_names.append(ctor_name)
        self._field_names.append(List[String]())
        self._field_sorts.append(List[Optional[Sort]]())
        self._field_refs.append(List[UInt32]())

    def declare(mut self, ctor_name: String, field_names: List[String], field_sorts: List[Optional[Sort]]) raises:
        """Declare a constructor with named fields (`None` sort denotes self-recursion)."""
        if len(field_names) != len(field_sorts):
            raise Error("z3_mojo: Datatype.declare requires equal-length field_names and field_sorts")
        var refs = List[UInt32](capacity=len(field_names))
        for _ in range(len(field_names)):
            refs.append(UInt32(0))
        self._ctor_names.append(ctor_name)
        self._field_names.append(field_names.copy())
        self._field_sorts.append(field_sorts.copy())
        self._field_refs.append(refs^)

    def declare(mut self, ctor_name: String, fields: List[DatatypeField]):
        """Declare a constructor from `DatatypeField` descriptors (supports mutual recursion)."""
        var nf = len(fields)
        var fnames = List[String](capacity=nf)
        var fsorts = List[Optional[Sort]](capacity=nf)
        var frefs = List[UInt32](capacity=nf)
        for i in range(nf):
            fnames.append(fields[i].name)
            fsorts.append(fields[i].sort)
            frefs.append(fields[i].sort_ref)
        self._ctor_names.append(ctor_name)
        self._field_names.append(fnames^)
        self._field_sorts.append(fsorts^)
        self._field_refs.append(frefs^)

    def _build_constructors(self) raises -> List[Constructor]:
        var nc = len(self._ctor_names)
        if nc == 0:
            raise Error("z3_mojo: Datatype requires at least one declared constructor")
        var ctors = List[Constructor](capacity=nc)
        var null_sort = Sort(self._ctx._owner, Z3_sort(null[NoneType]()))
        for i in range(nc):
            var cname = self._ctor_names[i]
            var fnames = self._field_names[i].copy()
            var fsorts_opt = self._field_sorts[i].copy()
            var frefs = self._field_refs[i].copy()
            var nf = len(fnames)
            var fsym = List[Symbol](capacity=nf)
            var fsort = List[Sort](capacity=nf)
            for j in range(nf):
                fsym.append(self._ctx.mk_symbol(fnames[j]))
                if fsorts_opt[j]:
                    fsort.append(fsorts_opt[j].value())
                else:
                    fsort.append(null_sort)
            ctors.append(
                self._ctx.mk_constructor(
                    self._ctx.mk_symbol(cname),
                    self._ctx.mk_symbol(String("is_", cname)),
                    fsym,
                    fsort,
                    frefs,
                )
            )
        return ctors^

    def _query_result(self, sort: Sort, ctors: List[Constructor]) raises -> DatatypeResult:
        var nc = len(self._ctor_names)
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

    def create(self) raises -> DatatypeResult:
        """Finalize this single datatype in Z3 and return its sort, constructors, recognizers, and accessors."""
        var ctors = self._build_constructors()
        var sort = self._ctx.mk_datatype(self._ctx.mk_symbol(self.name), ctors)
        return self._query_result(sort, ctors)


def CreateDatatypes(datatypes: List[Datatype]) raises -> List[DatatypeResult]:
    """Finalize a mutually recursive group of `Datatype` builders in one `Z3_mk_datatypes` call."""
    var n = len(datatypes)
    if n == 0:
        raise Error("z3_mojo: CreateDatatypes requires at least one Datatype")
    var ctx = datatypes[0]._ctx.copy()
    var names = List[Symbol](capacity=n)
    var all_ctors = List[List[Constructor]](capacity=n)
    var clists = List[ConstructorList](capacity=n)
    for i in range(n):
        if datatypes[i]._ctx._owner[].ctx != ctx._owner[].ctx:
            raise Error("z3_mojo: CreateDatatypes requires all Datatypes to share one Context")
        names.append(ctx.mk_symbol(datatypes[i].name))
        var cs = datatypes[i]._build_constructors()
        clists.append(ctx.mk_constructor_list(cs))
        all_ctors.append(cs^)
    var sorts = ctx.mk_datatypes(names, clists)
    var results = List[DatatypeResult](capacity=n)
    for i in range(n):
        results.append(datatypes[i]._query_result(sorts[i], all_ctors[i]))
    return results^


def DeclareTypeVar(name: String, ctx: Context) raises -> Sort:
    """Create a sort type variable for polymorphic datatypes (`Z3_mk_type_variable`)."""
    return ctx.mk_type_variable(ctx.mk_symbol(name))


def DatatypeSort(name: String, ctx: Context) raises -> Sort:
    """Create a reference to a datatype sort named `name` (`Z3_mk_datatype_sort`)."""
    return ctx.mk_datatype_sort(ctx.mk_symbol(name), List[Sort]())


def DatatypeSort(name: String, params: List[Sort], ctx: Context) raises -> Sort:
    """Instantiate or reference a parametric datatype sort `name(params...)` (`Z3_mk_datatype_sort`)."""
    return ctx.mk_datatype_sort(ctx.mk_symbol(name), params)


def CreatePolymorphicDatatype(dt: Datatype, type_params: List[Sort]) raises -> DatatypeResult:
    """Finalize a polymorphic `Datatype` parameterized by `type_params` (`Z3_mk_polymorphic_datatype`)."""
    var ctx = dt._ctx.copy()
    var ctors = dt._build_constructors()
    var sort = ctx.mk_polymorphic_datatype(ctx.mk_symbol(dt.name), type_params, ctors)
    return DatatypeResult.from_sort(sort)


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


# ---------------------------------------------------------------------------
# Finite Fields (GF(p))
# ---------------------------------------------------------------------------


def FiniteFieldSort(prime: Int, ctx: Context) raises -> Sort:
    """Create the prime finite field sort `GF(prime)`."""
    return ctx.mk_finite_field_sort(String(prime))


def FiniteFieldSort(prime: Integer, ctx: Context) raises -> Sort:
    """Create the prime finite field sort `GF(prime)` for an arbitrary-precision prime."""
    return ctx.mk_finite_field_sort(String(prime))


def FiniteFieldSort(prime: String, ctx: Context) raises -> Sort:
    """Create the prime finite field sort `GF(prime)` from a decimal string."""
    return ctx.mk_finite_field_sort(prime)


def FiniteFieldElem(name: String, sort: Sort) raises -> Ast:
    """Create a finite-field variable of `sort` named `name`."""
    return sort.ctx().mk_const(name, sort)


def FiniteFieldElems(names: String, sort: Sort) raises -> List[Ast]:
    """Create whitespace-separated finite-field variables of `sort`."""
    var c = sort.ctx()
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(c.mk_const(parts[i], sort))
    return out^


def FiniteFieldVal(val: Int, sort: Sort) raises -> Ast:
    """Create a finite-field numeral of `sort` from `Int`."""
    return sort.ctx().mk_numeral(String(val), sort)


def FiniteFieldVal(val: Integer, sort: Sort) raises -> Ast:
    """Create a finite-field numeral of `sort` from `apn_mojo.Integer`."""
    return sort.ctx().mk_numeral(String(val), sort)


def FiniteFieldVal(val: String, sort: Sort) raises -> Ast:
    """Create a finite-field numeral of `sort` from a decimal string."""
    return sort.ctx().mk_numeral(val, sort)


def FiniteFieldBitsum(bits: List[Ast]) raises -> Ast:
    """Compute `sum(2^i * bits[i])` in a finite field (`Z3_mk_ff_bitsum`)."""
    var c = _check_all_same_ctx(bits)
    return c.mk_ff_bitsum(bits)


# ---------------------------------------------------------------------------
# Finite Sets (with exact cardinality)
# ---------------------------------------------------------------------------


def FiniteSetSort(elem_sort: Sort) raises -> Sort:
    """Create a Z3 finite-set sort over `elem_sort` (supports `FiniteSetSize`)."""
    return elem_sort.ctx().mk_finite_set_sort(elem_sort)


def FiniteSetEmpty(set_sort: Sort) raises -> Ast:
    """Create the empty finite set of `set_sort`."""
    return set_sort.ctx().mk_finite_set_empty(set_sort)


def FiniteSetSingleton(elem: Ast) raises -> Ast:
    """Create the singleton finite set `{elem}`."""
    return elem.ctx().mk_finite_set_singleton(elem)


def Singleton(elem: Ast) raises -> Ast:
    """Python Z3 alias for `FiniteSetSingleton(elem)`."""
    return FiniteSetSingleton(elem)


def FiniteSetUnion(s1: Ast, s2: Ast) raises -> Ast:
    """Return the union of two finite sets."""
    s1._check_same_ctx(s2)
    return s1.ctx().mk_finite_set_union(s1, s2)


def FiniteSetIntersect(s1: Ast, s2: Ast) raises -> Ast:
    """Return the intersection of two finite sets."""
    s1._check_same_ctx(s2)
    return s1.ctx().mk_finite_set_intersect(s1, s2)


def FiniteSetDifference(s1: Ast, s2: Ast) raises -> Ast:
    """Return the difference `s1 \\ s2` of two finite sets."""
    s1._check_same_ctx(s2)
    return s1.ctx().mk_finite_set_difference(s1, s2)


def FiniteSetMember(elem: Ast, s: Ast) raises -> Ast:
    """Predicate asserting `elem in s` for a finite set `s`."""
    elem._check_same_ctx(s)
    return s.ctx().mk_finite_set_member(elem, s)


def FiniteSetSubset(s1: Ast, s2: Ast) raises -> Ast:
    """Predicate asserting `s1 subseteq s2` for finite sets."""
    s1._check_same_ctx(s2)
    return s1.ctx().mk_finite_set_subset(s1, s2)


def FiniteSetSize(s: Ast) raises -> Ast:
    """Return the exact cardinality `|s|` as an `Int` AST."""
    return s.ctx().mk_finite_set_size(s)


def FiniteSetRange(low: Ast, high: Ast) raises -> Ast:
    """Create the finite integer interval set `{low, ..., high}`."""
    low._check_same_ctx(high)
    return low.ctx().mk_finite_set_range(low, high)


def FiniteSetMap(f: Ast, s: Ast) raises -> Ast:
    """Map array/lambda function `f` over finite set `s`."""
    f._check_same_ctx(s)
    return s.ctx().mk_finite_set_map(f, s)


def FiniteSetFilter(f: Ast, s: Ast) raises -> Ast:
    """Filter finite set `s` by predicate array/lambda `f`."""
    f._check_same_ctx(s)
    return s.ctx().mk_finite_set_filter(f, s)


# ---------------------------------------------------------------------------
# Complex Numbers
# ---------------------------------------------------------------------------


def ComplexSort(ctx: Context) raises -> Sort:
    """Return Z3's built-in Complex number sort."""
    return ctx.mk_complex_sort()


def Complex(name: String, ctx: Context) raises -> Ast:
    """Create a Complex variable named `name`."""
    return ctx.mk_const(name, ctx.mk_complex_sort())


def Complexes(names: String, ctx: Context) raises -> List[Ast]:
    """Create whitespace-separated Complex variables."""
    var s = ctx.mk_complex_sort()
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(ctx.mk_const(parts[i], s))
    return out^


def ComplexVal(re: Ast, im: Ast) raises -> Ast:
    """Build complex number `re + im * i` from two `Real` ASTs."""
    re._check_same_ctx(im)
    return re.ctx().mk_complex(re, im)


def ComplexVal(re: Int, im: Int, ctx: Context) raises -> Ast:
    """Build complex numeral `re + im * i` from integers."""
    return ctx.mk_complex(ctx.mk_real(re), ctx.mk_real(im))


def ComplexVal(re: Rational, im: Rational, ctx: Context) raises -> Ast:
    """Build exact complex numeral `re + im * i` from `apn_mojo.Rational`s."""
    return ctx.mk_complex(ctx.mk_real(re), ctx.mk_real(im))


def RealPart(z: Ast) raises -> Ast:
    """Extract the real part `Re(z)` of a Complex AST."""
    return z.ctx().mk_real_part(z)


def ImagPart(z: Ast) raises -> Ast:
    """Extract the imaginary part `Im(z)` of a Complex AST."""
    return z.ctx().mk_imag_part(z)


# ---------------------------------------------------------------------------
# Special Order and Graph Relations
# ---------------------------------------------------------------------------


def LinearOrder(sort: Sort, id: Int = 0) raises -> FuncDecl:
    """Create a built-in linear-order relation over `sort`."""
    if id < 0:
        raise Error("z3_mojo: LinearOrder id must be non-negative")
    return sort.ctx().mk_linear_order(sort, UInt32(id))


def PartialOrder(sort: Sort, id: Int = 0) raises -> FuncDecl:
    """Create a built-in partial-order relation over `sort`."""
    if id < 0:
        raise Error("z3_mojo: PartialOrder id must be non-negative")
    return sort.ctx().mk_partial_order(sort, UInt32(id))


def TreeOrder(sort: Sort, id: Int = 0) raises -> FuncDecl:
    """Create a built-in tree-order relation over `sort`."""
    if id < 0:
        raise Error("z3_mojo: TreeOrder id must be non-negative")
    return sort.ctx().mk_tree_order(sort, UInt32(id))


def PiecewiseLinearOrder(sort: Sort, id: Int = 0) raises -> FuncDecl:
    """Create a built-in piecewise-linear-order relation over `sort`."""
    if id < 0:
        raise Error("z3_mojo: PiecewiseLinearOrder id must be non-negative")
    return sort.ctx().mk_piecewise_linear_order(sort, UInt32(id))


def TransitiveClosure(rel: FuncDecl) raises -> FuncDecl:
    """Create the transitive closure of binary predicate `rel`."""
    return rel.ctx().mk_transitive_closure(rel)


# ---------------------------------------------------------------------------
# Additional Python Z3 theory helpers (BV, Seq/Char/Re, FPA, FiniteDomain)
# ---------------------------------------------------------------------------


def BvNand(a: Ast, b: Ast) raises -> Ast:
    """BitVector bitwise NAND (`Z3_mk_bvnand`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvnand(a, b)


def BvNor(a: Ast, b: Ast) raises -> Ast:
    """BitVector bitwise NOR (`Z3_mk_bvnor`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvnor(a, b)


def BvXnor(a: Ast, b: Ast) raises -> Ast:
    """BitVector bitwise XNOR (`Z3_mk_bvxnor`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvxnor(a, b)


def LastIndexOf(s: Ast, sub: Ast) raises -> Ast:
    """Return the last index of `sub` (`Ast` or `String`) in `s` (or `-1`)."""
    s._check_same_ctx(sub)
    return s.ctx().mk_seq_last_index(s, sub)


def LastIndexOf(s: Ast, sub: String) raises -> Ast:
    """Return the last index of literal substring `sub` in String `s` (or `-1`)."""
    return LastIndexOf(s, s.ctx().mk_string(sub))


def SubSeq(s: Ast, offset: Ast, length: Ast) raises -> Ast:
    """Extract a subsequence of `s` starting at `offset` with `length` (`Ast` or `Int`)."""
    return SubString(s, offset, length)


def SubSeq(s: Ast, offset: Int, length: Int) raises -> Ast:
    """Extract a subsequence of `s` starting at integer `offset` with integer `length`."""
    return SubString(s, offset, length)


def Unit(elem: Ast) raises -> Ast:
    """Create a singleton sequence `[elem]` (`Z3_mk_seq_unit`)."""
    return elem.ctx().mk_seq_unit(elem)


def Empty(sort: Sort) raises -> Ast:
    """Create an empty sequence or empty regex of `sort`."""
    var c = sort.ctx()
    var sk = c.get_sort_kind(sort)
    if sk.value == 12:  # RE_SORT
        return c.mk_re_empty(sort)
    return c.mk_seq_empty(sort)


def Full(re_sort: Sort) raises -> Ast:
    """Create the universal regex matching all strings/sequences of `re_sort`."""
    return re_sort.ctx().mk_re_full(re_sort)


def AllChar(re_sort: Sort) raises -> Ast:
    """Create the wildcard regex matching any single character of `re_sort`."""
    return re_sort.ctx().mk_re_allchar(re_sort)


def Diff(r1: Ast, r2: Ast) raises -> Ast:
    """Regular-expression difference `r1 \\ r2` (`Z3_mk_re_diff`)."""
    r1._check_same_ctx(r2)
    return r1.ctx().mk_re_diff(r1, r2)


def ReSort(seq_sort: Sort) raises -> Sort:
    """Create the regular-expression sort over `seq_sort`."""
    return seq_sort.ctx().mk_re_sort(seq_sort)


def StrToCode(s: Ast) raises -> Ast:
    """Return the Unicode code point of a 1-character string `s` (`-1` otherwise)."""
    return s.ctx().mk_string_to_code(s)


def StrFromCode(n: Ast) raises -> Ast:
    """Convert Unicode code point `Int` `n` to a 1-character string."""
    return n.ctx().mk_string_from_code(n)


def SeqMap(f: Ast, s: Ast) raises -> Ast:
    """Map array/lambda function `f` over sequence `s` (`Z3_mk_seq_map`)."""
    f._check_same_ctx(s)
    return s.ctx().mk_seq_map(f, s)


def SeqMapI(f: Ast, i: Ast, s: Ast) raises -> Ast:
    """Map indexed function `f` over sequence `s` starting at index `i` (`Z3_mk_seq_mapi`)."""
    f._check_same_ctx(i)
    f._check_same_ctx(s)
    return s.ctx().mk_seq_mapi(f, i, s)


def SeqFoldLeft(f: Ast, init: Ast, s: Ast) raises -> Ast:
    """Left-fold sequence `s` with binary function `f` and initial accumulator `init`."""
    f._check_same_ctx(init)
    f._check_same_ctx(s)
    return s.ctx().mk_seq_foldl(f, init, s)


def SeqFoldLeftI(f: Ast, i: Ast, init: Ast, s: Ast) raises -> Ast:
    """Indexed left-fold over sequence `s`."""
    f._check_same_ctx(i)
    f._check_same_ctx(init)
    f._check_same_ctx(s)
    return s.ctx().mk_seq_foldli(f, i, init, s)


def SeqPower(s: Ast, n: Ast) raises -> Ast:
    """Repeat sequence `s` `n` times (`Z3_mk_seq_power`)."""
    s._check_same_ctx(n)
    return s.ctx().mk_seq_power(s, n)


def CharSort(ctx: Context) raises -> Sort:
    """Return Z3's Unicode Character sort."""
    return ctx.mk_char_sort()


def CharVal(code_point: Int, ctx: Context) raises -> Ast:
    """Create a Character literal from Unicode `code_point`."""
    if code_point < 0:
        raise Error("z3_mojo: CharVal code_point must be non-negative")
    return ctx.mk_char(UInt32(code_point))


def CharToInt(ch: Ast) raises -> Ast:
    """Convert Character AST `ch` to its `Int` Unicode code point."""
    return ch.ctx().mk_char_to_int(ch)


def CharToBv(ch: Ast) raises -> Ast:
    """Convert Character AST `ch` to a BitVector."""
    return ch.ctx().mk_char_to_bv(ch)


def CharFromBv(bv: Ast) raises -> Ast:
    """Convert BitVector AST `bv` to a Character."""
    return bv.ctx().mk_char_from_bv(bv)


def CharIsDigit(ch: Ast) raises -> Ast:
    """Predicate asserting Character AST `ch` is an ASCII decimal digit."""
    return ch.ctx().mk_char_is_digit(ch)


def RoundNearestTiesToEven(ctx: Context) raises -> Ast:
    """Rounding mode: Round Nearest Ties to Even (alias for `RNE(ctx)`)."""
    return RNE(ctx)


def RoundNearestTiesToAway(ctx: Context) raises -> Ast:
    """Rounding mode: Round Nearest Ties to Away (alias for `RNA(ctx)`)."""
    return RNA(ctx)


def RoundTowardPositive(ctx: Context) raises -> Ast:
    """Rounding mode: Round Toward Positive (alias for `RTP(ctx)`)."""
    return RTP(ctx)


def RoundTowardNegative(ctx: Context) raises -> Ast:
    """Rounding mode: Round Toward Negative (alias for `RTN(ctx)`)."""
    return RTN(ctx)


def RoundTowardZero(ctx: Context) raises -> Ast:
    """Rounding mode: Round Toward Zero (alias for `RTZ(ctx)`)."""
    return RTZ(ctx)


def fpFP(sgn: Ast, exp: Ast, sig: Ast) raises -> Ast:
    """Assemble an IEEE-754 float from sign (1-bit BV), exponent BV, and significand BV."""
    sgn._check_same_ctx(exp)
    sgn._check_same_ctx(sig)
    return sgn.ctx().mk_fpa_fp(sgn, exp, sig)


def fpInfinity(sort: Sort, negative: Bool) raises -> Ast:
    """Create `+oo` (`negative=False`) or `-oo` (`negative=True`) of `sort`."""
    return sort.ctx().mk_fpa_inf(sort, negative)


def fpZero(sort: Sort, negative: Bool) raises -> Ast:
    """Create `+0.0` (`negative=False`) or `-0.0` (`negative=True`) of `sort`."""
    return sort.ctx().mk_fpa_zero(sort, negative)


def FiniteDomainSort(name: String, size: Int, ctx: Context) raises -> Sort:
    """Create a finite-domain sort of cardinality `size`."""
    if size <= 0:
        raise Error("z3_mojo: FiniteDomainSort size must be positive")
    return ctx.mk_finite_domain_sort(ctx.mk_symbol(name), UInt64(size))


def FiniteDomainVal(val: Int, sort: Sort) raises -> Ast:
    """Create a finite-domain numeral of `sort`."""
    return sort.ctx().mk_numeral(String(val), sort)
