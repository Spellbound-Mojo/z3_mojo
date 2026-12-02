"""Pythonic convenience constructors and formula combinators on top of `z3_mojo.api`.

All variable and numeral constructors take an explicit `Context` (or infer it
from their `Sort` / `Ast` arguments) so there is no hidden global context.
Single `Int`/`Bool`/`String` constructors use `IntVar`/`BoolVar`/`StringVar`
to avoid shadowing Mojo's built-in `Int`, `Bool`, and `String` types.
"""

from apn_mojo import Integer, Rational
from .api import (
    App, Ast, CheckResult, Context, FuncDecl, Model, ParamDescrs, Params, Pattern, Probe, Solver, Sort, Symbol, Tactic,
    get_full_version, global_param_get, global_param_reset_all, global_param_set,
)
from .enums import AstKind, DeclKind, SortKind


def _split_names(names: String) -> List[String]:
    var out = List[String]()
    for part in names.split():
        var s = String(part)
        if s.byte_length() > 0:
            out.append(s)
    return out^


def _check_all_same_ctx(args: List[Ast]) raises -> Context:
    if len(args) == 0:
        raise Error("z3_mojo: expected at least one Ast argument")
    var c = args[0].ctx()
    for i in range(1, len(args)):
        args[0]._check_same_ctx(args[i])
    return c^


def _coerce_for_sort(ctx: Context, sort: Sort, val: Int) raises -> Ast:
    var sk = ctx.get_sort_kind(sort)
    if sk == SortKind.INT_SORT:
        return ctx.mk_int(val)
    if sk == SortKind.REAL_SORT:
        return ctx.mk_real(val)
    if sk == SortKind.BV_SORT:
        return ctx.mk_bv(val, Int(ctx.get_bv_sort_size(sort)))
    raise Error("z3_mojo: cannot coerce Int literal to target Sort")


def _coerce_for_sort(ctx: Context, sort: Sort, val: Integer) raises -> Ast:
    var sk = ctx.get_sort_kind(sort)
    if sk == SortKind.INT_SORT:
        return ctx.mk_integer(val)
    if sk == SortKind.REAL_SORT:
        return ctx.mk_real(Rational(val))
    if sk == SortKind.BV_SORT:
        if val < Integer(0):
            return -ctx.mk_numeral(String(-val), sort)
        return ctx.mk_numeral(String(val), sort)
    raise Error("z3_mojo: cannot coerce Integer literal to target Sort")


def _coerce_for_sort(ctx: Context, sort: Sort, val: Rational) raises -> Ast:
    var sk = ctx.get_sort_kind(sort)
    if sk == SortKind.REAL_SORT:
        return ctx.mk_real(val)
    if sk == SortKind.INT_SORT:
        if val.denominator() == Integer(1):
            return ctx.mk_integer(val.numerator())
        raise Error("z3_mojo: cannot coerce non-integer Rational to Int sort")
    raise Error("z3_mojo: cannot coerce Rational literal to target Sort")


def _coerce_for_sort(ctx: Context, sort: Sort, val: Bool) raises -> Ast:
    if ctx.get_sort_kind(sort) != SortKind.BOOL_SORT:
        raise Error("z3_mojo: cannot coerce Bool literal to non-Bool sort")
    return ctx.mk_bool(val)


# ---------------------------------------------------------------------------
# Variables, constants, and function declarations
# ---------------------------------------------------------------------------


def BoolVar(name: String, ctx: Context) raises -> Ast:
    """Create a Boolean constant (variable) named `name`."""
    return ctx.mk_bool_const(name)


def Bools(names: String, ctx: Context) raises -> List[Ast]:
    """Create whitespace-separated Boolean variables (e.g. `Bools("p q r", ctx)`)."""
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(ctx.mk_bool_const(parts[i]))
    return out^


def IntVar(name: String, ctx: Context) raises -> Ast:
    """Create an Int constant (variable) named `name`."""
    return ctx.mk_int_const(name)


def Ints(names: String, ctx: Context) raises -> List[Ast]:
    """Create whitespace-separated Int variables (e.g. `Ints("x y z", ctx)`)."""
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(ctx.mk_int_const(parts[i]))
    return out^


def Real(name: String, ctx: Context) raises -> Ast:
    """Create a Real constant (variable) named `name`."""
    return ctx.mk_real_const(name)


def RealVar(name: String, ctx: Context) raises -> Ast:
    """Alias for `Real(name, ctx)`."""
    return ctx.mk_real_const(name)


def Reals(names: String, ctx: Context) raises -> List[Ast]:
    """Create whitespace-separated Real variables (e.g. `Reals("x y z", ctx)`)."""
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(ctx.mk_real_const(parts[i]))
    return out^


def BitVec(name: String, bits: Int, ctx: Context) raises -> Ast:
    """Create a BitVector constant of width `bits` named `name`."""
    return ctx.mk_bv_const(name, bits)


def BitVecs(names: String, bits: Int, ctx: Context) raises -> List[Ast]:
    """Create whitespace-separated BitVector variables of width `bits`."""
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(ctx.mk_bv_const(parts[i], bits))
    return out^


def StringVar(name: String, ctx: Context) raises -> Ast:
    """Create a String constant (variable) named `name`."""
    return ctx.mk_const(name, ctx.string_sort())


def ArrayVar(name: String, domain: Sort, range_: Sort) raises -> Ast:
    """Create an Array constant mapping `domain` to `range_`."""
    var c = domain.ctx()
    return c.mk_const(name, c.array_sort(domain, range_))


def Const(name: String, sort: Sort) raises -> Ast:
    """Create a constant of arbitrary `sort`."""
    return sort.ctx().mk_const(name, sort)


def Function(name: String, domain: Sort, range_: Sort) raises -> FuncDecl:
    """Declare a unary uninterpreted function `name: domain -> range_`."""
    var dom: List[Sort] = [domain]
    return domain.ctx().mk_func_decl(name, dom, range_)


def Function(name: String, d1: Sort, d2: Sort, range_: Sort) raises -> FuncDecl:
    """Declare a binary uninterpreted function `name: (d1, d2) -> range_`."""
    var dom: List[Sort] = [d1, d2]
    return d1.ctx().mk_func_decl(name, dom, range_)


def Function(name: String, d1: Sort, d2: Sort, d3: Sort, range_: Sort) raises -> FuncDecl:
    """Declare a ternary uninterpreted function `name: (d1, d2, d3) -> range_`."""
    var dom: List[Sort] = [d1, d2, d3]
    return d1.ctx().mk_func_decl(name, dom, range_)


def Function(name: String, domain: List[Sort], range_: Sort) raises -> FuncDecl:
    """Declare an n-ary uninterpreted function `name: domain -> range_`."""
    return range_.ctx().mk_func_decl(name, domain, range_)


# ---------------------------------------------------------------------------
# Exact numerals and literals
# ---------------------------------------------------------------------------


def BoolVal(v: Bool, ctx: Context) raises -> Ast:
    """Create a Boolean literal (`true` or `false`)."""
    return ctx.mk_bool(v)


def IntVal(v: Int, ctx: Context) raises -> Ast:
    """Create an Int numeral from `Int`."""
    return ctx.mk_int(v)


def IntVal(v: Integer, ctx: Context) raises -> Ast:
    """Create an arbitrary-precision Int numeral from `apn_mojo.Integer`."""
    return ctx.mk_integer(v)


def RealVal(v: Int, ctx: Context) raises -> Ast:
    """Create a Real numeral from `Int`."""
    return ctx.mk_real(v)


def RealVal(num: Int, den: Int, ctx: Context) raises -> Ast:
    """Create an exact Real rational numeral `num / den`."""
    return ctx.mk_real(Rational(num, den))


def RealVal(v: Integer, ctx: Context) raises -> Ast:
    """Create an exact Real numeral from `apn_mojo.Integer`."""
    return ctx.mk_real(Rational(v))


def RealVal(v: Rational, ctx: Context) raises -> Ast:
    """Create an exact Real numeral from `apn_mojo.Rational`."""
    return ctx.mk_real(v)


def RealVal(s: String, ctx: Context) raises -> Ast:
    """Create an exact Real numeral from a decimal or fraction string (e.g. `'1/3'` or `'0.25'`)."""
    return ctx.mk_numeral(s, ctx.real_sort())


def BitVecVal(v: Int, bits: Int, ctx: Context) raises -> Ast:
    """Create a BitVector numeral of width `bits` from `Int`."""
    return ctx.mk_bv(v, bits)


def BitVecVal(v: Integer, bits: Int, ctx: Context) raises -> Ast:
    """Create a BitVector numeral of width `bits` from `apn_mojo.Integer`."""
    var s = ctx.bv_sort(bits)
    if v < Integer(0):
        return -ctx.mk_numeral(String(-v), s)
    return ctx.mk_numeral(String(v), s)


