# Part 3: Theories in practice — BitVectors, FPA, Strings, Arrays, and Datatypes

Z3's real power comes from combining theories that match real software types:
fixed-width integers, IEEE-754 floats, strings and regular expressions,
functional arrays, algebraic/polymorphic datatypes, and Z3 5.x finite sets and
finite fields.

Full runnable file: `docs/examples/tutorial_03_theories.mojo`.

## 1. BitVectors: proving overflow safety

Fixed-width bitvectors model two's-complement machine arithmetic exactly. Use
signed comparisons (`<`, `<=`) or unsigned helpers (`ULT`, `ULE`, `UGT`, `UGE`,
`UDiv`, `URem`, `LShR`) plus overflow predicates (`BVAddNoOverflow`, etc.).

To prove a safety property, assert its **negation** and check for `unsat`:

```mojo
from z3_mojo import BVAddNoOverflow, BitVec, BitVecVal, Context, Not, Solver, ULE, unsat

var ctx = Context()
var s_bv = Solver(ctx)
var a = BitVec("a", 8, ctx)
var b = BitVec("b", 8, ctx)

# Prove: if unsigned a <= 100 and b <= 100, then a + b never overflows uint8.
s_bv.add(ULE(a, BitVecVal(100, 8, ctx)), ULE(b, BitVecVal(100, 8, ctx)))
s_bv.add(Not(BVAddNoOverflow(a, b, False)))
assert_equal(s_bv.check(), unsat)
```

## 2. IEEE-754 floating point: catching non-associativity

Floating-point sorts use `Float16Sort`..`Float128Sort` (or `FloatHalf`,
`FloatSingle`, `FloatDouble`, `FloatQuadruple`) so they never shadow Mojo's
built-in float types. Here we ask Z3 to find three finite 32-bit floats where
`(a + b) + c != a + (b + c)` under round-nearest-even (`RNE`):

```mojo
from z3_mojo import FP, Float32Sort, RNE, fpAdd, fpEQ, fpIsInf, fpIsNaN, sat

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
print("Float32 non-associativity found: fa =", s_fp.model()[fa].value())
```

## 3. Strings and regular expressions

Z3's string and regex solver can synthesize strings that simultaneously match a
regular expression, length constraints, and parsed numeric bounds:

```mojo
from z3_mojo import Concat, Eq, InRe, Length, Loop, Range, Re, StrToInt, StringVar, SubString

var s_str = Solver(ctx)
var code = StringVar("code", ctx)
var digit = Range("0", "9", ctx)
var pat = Concat(Re("INV-", ctx), Loop(digit, 4, 4))
var num_part = SubString(code, 4, 4)

s_str.add(InRe(code, pat), Eq(Length(code), 8), StrToInt(num_part) > 2025)
assert_equal(s_str.check(), sat)
print("Synthesized string:", s_str.model()[code].value())
```

## 4. Arrays and `Lambda`

Arrays support `K(domain, val)` for constant arrays, `Store` / `Update`,
indexing `arr[i]`, and `Lambda(var, body)` for point-wise array definitions:

```mojo
from z3_mojo import IntSort, IntVal, IntVar, K, Lambda, Ne, Store

var s_arr = Solver(ctx)
var idx = IntVar("idx", ctx)
var base = K(IntSort(ctx), IntVal(0, ctx))
var updated = Store(base, 7, 99)
var shifted = Lambda(idx, updated[idx] + 1)

s_arr.add(Ne(shifted[7], 100))
assert_equal(s_arr.check(), unsat)
```

## 5. Polymorphic algebraic datatypes

Declare type variables with `DeclareTypeVar`, build a `Datatype` using
`DatatypeField`, finalize it with `CreatePolymorphicDatatype`, and instantiate
it at concrete sorts with `DatatypeSort` + `DatatypeResult.from_sort`:

```mojo
from z3_mojo import (
    CreatePolymorphicDatatype, Datatype, DatatypeField, DatatypeResult, DatatypeSort, DeclareTypeVar
)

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
```

For mutually recursive datatypes (like `Expr` and `Stmt`), build multiple
`Datatype` builders using `DatatypeField.mutual_ref(name, index)` and finalize
them together with `CreateDatatypes`.

## 6. Z3 5.x theories: Finite Sets and Finite Fields

Z3 5.x adds native finite sets with exact cardinality (`FiniteSetSize`) and
prime finite fields `GF(p)` (solved via `SolverFor("QF_FF", ctx)`):

```mojo
from z3_mojo import (
    FiniteFieldElem, FiniteFieldSort, FiniteFieldVal,
    FiniteSetMember, FiniteSetSize, FiniteSetUnion, Singleton, SolverFor,
)

var s_fs = Solver(ctx)
var u = FiniteSetUnion(Singleton(IntVal(1, ctx)), Singleton(IntVal(2, ctx)))
s_fs.add(FiniteSetMember(IntVal(2, ctx), u), Eq(FiniteSetSize(u), 2))
assert_equal(s_fs.check(), sat)

var gf17 = FiniteFieldSort(17, ctx)
var fx = FiniteFieldElem("fx", gf17)
var s_ff = SolverFor("QF_FF", ctx)
s_ff.add(Eq(fx * fx, FiniteFieldVal(2, gf17)))  # x^2 == 2 (mod 17) -> 6 or 11
assert_equal(s_ff.check(), sat)
print("GF(17) root of x^2 = 2:", s_ff.model()[fx].value())
```

Running `tutorial_03_theories.mojo` produces:

```text
BitVector unsigned overflow safety: proved
Float32 non-associativity found: fa = (fp #b0 #x0b #b10000000000000011100110)
Synthesized string: "INV-2102"
Array + Lambda property: proved
Polymorphic Pair[Int] check: proved
GF(17) root of x^2 = 2: (as ff6 (_ FiniteField 17))
```

## Try it yourself

1. Change the bitvector bound from `100` to `150` and inspect the overflow
   counterexample model Z3 produces when `check()` becomes `sat`.
2. Add a constraint to the string example requiring the invoice number to be
   divisible by 5 (`Eq(StrToInt(num_part) % 5, 0)`).
3. Use `FiniteFieldSort(17, ctx)` to prove there is no `x` in `GF(17)` with
   `x * x == 3`.

Next: [Part 4: Quantifiers, reachability, and exact real closed fields](part4-quantifiers-rcf.md).