def StringVal(s: String, ctx: Context) raises -> Ast:
    """Create a Z3 String literal."""
    return ctx.mk_string(s)


# ---------------------------------------------------------------------------
# Logical combinators, equality, and arithmetic aggregates
# ---------------------------------------------------------------------------


def And(*args: Ast) raises -> Ast:
    """Build a conjunction `(and a1 a2 ...)` from one or more Boolean ASTs."""
    var lst = List[Ast](capacity=len(args))
    for i in range(len(args)):
        lst.append(args[i])
    return And(lst)


def And(args: List[Ast]) raises -> Ast:
    """Build a conjunction `(and ...)` from a non-empty list of Boolean ASTs."""
    var c = _check_all_same_ctx(args)
    if len(args) == 1:
        return args[0]
    return c.mk_and(args)


def Or(*args: Ast) raises -> Ast:
    """Build a disjunction `(or a1 a2 ...)` from one or more Boolean ASTs."""
    var lst = List[Ast](capacity=len(args))
    for i in range(len(args)):
        lst.append(args[i])
    return Or(lst)


def Or(args: List[Ast]) raises -> Ast:
    """Build a disjunction `(or ...)` from a non-empty list of Boolean ASTs."""
    var c = _check_all_same_ctx(args)
    if len(args) == 1:
        return args[0]
    return c.mk_or(args)


def Not(a: Ast) raises -> Ast:
    """Build logical negation `(not a)`."""
    return a.ctx().mk_not(a)


def Implies(a: Ast, b: Ast) raises -> Ast:
    """Build logical implication `(=> a b)`."""
    return a.implies(b)


def Xor(a: Ast, b: Ast) raises -> Ast:
    """Build logical exclusive-OR `(xor a b)`."""
    a._check_same_ctx(b)
    return a.ctx().mk_xor(a, b)


def If(cond: Ast, then_ast: Ast, else_ast: Ast) raises -> Ast:
    """Build an if-then-else expression `(ite cond then_ast else_ast)` (branches may be `Ast`, `Int`, `Integer`, `Rational`, or `Bool`)."""
    cond._check_same_ctx(then_ast)
    cond._check_same_ctx(else_ast)
    return cond.ctx().mk_ite(cond, then_ast, else_ast)


def If(cond: Ast, then_ast: Ast, else_val: Int) raises -> Ast:
    """Build `(ite cond then_ast else_val)` coercing `else_val` to the sort of `then_ast`."""
    return If(cond, then_ast, then_ast._coerce_int(else_val))


def If(cond: Ast, then_val: Int, else_ast: Ast) raises -> Ast:
    """Build `(ite cond then_val else_ast)` coercing `then_val` to the sort of `else_ast`."""
    return If(cond, else_ast._coerce_int(then_val), else_ast)


def If(cond: Ast, then_ast: Ast, else_val: Integer) raises -> Ast:
    """Build `(ite cond then_ast else_val)` coercing `else_val` to the sort of `then_ast`."""
    return If(cond, then_ast, then_ast._coerce_integer(else_val))


def If(cond: Ast, then_val: Integer, else_ast: Ast) raises -> Ast:
    """Build `(ite cond then_val else_ast)` coercing `then_val` to the sort of `else_ast`."""
    return If(cond, else_ast._coerce_integer(then_val), else_ast)


def If(cond: Ast, then_ast: Ast, else_val: Rational) raises -> Ast:
    """Build `(ite cond then_ast else_val)` coercing `else_val` to the sort of `then_ast`."""
    return If(cond, then_ast, then_ast._coerce_rational(else_val))


def If(cond: Ast, then_val: Rational, else_ast: Ast) raises -> Ast:
    """Build `(ite cond then_val else_ast)` coercing `then_val` to the sort of `else_ast`."""
    return If(cond, else_ast._coerce_rational(then_val), else_ast)


def If(cond: Ast, then_ast: Ast, else_val: Bool) raises -> Ast:
    """Build `(ite cond then_ast else_val)` coercing `else_val` to `Bool` sort."""
    return If(cond, then_ast, then_ast._coerce_bool(else_val))


def If(cond: Ast, then_val: Bool, else_ast: Ast) raises -> Ast:
    """Build `(ite cond then_val else_ast)` coercing `then_val` to `Bool` sort."""
    return If(cond, else_ast._coerce_bool(then_val), else_ast)


def If(cond: Ast, then_val: Int, else_val: Int) raises -> Ast:
    """Build an `Int`-sorted if-then-else expression from two `Int` literals."""
    var c = cond.ctx()
    return c.mk_ite(cond, c.mk_int(then_val), c.mk_int(else_val))


def If(cond: Ast, then_val: Integer, else_val: Integer) raises -> Ast:
    """Build an `Int`-sorted if-then-else expression from two `Integer` literals."""
    var c = cond.ctx()
    return c.mk_ite(cond, c.mk_integer(then_val), c.mk_integer(else_val))


def If(cond: Ast, then_val: Rational, else_val: Rational) raises -> Ast:
    """Build a `Real`-sorted if-then-else expression from two `Rational` literals."""
    var c = cond.ctx()
    return c.mk_ite(cond, c.mk_real(then_val), c.mk_real(else_val))


def If(cond: Ast, then_val: Bool, else_val: Bool) raises -> Ast:
    """Build a `Bool`-sorted if-then-else expression from two `Bool` literals."""
    var c = cond.ctx()
    return c.mk_ite(cond, c.mk_bool(then_val), c.mk_bool(else_val))


def Eq(a: Ast, b: Ast) raises -> Ast:
    """Build a Z3 equality formula `(= a b)` (accepts `Ast`, `Int`, `Integer`, `Rational`, `Bool`, or `String` RHS)."""
    return a.eq(b)


def Eq(a: Ast, b: Int) raises -> Ast:
    """Build a Z3 equality formula `(= a b)` coercing `Int` literal `b` to the sort of `a`."""
    return a.eq(b)


def Eq(a: Ast, b: Integer) raises -> Ast:
    """Build a Z3 equality formula `(= a b)` coercing `Integer` literal `b` to the sort of `a`."""
    return a.eq(b)


def Eq(a: Ast, b: Rational) raises -> Ast:
    """Build a Z3 equality formula `(= a b)` coercing `Rational` literal `b` to the sort of `a`."""
    return a.eq(b)


def Eq(a: Ast, b: Bool) raises -> Ast:
    """Build a Z3 equality formula `(= a b)` coercing `Bool` literal `b` to `Bool` sort."""
    return a.eq(b)


def Eq(a: Ast, b: String) raises -> Ast:
    """Build a Z3 equality formula `(= a b)` coercing `String` literal `b` to `String` sort."""
    return a.eq(b)


def Ne(a: Ast, b: Ast) raises -> Ast:
    """Build a Z3 disequality formula `(distinct a b)` (accepts `Ast`, `Int`, `Integer`, `Rational`, `Bool`, or `String` RHS)."""
    return a.ne(b)


def Ne(a: Ast, b: Int) raises -> Ast:
    """Build a Z3 disequality formula `(distinct a b)` coercing `Int` literal `b` to the sort of `a`."""
    return a.ne(b)


def Ne(a: Ast, b: Integer) raises -> Ast:
    """Build a Z3 disequality formula `(distinct a b)` coercing `Integer` literal `b` to the sort of `a`."""
    return a.ne(b)


def Ne(a: Ast, b: Rational) raises -> Ast:
    """Build a Z3 disequality formula `(distinct a b)` coercing `Rational` literal `b` to the sort of `a`."""
    return a.ne(b)


def Ne(a: Ast, b: Bool) raises -> Ast:
    """Build a Z3 disequality formula `(distinct a b)` coercing `Bool` literal `b` to `Bool` sort."""
    return a.ne(b)


def Ne(a: Ast, b: String) raises -> Ast:
    """Build a Z3 disequality formula `(distinct a b)` coercing `String` literal `b` to `String` sort."""
    return a.ne(b)


def Distinct(*args: Ast) raises -> Ast:
    """Build a pairwise-distinctness constraint `(distinct a1 a2 ...)`."""
    var lst = List[Ast](capacity=len(args))
    for i in range(len(args)):
        lst.append(args[i])
    return Distinct(lst)


def Distinct(args: List[Ast]) raises -> Ast:
    """Build a pairwise-distinctness constraint from a non-empty list of ASTs."""
    var c = _check_all_same_ctx(args)
    return c.mk_distinct(args)


def Sum(*args: Ast) raises -> Ast:
    """Sum one or more `Int`/`Real` (or `BitVec`) ASTs."""
    var lst = List[Ast](capacity=len(args))
    for i in range(len(args)):
        lst.append(args[i])
    return Sum(lst)


def Sum(args: List[Ast]) raises -> Ast:
    """Sum a non-empty list of `Int`/`Real` (or `BitVec`) ASTs."""
    var c = _check_all_same_ctx(args)
    if len(args) == 1:
        return args[0]
    if args[0]._sort_kind() == SortKind.BV_SORT:
        var acc = args[0]
        for i in range(1, len(args)):
            acc = acc + args[i]
        return acc
    return c.mk_add(args)


def Product(*args: Ast) raises -> Ast:
    """Multiply one or more `Int`/`Real` (or `BitVec`) ASTs."""
    var lst = List[Ast](capacity=len(args))
    for i in range(len(args)):
        lst.append(args[i])
    return Product(lst)


def Product(args: List[Ast]) raises -> Ast:
    """Multiply a non-empty list of `Int`/`Real` (or `BitVec`) ASTs."""
    var c = _check_all_same_ctx(args)
    if len(args) == 1:
        return args[0]
    if args[0]._sort_kind() == SortKind.BV_SORT:
        var acc = args[0]
        for i in range(1, len(args)):
            acc = acc * args[i]
        return acc
    return c.mk_mul(args)


# ---------------------------------------------------------------------------
# Quantifiers, patterns, weights, and one-shot prove / solve
# ---------------------------------------------------------------------------


def MultiPattern(*terms: Ast) raises -> Pattern:
    """Create a quantifier E-matching trigger pattern from one or more ASTs."""
    var lst = List[Ast](capacity=len(terms))
    for i in range(len(terms)):
        lst.append(terms[i])
    return MultiPattern(lst)


def MultiPattern(terms: List[Ast]) raises -> Pattern:
    """Create a quantifier E-matching trigger pattern from a non-empty list of ASTs."""
    var c = _check_all_same_ctx(terms)
    return c.mk_pattern(terms)


def _mk_quant_ex(
    is_forall: Bool,
    bounds: List[Ast],
    body: Ast,
    patterns: List[Pattern],
    no_patterns: List[Ast],
    weight: Int,
    qid: String,
    skolem_id: String,
) raises -> Ast:
    if weight < 0:
        raise Error("z3_mojo: quantifier weight must be non-negative")
    var c = _check_all_same_ctx(bounds)
    bounds[0]._check_same_ctx(body)
    var apps = List[App](capacity=len(bounds))
    for i in range(len(bounds)):
        apps.append(c.to_app(bounds[i]))
    var qsym = c.mk_symbol(qid)
    var ssym = c.mk_symbol(skolem_id)
    return c.mk_quantifier_const_ex(
        is_forall, UInt32(weight), qsym, ssym, apps, patterns, no_patterns, body
    )


def ForAll(bound: Ast, body: Ast) raises -> Ast:
    """Build a universally quantified formula `forall bound. body`."""
    bound._check_same_ctx(body)
    var vars: List[Ast] = [bound]
    return bound.ctx().mk_forall(vars, body)


def ForAll(bounds: List[Ast], body: Ast) raises -> Ast:
    """Build a universally quantified formula over all variables in `bounds`."""
    var c = _check_all_same_ctx(bounds)
    bounds[0]._check_same_ctx(body)
    return c.mk_forall(bounds, body)


def ForAll(
    bound: Ast,
    body: Ast,
    patterns: List[Pattern],
    weight: Int = 0,
    qid: String = "",
    skolem_id: String = "",
) raises -> Ast:
    """Build a universally quantified formula with explicit E-matching `patterns`, `weight`, and `qid`."""
    var vars: List[Ast] = [bound]
    return _mk_quant_ex(True, vars, body, patterns, List[Ast](), weight, qid, skolem_id)


def ForAll(
    bounds: List[Ast],
    body: Ast,
    patterns: List[Pattern],
    weight: Int = 0,
    qid: String = "",
    skolem_id: String = "",
) raises -> Ast:
    """Build a universally quantified formula over `bounds` with `patterns`, `weight`, and `qid`."""
    return _mk_quant_ex(True, bounds, body, patterns, List[Ast](), weight, qid, skolem_id)


def ForAll(
    bounds: List[Ast],
    body: Ast,
    patterns: List[Pattern],
    no_patterns: List[Ast],
    weight: Int = 0,
    qid: String = "",
    skolem_id: String = "",
) raises -> Ast:
    """Build a universally quantified formula with both `patterns` and `no_patterns`."""
    return _mk_quant_ex(True, bounds, body, patterns, no_patterns, weight, qid, skolem_id)


def Exists(bound: Ast, body: Ast) raises -> Ast:
    """Build an existentially quantified formula `exists bound. body`."""
    bound._check_same_ctx(body)
    var vars: List[Ast] = [bound]
    return bound.ctx().mk_exists(vars, body)


def Exists(bounds: List[Ast], body: Ast) raises -> Ast:
    """Build an existentially quantified formula over all variables in `bounds`."""
    var c = _check_all_same_ctx(bounds)
    bounds[0]._check_same_ctx(body)
    return c.mk_exists(bounds, body)


def Exists(
    bound: Ast,
    body: Ast,
    patterns: List[Pattern],
    weight: Int = 0,
    qid: String = "",
    skolem_id: String = "",
) raises -> Ast:
    """Build an existentially quantified formula with explicit E-matching `patterns`, `weight`, and `qid`."""
    var vars: List[Ast] = [bound]
    return _mk_quant_ex(False, vars, body, patterns, List[Ast](), weight, qid, skolem_id)


def Exists(
    bounds: List[Ast],
    body: Ast,
    patterns: List[Pattern],
    weight: Int = 0,
    qid: String = "",
    skolem_id: String = "",
) raises -> Ast:
    """Build an existentially quantified formula over `bounds` with `patterns`, `weight`, and `qid`."""
    return _mk_quant_ex(False, bounds, body, patterns, List[Ast](), weight, qid, skolem_id)


def Exists(
    bounds: List[Ast],
    body: Ast,
    patterns: List[Pattern],
    no_patterns: List[Ast],
    weight: Int = 0,
    qid: String = "",
    skolem_id: String = "",
) raises -> Ast:
    """Build an existentially quantified formula with both `patterns` and `no_patterns`."""
    return _mk_quant_ex(False, bounds, body, patterns, no_patterns, weight, qid, skolem_id)


def prove(claim: Ast) raises -> CheckResult:
    """Check validity of `claim` by testing `Not(claim)`.

    Returns `CHECK_UNSAT` when `claim` is proved valid, `CHECK_SAT` when a
    counterexample exists, or `CHECK_UNKNOWN` if the solver could not decide.
    """
    var s = Solver(claim.ctx())
    s.add(Not(claim))
    return s.check()


def solve(*constraints: Ast) raises -> Optional[Model]:
    """Check one or more constraints in a fresh `Solver` and return a `Model` if satisfiable."""
    var lst = List[Ast](capacity=len(constraints))
    for i in range(len(constraints)):
        lst.append(constraints[i])
    return solve(lst)


def solve(constraints: List[Ast]) raises -> Optional[Model]:
    """Check a non-empty list of constraints in a fresh `Solver` and return a `Model` if satisfiable."""
    var c = _check_all_same_ctx(constraints)
    var s = Solver(c)
    s.add(constraints)
    if s.check().is_sat():
        return s.get_model()
    return None


# ---------------------------------------------------------------------------
# Arrays, numeric conversions, and unsigned / structural BitVector operations
# ---------------------------------------------------------------------------


def Select(arr: Ast, idx: Ast) raises -> Ast:
    """Array select `arr[idx]`."""
    return arr[idx]


def Select(arr: Ast, idx: Int) raises -> Ast:
    """Array select `arr[idx]` with `Int` index coerced to the array domain."""
    return arr[idx]


def Store(arr: Ast, idx: Ast, val: Ast) raises -> Ast:
    """Array store returning an updated array with `arr[idx] = val` (accepts `Ast`, `Int`, `Integer`, `Rational`, or `Bool` literals)."""
    arr._check_same_ctx(idx)
    arr._check_same_ctx(val)
    return arr.ctx().mk_store(arr, idx, val)


def Store(arr: Ast, idx: Int, val: Ast) raises -> Ast:
    """Array store with `Int` index coerced to the array domain sort."""
    var c = arr.ctx()
    var dom = c.get_array_sort_domain(arr.sort())
    return Store(arr, _coerce_for_sort(c, dom, idx), val)


def Store(arr: Ast, idx: Ast, val: Int) raises -> Ast:
    """Array store with `Int` value coerced to the array range sort."""
    var c = arr.ctx()
    var rng = c.get_array_sort_range(arr.sort())
    return Store(arr, idx, _coerce_for_sort(c, rng, val))


def Store(arr: Ast, idx: Int, val: Int) raises -> Ast:
    """Array store with `Int` index and value coerced to the array domain and range sorts."""
    var c = arr.ctx()
    var dom = c.get_array_sort_domain(arr.sort())
    var rng = c.get_array_sort_range(arr.sort())
    return Store(arr, _coerce_for_sort(c, dom, idx), _coerce_for_sort(c, rng, val))


def Store(arr: Ast, idx: Ast, val: Integer) raises -> Ast:
    """Array store with `Integer` value coerced to the array range sort."""
    var c = arr.ctx()
    var rng = c.get_array_sort_range(arr.sort())
    return Store(arr, idx, _coerce_for_sort(c, rng, val))


def Store(arr: Ast, idx: Ast, val: Rational) raises -> Ast:
    """Array store with `Rational` value coerced to the array range sort."""
    var c = arr.ctx()
    var rng = c.get_array_sort_range(arr.sort())
    return Store(arr, idx, _coerce_for_sort(c, rng, val))


def Store(arr: Ast, idx: Ast, val: Bool) raises -> Ast:
    """Array store with `Bool` value coerced to the array range sort."""
    var c = arr.ctx()
    var rng = c.get_array_sort_range(arr.sort())
    return Store(arr, idx, _coerce_for_sort(c, rng, val))


def ToReal(a: Ast) raises -> Ast:
    """Convert an `Int` AST to `Real` (`Z3_mk_int2real`)."""
    return a.ctx().mk_int2real(a)


def ToInt(a: Ast) raises -> Ast:
    """Convert a `Real` AST to `Int` via floor (`Z3_mk_real2int`)."""
    return a.ctx().mk_real2int(a)


def ULT(a: Ast, b: Ast) raises -> Ast:
    """Unsigned BitVector less-than (`Z3_mk_bvult`; RHS may be `Ast`, `Int`, or `Integer`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvult(a, b)


def ULT(a: Ast, b: Int) raises -> Ast:
    """Unsigned BitVector less-than with `Int` literal RHS coerced to the sort of `a`."""
    return ULT(a, a._coerce_int(b))


def ULT(a: Ast, b: Integer) raises -> Ast:
    """Unsigned BitVector less-than with `Integer` literal RHS coerced to the sort of `a`."""
    return ULT(a, a._coerce_integer(b))


def ULE(a: Ast, b: Ast) raises -> Ast:
    """Unsigned BitVector less-than-or-equal (`Z3_mk_bvule`; RHS may be `Ast`, `Int`, or `Integer`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvule(a, b)


def ULE(a: Ast, b: Int) raises -> Ast:
    """Unsigned BitVector less-than-or-equal with `Int` literal RHS coerced to the sort of `a`."""
    return ULE(a, a._coerce_int(b))


def ULE(a: Ast, b: Integer) raises -> Ast:
    """Unsigned BitVector less-than-or-equal with `Integer` literal RHS coerced to the sort of `a`."""
    return ULE(a, a._coerce_integer(b))


def UGT(a: Ast, b: Ast) raises -> Ast:
    """Unsigned BitVector greater-than (`Z3_mk_bvugt`; RHS may be `Ast`, `Int`, or `Integer`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvugt(a, b)


def UGT(a: Ast, b: Int) raises -> Ast:
    """Unsigned BitVector greater-than with `Int` literal RHS coerced to the sort of `a`."""
    return UGT(a, a._coerce_int(b))


def UGT(a: Ast, b: Integer) raises -> Ast:
    """Unsigned BitVector greater-than with `Integer` literal RHS coerced to the sort of `a`."""
    return UGT(a, a._coerce_integer(b))


def UGE(a: Ast, b: Ast) raises -> Ast:
    """Unsigned BitVector greater-than-or-equal (`Z3_mk_bvuge`; RHS may be `Ast`, `Int`, or `Integer`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvuge(a, b)


def UGE(a: Ast, b: Int) raises -> Ast:
    """Unsigned BitVector greater-than-or-equal with `Int` literal RHS coerced to the sort of `a`."""
    return UGE(a, a._coerce_int(b))


def UGE(a: Ast, b: Integer) raises -> Ast:
    """Unsigned BitVector greater-than-or-equal with `Integer` literal RHS coerced to the sort of `a`."""
    return UGE(a, a._coerce_integer(b))


def UDiv(a: Ast, b: Ast) raises -> Ast:
    """Unsigned BitVector division (`Z3_mk_bvudiv`; RHS may be `Ast` or `Int`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvudiv(a, b)


def UDiv(a: Ast, b: Int) raises -> Ast:
    """Unsigned BitVector division with `Int` literal RHS coerced to the sort of `a`."""
    return UDiv(a, a._coerce_int(b))


def URem(a: Ast, b: Ast) raises -> Ast:
    """Unsigned BitVector remainder (`Z3_mk_bvurem`; RHS may be `Ast` or `Int`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvurem(a, b)


def URem(a: Ast, b: Int) raises -> Ast:
    """Unsigned BitVector remainder with `Int` literal RHS coerced to the sort of `a`."""
    return URem(a, a._coerce_int(b))


def LShR(a: Ast, b: Ast) raises -> Ast:
    """Unsigned (logical) BitVector shift right (`Z3_mk_bvlshr`; shift amount may be `Ast` or `Int`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_bvlshr(a, b)


def LShR(a: Ast, b: Int) raises -> Ast:
    """Unsigned (logical) BitVector shift right by an `Int` literal shift amount."""
    return LShR(a, a._coerce_int(b))


def Concat(*args: Ast) raises -> Ast:
    """Concatenate one or more BitVectors (or Sequences/Strings)."""
    var lst = List[Ast](capacity=len(args))
    for i in range(len(args)):
        lst.append(args[i])
    return Concat(lst)


def Concat(args: List[Ast]) raises -> Ast:
    """Concatenate a non-empty list of BitVectors, Sequences/Strings, or Regular Expressions."""
    var c = _check_all_same_ctx(args)
    if len(args) == 1:
        return args[0]
    var sk = args[0]._sort_kind()
    if sk == SortKind.SEQ_SORT:
        return c.mk_seq_concat(args)
    if sk == SortKind.RE_SORT:
        return c.mk_re_concat(args)
    var acc = args[0]
    for i in range(1, len(args)):
        acc = c.mk_concat(acc, args[i])
    return acc


def Extract(high: Int, low: Int, a: Ast) raises -> Ast:
    """Extract bits `[high:low]` (inclusive) from BitVector `a`."""
    return a.ctx().mk_extract(high, low, a)


def ZeroExt(n: Int, a: Ast) raises -> Ast:
    """Zero-extend BitVector `a` by `n` bits."""
    if n < 0:
        raise Error("z3_mojo: ZeroExt width must be non-negative")
    return a.ctx().mk_zero_ext(UInt32(n), a)


def SignExt(n: Int, a: Ast) raises -> Ast:
    """Sign-extend BitVector `a` by `n` bits."""
    if n < 0:
        raise Error("z3_mojo: SignExt width must be non-negative")
    return a.ctx().mk_sign_ext(UInt32(n), a)


# ---------------------------------------------------------------------------
# Simplification and substitution
# ---------------------------------------------------------------------------


def Simplify(a: Ast) raises -> Ast:
    """Simplify `a` using Z3's default simplifier."""
    return a.simplify()


def Substitute(a: Ast, from_ast: Ast, to_ast: Ast) raises -> Ast:
    """Substitute `from_ast` with `to_ast` in `a`."""
    return a.substitute(from_ast, to_ast)


def Substitute(a: Ast, from_asts: List[Ast], to_asts: List[Ast]) raises -> Ast:
    """Simultaneously substitute `from_asts[i]` with `to_asts[i]` in `a`."""
    return a.substitute(from_asts, to_asts)


# ---------------------------------------------------------------------------
# Vectors, fresh variables, plural constructors, and sort helpers
# ---------------------------------------------------------------------------


def BoolVector(prefix: String, n: Int, ctx: Context) raises -> List[Ast]:
    """Create `n` Boolean variables named `<prefix>__0`, ..., `<prefix>__<n-1>`."""
    if n < 0:
        raise Error("z3_mojo: BoolVector size must be non-negative")
    var out = List[Ast](capacity=n)
    for i in range(n):
        out.append(ctx.mk_bool_const(String(prefix, "__", i)))
    return out^


def IntVector(prefix: String, n: Int, ctx: Context) raises -> List[Ast]:
    """Create `n` Int variables named `<prefix>__0`, ..., `<prefix>__<n-1>`."""
    if n < 0:
        raise Error("z3_mojo: IntVector size must be non-negative")
    var out = List[Ast](capacity=n)
    for i in range(n):
        out.append(ctx.mk_int_const(String(prefix, "__", i)))
    return out^


def RealVector(prefix: String, n: Int, ctx: Context) raises -> List[Ast]:
    """Create `n` Real variables named `<prefix>__0`, ..., `<prefix>__<n-1>`."""
    if n < 0:
        raise Error("z3_mojo: RealVector size must be non-negative")
    var out = List[Ast](capacity=n)
    for i in range(n):
        out.append(ctx.mk_real_const(String(prefix, "__", i)))
    return out^


def BitVecVector(prefix: String, n: Int, bits: Int, ctx: Context) raises -> List[Ast]:
    """Create `n` BitVector variables of width `bits` named `<prefix>__0`, ..."""
    if n < 0:
        raise Error("z3_mojo: BitVecVector size must be non-negative")
    var out = List[Ast](capacity=n)
    for i in range(n):
        out.append(ctx.mk_bv_const(String(prefix, "__", i), bits))
    return out^


def FreshBool(ctx: Context, prefix: String = "b") raises -> Ast:
    """Create a fresh Boolean constant guaranteed unique in `ctx`."""
    return ctx.mk_fresh_const(prefix, ctx.bool_sort())


def FreshInt(ctx: Context, prefix: String = "x") raises -> Ast:
    """Create a fresh Int constant guaranteed unique in `ctx`."""
    return ctx.mk_fresh_const(prefix, ctx.int_sort())


def FreshReal(ctx: Context, prefix: String = "r") raises -> Ast:
    """Create a fresh Real constant guaranteed unique in `ctx`."""
    return ctx.mk_fresh_const(prefix, ctx.real_sort())


def FreshConst(sort: Sort, prefix: String = "c") raises -> Ast:
    """Create a fresh constant of arbitrary `sort` guaranteed unique in its context."""
    return sort.ctx().mk_fresh_const(prefix, sort)


def Consts(names: String, sort: Sort) raises -> List[Ast]:
    """Create whitespace-separated constants of `sort`."""
    var c = sort.ctx()
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(c.mk_const(parts[i], sort))
    return out^


def Strings(names: String, ctx: Context) raises -> List[Ast]:
    """Create whitespace-separated String variables."""
    var s = ctx.string_sort()
    var parts = _split_names(names)
    var out = List[Ast](capacity=len(parts))
    for i in range(len(parts)):
        out.append(ctx.mk_const(parts[i], s))
    return out^


def Q(num: Int, den: Int, ctx: Context) raises -> Ast:
    """Shorthand for exact rational `num / den` (`RealVal(num, den, ctx)`)."""
    return ctx.mk_real(Rational(num, den))


def Q(num: Integer, den: Integer, ctx: Context) raises -> Ast:
    """Shorthand for arbitrary-precision exact rational `num / den`."""
    return ctx.mk_real(Rational(num, den))


def Abs(a: Ast) raises -> Ast:
    """Absolute value `If(a >= 0, a, -a)` for `Int`, `Real`, or signed `BitVec`."""
    return If(a >= 0, a, -a)


def IsInt(a: Ast) raises -> Ast:
    """Predicate asserting that `Real` expression `a` has an integer value."""
    return a.ctx().mk_is_int(a)


def BoolSort(ctx: Context) raises -> Sort:
    """Return the `Bool` sort."""
    return ctx.bool_sort()


def IntSort(ctx: Context) raises -> Sort:
    """Return the `Int` sort."""
    return ctx.int_sort()


def RealSort(ctx: Context) raises -> Sort:
    """Return the `Real` sort."""
    return ctx.real_sort()


def BitVecSort(bits: Int, ctx: Context) raises -> Sort:
    """Return the `BitVec` sort of width `bits`."""
    return ctx.bv_sort(bits)


def StringSort(ctx: Context) raises -> Sort:
    """Return the `String` sort."""
    return ctx.string_sort()


def ArraySort(domain: Sort, range_: Sort) raises -> Sort:
    """Return the `Array[domain, range_]` sort."""
    return domain.ctx().array_sort(domain, range_)


def SeqSort(elem: Sort) raises -> Sort:
    """Return the `Seq[elem]` sort."""
    return elem.ctx().mk_seq_sort(elem)


def SetSort(elem: Sort) raises -> Sort:
    """Return the `Set[elem]` sort (`Array[elem, Bool]`)."""
    return elem.ctx().mk_set_sort(elem)


def DeclareSort(name: String, ctx: Context) raises -> Sort:
    """Declare an uninterpreted sort named `name`."""
    return ctx.uninterpreted_sort(name)


# ---------------------------------------------------------------------------
# Cardinality and Pseudo-Boolean constraints
# ---------------------------------------------------------------------------


def AtMost(args: List[Ast], k: Int) raises -> Ast:
    """Cardinality constraint: at most `k` Boolean ASTs in `args` are true."""
    if k < 0:
        raise Error("z3_mojo: AtMost bound k must be non-negative")
    var c = _check_all_same_ctx(args)
    return c.mk_atmost(args, UInt32(k))


def AtLeast(args: List[Ast], k: Int) raises -> Ast:
    """Cardinality constraint: at least `k` Boolean ASTs in `args` are true."""
    if k < 0:
        raise Error("z3_mojo: AtLeast bound k must be non-negative")
    var c = _check_all_same_ctx(args)
    return c.mk_atleast(args, UInt32(k))


def _to_i32_weights(weights: List[Int]) raises -> List[Int32]:
    var out = List[Int32](capacity=len(weights))
    for i in range(len(weights)):
        out.append(Int32(weights[i]))
    return out^


def PbEq(terms: List[Ast], weights: List[Int], k: Int) raises -> Ast:
    """Pseudo-Boolean equality: `sum(weights[i] * terms[i]) == k`."""
    if len(terms) != len(weights):
        raise Error("z3_mojo: PbEq requires equal-length terms and weights")
    var c = _check_all_same_ctx(terms)
    return c.mk_pbeq(terms, _to_i32_weights(weights), Int32(k))


def PbLe(terms: List[Ast], weights: List[Int], k: Int) raises -> Ast:
    """Pseudo-Boolean upper bound: `sum(weights[i] * terms[i]) <= k`."""
    if len(terms) != len(weights):
        raise Error("z3_mojo: PbLe requires equal-length terms and weights")
    var c = _check_all_same_ctx(terms)
    return c.mk_pble(terms, _to_i32_weights(weights), Int32(k))


def PbGe(terms: List[Ast], weights: List[Int], k: Int) raises -> Ast:
    """Pseudo-Boolean lower bound: `sum(weights[i] * terms[i]) >= k`."""
    if len(terms) != len(weights):
        raise Error("z3_mojo: PbGe requires equal-length terms and weights")
    var c = _check_all_same_ctx(terms)
    return c.mk_pbge(terms, _to_i32_weights(weights), Int32(k))


# ---------------------------------------------------------------------------
# Tactic & Probe combinators and solver / SMT-LIB2 shortcuts
# ---------------------------------------------------------------------------


def Then(*tactics: Tactic) raises -> Tactic:
    """Compose one or more tactics sequentially (`t1`, then `t2`, ...)."""
    if len(tactics) == 0:
        raise Error("z3_mojo: Then() requires at least one Tactic")
    var acc = tactics[0].copy()
    for i in range(1, len(tactics)):
        acc = acc.and_then(tactics[i])
    return acc^


def Then(tactics: List[Tactic]) raises -> Tactic:
    """Compose a non-empty list of tactics sequentially."""
    if len(tactics) == 0:
        raise Error("z3_mojo: Then() requires at least one Tactic")
    var acc = tactics[0].copy()
    for i in range(1, len(tactics)):
        acc = acc.and_then(tactics[i])
    return acc^


def OrElse(*tactics: Tactic) raises -> Tactic:
    """Try tactics in order until one succeeds."""
    if len(tactics) == 0:
        raise Error("z3_mojo: OrElse() requires at least one Tactic")
    var acc = tactics[0].copy()
    for i in range(1, len(tactics)):
        acc = acc.or_else(tactics[i])
    return acc^


def OrElse(tactics: List[Tactic]) raises -> Tactic:
    """Try a non-empty list of tactics in order until one succeeds."""
    if len(tactics) == 0:
        raise Error("z3_mojo: OrElse() requires at least one Tactic")
    var acc = tactics[0].copy()
    for i in range(1, len(tactics)):
        acc = acc.or_else(tactics[i])
    return acc^


def TryFor(t: Tactic, ms: Int) raises -> Tactic:
    """Run tactic `t` with a timeout of `ms` milliseconds."""
    return t.try_for(ms)


def With(t: Tactic, params: Params) raises -> Tactic:
    """Configure tactic `t` with `params`."""
    return t.with_params(params)


def FailIf(p: Probe) raises -> Tactic:
    """Tactic that fails if probe `p` evaluates to true (non-zero)."""
    return p.ctx().tactic_fail_if(p)


def When(p: Probe, t: Tactic) raises -> Tactic:
    """Apply tactic `t` only when probe `p` evaluates to true."""
    return p.ctx().tactic_when(p, t)


def Cond(p: Probe, t1: Tactic, t2: Tactic) raises -> Tactic:
    """Apply `t1` if probe `p` is true, otherwise `t2`."""
    return p.ctx().tactic_cond(p, t1, t2)


def Repeat(t: Tactic, max: Int = 0) raises -> Tactic:
    """Repeat tactic `t` up to `max` times (0 means until fixed point)."""
    if max < 0:
        raise Error("z3_mojo: Repeat max must be non-negative")
    return t.repeat(UInt32(max))


def ParOr(*tactics: Tactic) raises -> Tactic:
    """Run tactics in parallel and return the first result."""
    if len(tactics) == 0:
        raise Error("z3_mojo: ParOr() requires at least one Tactic")
    var lst = List[Tactic](capacity=len(tactics))
    for i in range(len(tactics)):
        lst.append(tactics[i].copy())
    return lst[0].ctx().tactic_par_or(lst)


def ParOr(tactics: List[Tactic]) raises -> Tactic:
    """Run a non-empty list of tactics in parallel."""
    if len(tactics) == 0:
        raise Error("z3_mojo: ParOr() requires at least one Tactic")
    return tactics[0].ctx().tactic_par_or(tactics)


def ParThen(t1: Tactic, t2: Tactic) raises -> Tactic:
    """Apply `t1` and then apply `t2` in parallel to each generated subgoal."""
    return t1.par_and_then(t2)


def SolverFor(logic: String, ctx: Context) raises -> Solver:
    """Create a solver specialized for SMT-LIB2 `logic` (e.g. `'QF_NRA'`, `'QF_BV'`)."""
    return Solver.for_logic(ctx, logic)


def SimpleSolver(ctx: Context) raises -> Solver:
    """Create an incremental solver without tactic preprocessing."""
    return ctx.mk_simple_solver()


def parse_smt2_string(smt2: String, ctx: Context) raises -> List[Ast]:
    """Parse an SMT-LIB2 script string and return its asserted formulas."""
    var vec = ctx.parse_smtlib2_string(smt2, List[Symbol](), List[Sort](), List[Symbol](), List[FuncDecl]())
    return vec.to_list()


def parse_smt2_file(path: String, ctx: Context) raises -> List[Ast]:
    """Parse an SMT-LIB2 file and return its asserted formulas."""
    var vec = ctx.parse_smtlib2_file(path, List[Symbol](), List[Sort](), List[Symbol](), List[FuncDecl]())
    return vec.to_list()


# ---------------------------------------------------------------------------
# Python Z3 aliases, lowercase core functions, and AST `is_*` predicates
# ---------------------------------------------------------------------------


def Array(name: String, domain: Sort, range_: Sort) raises -> Ast:
    """Python Z3 alias for `ArrayVar(name, domain, range_)`."""
    return ArrayVar(name, domain, range_)


def AsArray(f: FuncDecl) raises -> Ast:
    """Lift function declaration `f` into an array AST (`Z3_mk_as_array`)."""
    return f.ctx().mk_as_array(f)


def Map(f: FuncDecl, *arrays: Ast) raises -> Ast:
    """Apply `f` elementwise across one or more arrays (`Z3_mk_map`)."""
    var lst = List[Ast](capacity=len(arrays))
    for i in range(len(arrays)):
        lst.append(arrays[i])
    return Map(f, lst)


def Map(f: FuncDecl, arrays: List[Ast]) raises -> Ast:
    """Apply `f` elementwise across a non-empty list of arrays (`Z3_mk_map`)."""
    var c = _check_all_same_ctx(arrays)
    return c.mk_map(f, arrays)


def Ext(a: Ast, b: Ast) raises -> Ast:
    """Array extensionality witness index where `a[idx] != b[idx]` if `a != b` (`Z3_mk_array_ext`)."""
    a._check_same_ctx(b)
    return a.ctx().mk_array_ext(a, b)


def FreshFunction(domain: Sort, range_: Sort, prefix: String = "f") raises -> FuncDecl:
    """Declare a fresh unary uninterpreted function."""
    var dom: List[Sort] = [domain]
    return domain.ctx().mk_fresh_func_decl(prefix, dom, range_)


def FreshFunction(domain: List[Sort], range_: Sort, prefix: String = "f") raises -> FuncDecl:
    """Declare a fresh n-ary uninterpreted function."""
    return range_.ctx().mk_fresh_func_decl(prefix, domain, range_)


def Var(index: Int, sort: Sort) raises -> Ast:
    """Create a de Bruijn bound variable of `sort` at `index` (`Z3_mk_bound`)."""
    if index < 0:
        raise Error("z3_mojo: Var de Bruijn index must be non-negative")
    return sort.ctx().mk_bound(UInt32(index), sort)


def get_var_index(a: Ast) raises -> Int:
    """Return the de Bruijn index of a bound variable AST (`Z3_get_index_value`)."""
    return Int(a.ctx().get_index_value(a))


def RatVal(num: Int, den: Int, ctx: Context) raises -> Ast:
    """Python Z3 alias for exact rational `Q(num, den, ctx)`."""
    return Q(num, den, ctx)


def RatVal(num: Integer, den: Integer, ctx: Context) raises -> Ast:
    """Python Z3 alias for arbitrary-precision exact rational `Q(num, den, ctx)`."""
    return Q(num, den, ctx)


def Sqrt(a: Ast) raises -> Ast:
    """Symbolic square root `a ** (1/2)` for `Real` ASTs."""
    return a ** Rational(1, 2)


def Cbrt(a: Ast) raises -> Ast:
    """Symbolic cube root `a ** (1/3)` for `Real` ASTs."""
    return a ** Rational(1, 3)


def AndThen(*tactics: Tactic) raises -> Tactic:
    """Python Z3 alias for `Then(*tactics)`."""
    var lst = List[Tactic](capacity=len(tactics))
    for i in range(len(tactics)):
        lst.append(tactics[i].copy())
    return Then(lst)


def ParAndThen(t1: Tactic, t2: Tactic) raises -> Tactic:
    """Python Z3 alias for `ParThen(t1, t2)`."""
    return ParThen(t1, t2)


def WithParams(t: Tactic, params: Params) raises -> Tactic:
    """Python Z3 alias for `With(t, params)`."""
    return With(t, params)


def simplify(a: Ast) raises -> Ast:
    """Python Z3 lowercase alias for `Simplify(a)`."""
    return a.simplify()


def substitute(a: Ast, from_ast: Ast, to_ast: Ast) raises -> Ast:
    """Python Z3 lowercase alias for `Substitute(a, from_ast, to_ast)`."""
    return a.substitute(from_ast, to_ast)


def substitute(a: Ast, from_asts: List[Ast], to_asts: List[Ast]) raises -> Ast:
    """Python Z3 lowercase alias for `Substitute(a, from_asts, to_asts)`."""
    return a.substitute(from_asts, to_asts)


def substitute_vars(a: Ast, to_asts: List[Ast]) raises -> Ast:
    """Substitute de Bruijn bound variables `Var(0), Var(1), ...` in `a` with `to_asts`."""
    return a.ctx().substitute_vars(a, to_asts)


def eq(a: Ast, b: Ast) -> Bool:
    """Python Z3 structural AST identity check (`a == b`)."""
    return a == b


def set_param(key: String, value: String) raises:
    """Set a Z3 global parameter (`Z3_global_param_set`; accepts `String`, `Bool`, or `Int` values)."""
    global_param_set(key, value)


def set_param(key: String, value: Bool) raises:
    """Set a Boolean Z3 global parameter (`Z3_global_param_set`)."""
    global_param_set(key, "true" if value else "false")


def set_param(key: String, value: Int) raises:
    """Set an integer Z3 global parameter (`Z3_global_param_set`)."""
    global_param_set(key, String(value))


def set_option(key: String, value: String) raises:
    """Python Z3 alias for `set_param(key, value)` (accepts `String`, `Bool`, or `Int` values)."""
    global_param_set(key, value)


def set_option(key: String, value: Bool) raises:
    """Python Z3 alias for setting a Boolean Z3 global parameter."""
    global_param_set(key, "true" if value else "false")


def set_option(key: String, value: Int) raises:
    """Python Z3 alias for setting an integer Z3 global parameter."""
    global_param_set(key, String(value))


def get_param(key: String) raises -> Optional[String]:
    """Read a Z3 global parameter (`Z3_global_param_get`)."""
    return global_param_get(key)


def reset_params() raises:
    """Reset all Z3 global parameters to defaults (`Z3_global_param_reset_all`)."""
    global_param_reset_all()


def get_version_string() raises -> String:
    """Return Z3's full version string."""
    return get_full_version()


def tactics(ctx: Context) raises -> List[String]:
    """Return the names of all built-in Z3 tactics."""
    var n = Int(ctx.get_num_tactics())
    var out = List[String](capacity=n)
    for i in range(n):
        out.append(ctx.get_tactic_name(UInt32(i)))
    return out^


def probes(ctx: Context) raises -> List[String]:
    """Return the names of all built-in Z3 probes."""
    var n = Int(ctx.get_num_probes())
    var out = List[String](capacity=n)
    for i in range(n):
        out.append(ctx.get_probe_name(UInt32(i)))
    return out^


def tactic_description(name: String, ctx: Context) raises -> String:
    """Return the Z3 description string for tactic `name`."""
    return ctx.tactic_get_descr(name)


def probe_description(name: String, ctx: Context) raises -> String:
    """Return the Z3 description string for probe `name`."""
    return ctx.probe_get_descr(name)


def solve_using(tactic: Tactic, *constraints: Ast) raises -> Optional[Model]:
    """Check constraints using `tactic.solver()` and return a `Model` if satisfiable."""
    var s = tactic.solver()
    for i in range(len(constraints)):
        s.assert_formula(constraints[i])
    if s.check().is_sat():
        return s.get_model()
    return None


def solve_using(tactic: Tactic, constraints: List[Ast]) raises -> Optional[Model]:
    """Check a list of constraints using `tactic.solver()` and return a `Model` if satisfiable."""
    var s = tactic.solver()
    s.add(constraints)
    if s.check().is_sat():
        return s.get_model()
    return None


def is_app(a: Ast) raises -> Bool:
    """Return `True` if `a` is an application AST (constants and compound terms)."""
    return a.is_app()


def is_app_of(a: Ast, k: DeclKind) raises -> Bool:
    """Return `True` if `a` is an application AST with declaration kind `k`."""
    return a.is_app() and a.decl_kind() == k


def is_const(a: Ast) raises -> Bool:
    """Return `True` if `a` is a 0-arity application (constant or numeral)."""
    return a.is_const()


def is_var(a: Ast) raises -> Bool:
    """Return `True` if `a` is a de Bruijn bound variable AST."""
    return a.kind() == AstKind.VAR_AST


def is_quantifier(a: Ast) raises -> Bool:
    """Return `True` if `a` is a quantifier (`ForAll`, `Exists`, or `Lambda`)."""
    return a.is_quantifier()


def is_bool(a: Ast) raises -> Bool:
    """Return `True` if `a` has `Bool` sort."""
    return a.is_bool()


def is_true(a: Ast) raises -> Bool:
    """Return `True` if `a` is the Boolean constant `true`."""
    return a.is_true()


def is_false(a: Ast) raises -> Bool:
    """Return `True` if `a` is the Boolean constant `false`."""
    return a.is_false()


def is_int(a: Ast) raises -> Bool:
    """Return `True` if `a` has `Int` sort."""
    return a.is_int()


def is_real(a: Ast) raises -> Bool:
    """Return `True` if `a` has `Real` sort."""
    return a.is_real()


def is_arith(a: Ast) raises -> Bool:
    """Return `True` if `a` has `Int` or `Real` sort."""
    return a.is_int() or a.is_real()


def is_bv(a: Ast) raises -> Bool:
    """Return `True` if `a` has `BitVec` sort."""
    return a.is_bv()


def is_string(a: Ast) raises -> Bool:
    """Return `True` if `a` has `String` sort."""
    return a.is_string()


def is_seq(a: Ast) raises -> Bool:
    """Return `True` if `a` has `Seq` (including `String`) sort."""
    return a.sort_kind() == SortKind.SEQ_SORT


def is_re(a: Ast) raises -> Bool:
    """Return `True` if `a` has regular-expression (`Re`) sort."""
    return a.sort_kind() == SortKind.RE_SORT


def is_array(a: Ast) raises -> Bool:
    """Return `True` if `a` has `Array` sort."""
    return a.is_array()


def is_fp(a: Ast) raises -> Bool:
    """Return `True` if `a` has IEEE-754 `FloatingPoint` sort."""
    return a.is_fp()


def is_finite_field(a: Ast) raises -> Bool:
    """Return `True` if `a` has `FiniteField` sort."""
    return a.is_finite_field()


def is_finite_set(a: Ast) raises -> Bool:
    """Return `True` if `a` has `FiniteSet` sort."""
    return a.is_finite_set()


def is_complex(a: Ast) raises -> Bool:
    """Return `True` if `a` has `Complex` sort."""
    return a.is_complex()


def is_int_value(a: Ast) raises -> Bool:
    """Return `True` if `a` is an `Int` numeral."""
    return a.is_int() and a.is_numeral()


def is_rational_value(a: Ast) raises -> Bool:
    """Return `True` if `a` is a `Real` rational numeral (not an algebraic irrational)."""
    return a.is_real() and a.is_numeral() and not a.is_algebraic_number()


def is_algebraic_value(a: Ast) raises -> Bool:
    """Return `True` if `a` is an irrational real algebraic numeral."""
    return a.is_algebraic_number()


def is_bv_value(a: Ast) raises -> Bool:
    """Return `True` if `a` is a `BitVec` numeral."""
    return a.is_bv() and a.is_numeral()


def is_string_value(a: Ast) raises -> Bool:
    """Return `True` if `a` is a `String` literal value."""
    return a.ctx().is_string(a)


def is_and(a: Ast) raises -> Bool:
    """Return `True` if `a` is a conjunction `(and ...)` application."""
    return is_app_of(a, DeclKind.AND)


def is_or(a: Ast) raises -> Bool:
    """Return `True` if `a` is a disjunction `(or ...)` application."""
    return is_app_of(a, DeclKind.OR)


def is_not(a: Ast) raises -> Bool:
    """Return `True` if `a` is a logical negation `(not ...)` application."""
    return is_app_of(a, DeclKind.NOT)


def is_eq(a: Ast) raises -> Bool:
    """Return `True` if `a` is an equality `(= ...)` application."""
    return is_app_of(a, DeclKind.EQ)


def is_distinct(a: Ast) raises -> Bool:
    """Return `True` if `a` is a distinctness `(distinct ...)` application."""
    return is_app_of(a, DeclKind.DISTINCT)


def is_implies(a: Ast) raises -> Bool:
    """Return `True` if `a` is an implication `(=> ...)` application."""
    return is_app_of(a, DeclKind.IMPLIES)


def is_add(a: Ast) raises -> Bool:
    """Return `True` if `a` is an arithmetic addition `(+ ...)` application."""
    return is_app_of(a, DeclKind.ADD)


def is_sub(a: Ast) raises -> Bool:
    """Return `True` if `a` is an arithmetic subtraction `(- ...)` application."""
    return is_app_of(a, DeclKind.SUB)


def is_mul(a: Ast) raises -> Bool:
    """Return `True` if `a` is an arithmetic multiplication `(* ...)` application."""
    return is_app_of(a, DeclKind.MUL)


def is_div(a: Ast) raises -> Bool:
    """Return `True` if `a` is a real division `(/ ...)` application."""
    return is_app_of(a, DeclKind.DIV)


def is_idiv(a: Ast) raises -> Bool:
    """Return `True` if `a` is an integer division `(div ...)` application."""
    return is_app_of(a, DeclKind.IDIV)


def is_mod(a: Ast) raises -> Bool:
    """Return `True` if `a` is an integer modulo `(mod ...)` application."""
    return is_app_of(a, DeclKind.MOD)


def is_lt(a: Ast) raises -> Bool:
    """Return `True` if `a` is a less-than `(< ...)` application."""
    return is_app_of(a, DeclKind.LT)


def is_le(a: Ast) raises -> Bool:
    """Return `True` if `a` is a less-than-or-equal `(<= ...)` application."""
    return is_app_of(a, DeclKind.LE)


def is_gt(a: Ast) raises -> Bool:
    """Return `True` if `a` is a greater-than `(> ...)` application."""
    return is_app_of(a, DeclKind.GT)


def is_ge(a: Ast) raises -> Bool:
    """Return `True` if `a` is a greater-than-or-equal `(>= ...)` application."""
    return is_app_of(a, DeclKind.GE)


def is_select(a: Ast) raises -> Bool:
    """Return `True` if `a` is an array `(select ...)` application."""
    return is_app_of(a, DeclKind.SELECT)


def is_store(a: Ast) raises -> Bool:
    """Return `True` if `a` is an array `(store ...)` application."""
    return is_app_of(a, DeclKind.STORE)


def is_to_real(a: Ast) raises -> Bool:
    """Return `True` if `a` is an `Int`-to-`Real` conversion `(to_real ...)` application."""
    return is_app_of(a, DeclKind.TO_REAL)


def is_to_int(a: Ast) raises -> Bool:
    """Return `True` if `a` is a `Real`-to-`Int` conversion `(to_int ...)` application."""
    return is_app_of(a, DeclKind.TO_INT)


def is_is_int(a: Ast) raises -> Bool:
    """Return `True` if `a` is an integrality predicate `(is_int ...)` application."""
    return is_app_of(a, DeclKind.IS_INT)


# ---------------------------------------------------------------------------
# Bucket 4: Remaining Python Z3 helpers, sort/value predicates & introspection
# ---------------------------------------------------------------------------


def RealVarVector(prefix: String, sz: Int, ctx: Context) raises -> List[Ast]:
    """Alias for `RealVector(prefix, sz, ctx)`."""
    return RealVector(prefix, sz, ctx)


def mk_not(a: Ast) raises -> Ast:
    """Python Z3 alias for `Not(a)` (`Z3_mk_not`)."""
    return a.ctx().mk_not(a)


def Update(arr: Ast, idx: Ast, val: Ast) raises -> Ast:
    """Python Z3 alias for `Store(arr, idx, val)` (accepts `Ast`, `Int`, `Integer`, `Rational`, or `Bool` literals)."""
    return Store(arr, idx, val)


def Update(arr: Ast, idx: Int, val: Ast) raises -> Ast:
    """Python Z3 alias for `Store(arr, idx, val)` with `Int` index."""
    return Store(arr, idx, val)


def Update(arr: Ast, idx: Ast, val: Int) raises -> Ast:
    """Python Z3 alias for `Store(arr, idx, val)` with `Int` value."""
    return Store(arr, idx, val)


def Update(arr: Ast, idx: Int, val: Int) raises -> Ast:
    """Python Z3 alias for `Store(arr, idx, val)` with `Int` index and value."""
    return Store(arr, idx, val)


def Update(arr: Ast, idx: Ast, val: Integer) raises -> Ast:
    """Python Z3 alias for `Store(arr, idx, val)` with `Integer` value."""
    return Store(arr, idx, val)


def Update(arr: Ast, idx: Ast, val: Rational) raises -> Ast:
    """Python Z3 alias for `Store(arr, idx, val)` with `Rational` value."""
    return Store(arr, idx, val)


def Update(arr: Ast, idx: Ast, val: Bool) raises -> Ast:
    """Python Z3 alias for `Store(arr, idx, val)` with `Bool` value."""
    return Store(arr, idx, val)


def substitute_funs(a: Ast, from_decls: List[FuncDecl], to_asts: List[Ast]) raises -> Ast:
    """Replace applications of `from_decls[i]` in `a` with `to_asts[i]` (using `Var(0), Var(1), ...` for arguments)."""
    if len(from_decls) != len(to_asts):
        raise Error("z3_mojo: substitute_funs requires equal-length from_decls and to_asts")
    return a.ctx().substitute_funs(a, from_decls, to_asts)


def substitute_funs(a: Ast, from_decl: FuncDecl, to_ast: Ast) raises -> Ast:
    """Replace applications of `from_decl` in `a` with `to_ast`."""
    var fs: List[FuncDecl] = [from_decl]
    var ts: List[Ast] = [to_ast]
    return a.ctx().substitute_funs(a, fs, ts)


def num_simplifiers(ctx: Context) raises -> Int:
    """Return the number of built-in Z3 simplifiers."""
    return Int(ctx.get_num_simplifiers())


def simplifier_name(index: Int, ctx: Context) raises -> String:
    """Return the name of the `index`-th built-in Z3 simplifier."""
    if index < 0:
        raise Error("z3_mojo: simplifier_name index must be non-negative")
    return ctx.get_simplifier_name(UInt32(index))


def simplifier_description(name: String, ctx: Context) raises -> String:
    """Return the Z3 description string for simplifier `name`."""
    return ctx.simplifier_get_descr(name)


def help_simplify(ctx: Context) raises -> String:
    """Return Z3's help text describing `simplify` options."""
    return ctx.simplify_get_help()


def simplify_param_descrs(ctx: Context) raises -> ParamDescrs:
    """Return the `ParamDescrs` accepted by `simplify`."""
    return ctx.simplify_get_param_descrs()


def describe_tactics(ctx: Context) raises -> String:
    """Return a formatted summary of all built-in Z3 tactics and their descriptions."""
    var names = tactics(ctx)
    var out = String()
    for i in range(len(names)):
        if i > 0:
            out += "\n"
        out += names[i] + " : " + tactic_description(names[i], ctx)
    return out^


def describe_probes(ctx: Context) raises -> String:
    """Return a formatted summary of all built-in Z3 probes and their descriptions."""
    var names = probes(ctx)
    var out = String()
    for i in range(len(names)):
        if i > 0:
            out += "\n"
        out += names[i] + " : " + probe_description(names[i], ctx)
    return out^


def is_arith_sort(s: Sort) raises -> Bool:
    """Return `True` if `s` is `IntSort` or `RealSort`."""
    var k = s.kind()
    return k == SortKind.INT_SORT or k == SortKind.REAL_SORT


def is_array_sort(s: Sort) raises -> Bool:
    """Return `True` if `s` is an Array sort."""
    return s.kind() == SortKind.ARRAY_SORT


def is_bv_sort(s: Sort) raises -> Bool:
    """Return `True` if `s` is a BitVector sort."""
    return s.kind() == SortKind.BV_SORT


def is_complex_sort(s: Sort) raises -> Bool:
    """Return `True` if `s` is a Complex sort."""
    return s.kind() == SortKind.COMPLEX_SORT


def is_finite_domain_sort(s: Sort) raises -> Bool:
    """Return `True` if `s` is a FiniteDomain sort."""
    return s.kind() == SortKind.FINITE_DOMAIN_SORT


def is_finite_set_sort(s: Sort) raises -> Bool:
    """Return `True` if `s` is a FiniteSet sort."""
    return s.ctx().is_finite_set_sort(s)


def is_fp_sort(s: Sort) raises -> Bool:
    """Return `True` if `s` is a FloatingPoint sort."""
    return s.kind() == SortKind.FLOATING_POINT_SORT


def is_fprm_sort(s: Sort) raises -> Bool:
    """Return `True` if `s` is a FloatingPoint rounding-mode sort."""
    return s.kind() == SortKind.ROUNDING_MODE_SORT


def is_finite_domain(a: Ast) raises -> Bool:
    """Return `True` if `a` has FiniteDomain sort."""
    return a.sort_kind() == SortKind.FINITE_DOMAIN_SORT


def is_finite_domain_value(a: Ast) raises -> Bool:
    """Return `True` if `a` is a FiniteDomain numeral."""
    return is_finite_domain(a) and a.is_numeral()


def is_fp_value(a: Ast) raises -> Bool:
    """Return `True` if `a` is a FloatingPoint numeral."""
    return a.is_fp() and a.is_numeral()


def is_fprm(a: Ast) raises -> Bool:
    """Return `True` if `a` has FloatingPoint rounding-mode sort."""
    return a.sort_kind() == SortKind.ROUNDING_MODE_SORT


def is_fprm_value(a: Ast) raises -> Bool:
    """Return `True` if `a` is a FloatingPoint rounding-mode numeral."""
    return is_fprm(a) and a.is_numeral()


def is_K(a: Ast) raises -> Bool:
    """Return `True` if `a` is a Z3 constant array (`K(sort, val)`)."""
    return is_app_of(a, DeclKind.CONST_ARRAY)


def is_const_array(a: Ast) raises -> Bool:
    """Alias for `is_K(a)`."""
    return is_app_of(a, DeclKind.CONST_ARRAY)


def is_as_array(a: Ast) raises -> Bool:
    """Return `True` if `a` is an `AsArray(f)` expression."""
    return a.ctx().is_as_array(a)


def get_as_array_func(a: Ast) raises -> FuncDecl:
    """Return the `FuncDecl` underlying an `AsArray(f)` expression."""
    if not is_as_array(a):
        raise Error("z3_mojo: get_as_array_func expects an AsArray expression")
    return a.ctx().get_as_array_func_decl(a)


def is_default(a: Ast) raises -> Bool:
    """Return `True` if `a` is a `Default(arr)` expression."""
    return is_app_of(a, DeclKind.ARRAY_DEFAULT)


def is_map(a: Ast) raises -> Bool:
    """Return `True` if `a` is a `Map(f, ...)` array expression."""
    return is_app_of(a, DeclKind.ARRAY_MAP)


def get_map_func(a: Ast) raises -> FuncDecl:
    """Return the `FuncDecl` mapped by a `Map(f, ...)` array expression."""
    if not is_map(a):
        raise Error("z3_mojo: get_map_func expects a Map array expression")
    var c = a.ctx()
    return c.to_func_decl(c.get_decl_ast_parameter(a.decl(), UInt32(0)))
