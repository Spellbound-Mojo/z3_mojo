"""Idiomatic Mojo 1.2 bindings to the Z3 SMT solver (`libz3` C API) with exact `apn_mojo` interop.

Memory safety: `Context`, `Sort`, `Ast`, `Solver`, and `Model` share an `ArcPointer` to
`_Z3ContextState` (created via `Z3_mk_context`), ensuring `Z3_solver_dec_ref` / `Z3_model_dec_ref`
always run before `Z3_del_context`, with zero AST ref-count overhead per term.
"""

from std.ffi import c_char, c_int, c_uint
from std.memory import ArcPointer
from apn_mojo import Integer, Rational
from ._lib import _open_libz3, _Z3ContextState, _cstr_to_string, Z3_L_FALSE, Z3_L_UNDEF, Z3_L_TRUE


comptime CHECK_UNSAT: Int8 = -1
comptime CHECK_UNKNOWN: Int8 = 0
comptime CHECK_SAT: Int8 = 1


@fieldwise_init
struct CheckResult(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Result of `Solver.check()` / `Solver.check_assumptions()`."""

    var code: Int8

    def is_sat(self) -> Bool:
        return self.code == CHECK_SAT

    def is_unsat(self) -> Bool:
        return self.code == CHECK_UNSAT

    def is_unknown(self) -> Bool:
        return self.code == CHECK_UNKNOWN

    def __eq__(self, other: Self) -> Bool:
        return self.code == other.code


def _parse_rational_str(s: String) raises -> Optional[Rational]:
    """Parse exact Z3 rational numeral string (`'42'`, `'-15839/128'`, `'3.14'`) into `apn_mojo.Rational`."""
    var trimmed = String(s.strip())
    if trimmed.byte_length() == 0:
        return None
    var slash = trimmed.find("/")
    if slash >= 0:
        var num_s = String(trimmed[byte=:slash].strip())
        var den_s = String(trimmed[byte=slash + 1:].strip())
        var num = Integer(num_s)
        var den = Integer(den_s)
        if den == Integer(0):
            return None
        return Rational(num, den)
    var dot = trimmed.find(".")
    if dot >= 0:
        var int_part = String(trimmed[byte=:dot].strip())
        var frac_part = String(trimmed[byte=dot + 1:].strip())
        var neg = int_part.startswith("-")
        var int_abs = String(int_part[byte=1:]) if neg else int_part
        var digits = int_abs + frac_part
        var den = Integer(1)
        for _ in range(frac_part.byte_length()):
            den = den * Integer(10)
        var num = Integer(digits)
        if neg:
            num = -num
        return Rational(num, den)
    return Rational(Integer(trimmed), Integer(1))


struct Sort(Copyable, ImplicitlyCopyable, Movable):
    """Z3 sort handle (`Bool`, `Int`, `Real`, ...)."""

    var _state: ArcPointer[_Z3ContextState]
    var _raw: Int

    def __init__(out self, state: ArcPointer[_Z3ContextState], raw: Int):
        self._state = state
        self._raw = raw

    def __init__(out self, *, copy: Self):
        self._state = copy._state
        self._raw = copy._raw


struct Ast(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Z3 AST term / formula handle."""

    var _state: ArcPointer[_Z3ContextState]
    var _raw: Int

    def __init__(out self, state: ArcPointer[_Z3ContextState], raw: Int):
        self._state = state
        self._raw = raw

    def __init__(out self, *, copy: Self):
        self._state = copy._state
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        if self._raw == other._raw:
            return True
        ref st = self._state[]
        return st.lib.call["Z3_is_eq_ast", Bool](st.ctx, self._raw, other._raw)

    def to_string(self) -> String:
        ref st = self._state[]
        var p = st.lib.call["Z3_ast_to_string", Optional[Pointer[c_char, ImmutAnyOrigin]]](st.ctx, self._raw)
        return _cstr_to_string(p)

    def is_numeral(self) -> Bool:
        ref st = self._state[]
        return st.lib.call["Z3_is_numeral_ast", Bool](st.ctx, self._raw)

    def is_algebraic_number(self) -> Bool:
        ref st = self._state[]
        return st.lib.call["Z3_is_algebraic_number", Bool](st.ctx, self._raw)

    def as_rational(self) raises -> Optional[Rational]:
        """Extract exact arbitrary-precision `apn_mojo.Rational` if this AST is a rational numeral."""
        ref st = self._state[]
        if not st.lib.call["Z3_is_numeral_ast", Bool](st.ctx, self._raw):
            return None
        if st.lib.call["Z3_is_algebraic_number", Bool](st.ctx, self._raw):
            return None
        var p = st.lib.call["Z3_get_numeral_string", Optional[Pointer[c_char, ImmutAnyOrigin]]](st.ctx, self._raw)
        var s = _cstr_to_string(p)
        try:
            return _parse_rational_str(s)
        except:
            return None


struct Context(Copyable, Movable):
    """Z3 context owning sorts, symbols, and AST expressions."""

    var _state: ArcPointer[_Z3ContextState]

    def __init__(out self) raises:
        var lib = _open_libz3()
        var cfg = lib.call["Z3_mk_config", Int]()
        var ctx = lib.call["Z3_mk_context", Int](cfg)
        lib.call["Z3_del_config", NoneType](cfg)
        if ctx == 0:
            raise Error("Z3_mk_context returned NULL")
        self._state = ArcPointer(_Z3ContextState(lib^, ctx))

    def __init__(out self, *, copy: Self):
        self._state = copy._state

    def version(self) -> String:
        ref st = self._state[]
        var p = st.lib.call["Z3_get_full_version", Optional[Pointer[c_char, ImmutAnyOrigin]]]()
        return _cstr_to_string(p)

    def _mk_sym(self, name: String) -> Int:
        ref st = self._state[]
        var s = name
        return st.lib.call["Z3_mk_string_symbol", Int](st.ctx, s.as_c_string_span().ptr())

    # ---- Sorts ----

    def bool_sort(self) -> Sort:
        ref st = self._state[]
        return Sort(self._state, st.lib.call["Z3_mk_bool_sort", Int](st.ctx))

    def int_sort(self) -> Sort:
        ref st = self._state[]
        return Sort(self._state, st.lib.call["Z3_mk_int_sort", Int](st.ctx))

    def real_sort(self) -> Sort:
        ref st = self._state[]
        return Sort(self._state, st.lib.call["Z3_mk_real_sort", Int](st.ctx))

    # ---- Constants & Numerals ----

    def mk_true(self) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_true", Int](st.ctx))

    def mk_false(self) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_false", Int](st.ctx))

    def mk_bool(self, val: Bool) -> Ast:
        return self.mk_true() if val else self.mk_false()

    def mk_const(self, name: String, sort: Sort) -> Ast:
        ref st = self._state[]
        var sym = self._mk_sym(name)
        return Ast(self._state, st.lib.call["Z3_mk_const", Int](st.ctx, sym, sort._raw))

    def mk_bool_const(self, name: String) -> Ast:
        return self.mk_const(name, self.bool_sort())

    def mk_int_const(self, name: String) -> Ast:
        return self.mk_const(name, self.int_sort())

    def mk_real_const(self, name: String) -> Ast:
        return self.mk_const(name, self.real_sort())

    def mk_int(self, val: Int) -> Ast:
        ref st = self._state[]
        var isort = st.lib.call["Z3_mk_int_sort", Int](st.ctx)
        return Ast(self._state, st.lib.call["Z3_mk_int64", Int](st.ctx, Int64(val), isort))

    def mk_integer(self, val: Integer) -> Ast:
        ref st = self._state[]
        var isort = st.lib.call["Z3_mk_int_sort", Int](st.ctx)
        var s = String(val)
        return Ast(self._state, st.lib.call["Z3_mk_numeral", Int](st.ctx, s.as_c_string_span().ptr(), isort))

    def mk_real(self, val: Int) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_real_int64", Int](st.ctx, Int64(val), Int64(1)))

    def mk_real(self, val: Rational) -> Ast:
        """Create an exact arbitrary-precision Z3 Real numeral from `apn_mojo.Rational`."""
        ref st = self._state[]
        var num = val.numerator()
        var den = val.denominator()
        try:
            var ni = Int64(Int(num))
            var di = Int64(Int(den))
            return Ast(self._state, st.lib.call["Z3_mk_real_int64", Int](st.ctx, ni, di))
        except:
            var rsort = st.lib.call["Z3_mk_real_sort", Int](st.ctx)
            var s = String(num, "/", den)
            return Ast(self._state, st.lib.call["Z3_mk_numeral", Int](st.ctx, s.as_c_string_span().ptr(), rsort))

    # ---- Arithmetic ----

    def mk_neg(self, a: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_unary_minus", Int](st.ctx, a._raw))

    def mk_add(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        var arr: List[Int] = [a._raw, b._raw]
        return Ast(self._state, st.lib.call["Z3_mk_add", Int](st.ctx, c_uint(2), arr.unsafe_ptr()))

    def mk_add(self, args: List[Ast]) -> Ast:
        ref st = self._state[]
        var arr = List[Int](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._state, st.lib.call["Z3_mk_add", Int](st.ctx, c_uint(len(arr)), arr.unsafe_ptr()))

    def mk_sub(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        var arr: List[Int] = [a._raw, b._raw]
        return Ast(self._state, st.lib.call["Z3_mk_sub", Int](st.ctx, c_uint(2), arr.unsafe_ptr()))

    def mk_mul(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        var arr: List[Int] = [a._raw, b._raw]
        return Ast(self._state, st.lib.call["Z3_mk_mul", Int](st.ctx, c_uint(2), arr.unsafe_ptr()))

    def mk_mul(self, args: List[Ast]) -> Ast:
        ref st = self._state[]
        var arr = List[Int](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._state, st.lib.call["Z3_mk_mul", Int](st.ctx, c_uint(len(arr)), arr.unsafe_ptr()))

    def mk_div(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_div", Int](st.ctx, a._raw, b._raw))

    def mk_pow(self, base: Ast, exp: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_power", Int](st.ctx, base._raw, exp._raw))

    # ---- Relations & Boolean Connectives ----

    def mk_eq(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_eq", Int](st.ctx, a._raw, b._raw))

    def mk_distinct(self, args: List[Ast]) -> Ast:
        ref st = self._state[]
        var arr = List[Int](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._state, st.lib.call["Z3_mk_distinct", Int](st.ctx, c_uint(len(arr)), arr.unsafe_ptr()))

    def mk_lt(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_lt", Int](st.ctx, a._raw, b._raw))

    def mk_le(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_le", Int](st.ctx, a._raw, b._raw))

    def mk_gt(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_gt", Int](st.ctx, a._raw, b._raw))

    def mk_ge(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_ge", Int](st.ctx, a._raw, b._raw))

    def mk_not(self, a: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_not", Int](st.ctx, a._raw))

    def mk_and(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        var arr: List[Int] = [a._raw, b._raw]
        return Ast(self._state, st.lib.call["Z3_mk_and", Int](st.ctx, c_uint(2), arr.unsafe_ptr()))

    def mk_and(self, args: List[Ast]) -> Ast:
        ref st = self._state[]
        var arr = List[Int](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._state, st.lib.call["Z3_mk_and", Int](st.ctx, c_uint(len(arr)), arr.unsafe_ptr()))

    def mk_or(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        var arr: List[Int] = [a._raw, b._raw]
        return Ast(self._state, st.lib.call["Z3_mk_or", Int](st.ctx, c_uint(2), arr.unsafe_ptr()))

    def mk_or(self, args: List[Ast]) -> Ast:
        ref st = self._state[]
        var arr = List[Int](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._state, st.lib.call["Z3_mk_or", Int](st.ctx, c_uint(len(arr)), arr.unsafe_ptr()))

    def mk_implies(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_implies", Int](st.ctx, a._raw, b._raw))

    def mk_iff(self, a: Ast, b: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_iff", Int](st.ctx, a._raw, b._raw))

    def mk_ite(self, cond: Ast, then_t: Ast, else_t: Ast) -> Ast:
        ref st = self._state[]
        return Ast(self._state, st.lib.call["Z3_mk_ite", Int](st.ctx, cond._raw, then_t._raw, else_t._raw))

    # ---- Quantifiers ----

    def mk_forall(self, bound_consts: List[Ast], body: Ast) -> Ast:
        ref st = self._state[]
        var apps = List[Int](capacity=len(bound_consts))
        for i in range(len(bound_consts)):
            apps.append(st.lib.call["Z3_to_app", Int](st.ctx, bound_consts[i]._raw))
        var raw = st.lib.call["Z3_mk_forall_const", Int](
            st.ctx, c_uint(0), c_uint(len(apps)), apps.unsafe_ptr(), c_uint(0), Int(0), body._raw
        )
        return Ast(self._state, raw)

    def mk_exists(self, bound_consts: List[Ast], body: Ast) -> Ast:
        ref st = self._state[]
        var apps = List[Int](capacity=len(bound_consts))
        for i in range(len(bound_consts)):
            apps.append(st.lib.call["Z3_to_app", Int](st.ctx, bound_consts[i]._raw))
        var raw = st.lib.call["Z3_mk_exists_const", Int](
            st.ctx, c_uint(0), c_uint(len(apps)), apps.unsafe_ptr(), c_uint(0), Int(0), body._raw
        )
        return Ast(self._state, raw)


struct Model(Movable):
    """RAII Z3 satisfying model with exact `apn_mojo.Rational` extraction."""

    var _state: ArcPointer[_Z3ContextState]
    var _raw: Int

    def __init__(out self, state: ArcPointer[_Z3ContextState], raw: Int):
        self._state = state
        self._raw = raw
        if self._raw != 0:
            ref st = self._state[]
            st.lib.call["Z3_model_inc_ref", NoneType](st.ctx, self._raw)

    def __deinit__(deinit self):
        if self._raw != 0:
            ref st = self._state[]
            st.lib.call["Z3_model_dec_ref", NoneType](st.ctx, self._raw)

    def eval(self, ast: Ast, model_completion: Bool = True) -> Optional[Ast]:
        if self._raw == 0:
            return None
        ref st = self._state[]
        var out_raw: Int = 0
        var ok = st.lib.call["Z3_model_eval", Bool](
            st.ctx, self._raw, ast._raw, model_completion, Pointer(to=out_raw)
        )
        if not ok or out_raw == 0:
            return None
        return Ast(self._state, out_raw)

    def get_rational(self, ast: Ast) raises -> Optional[Rational]:
        var ev = self.eval(ast, model_completion=True)
        if ev:
            return ev.value().as_rational()
        return None


struct Solver(Movable):
    """RAII Z3 solver supporting `QF_NRA` (`qfnra-nlsat`), quantified `NRA`, timeouts, rlimits,
    incremental `push`/`pop`, rational model extraction, and unsat-core minimization.
    """

    var _state: ArcPointer[_Z3ContextState]
    var _raw: Int
    var _is_tactic: Bool

    def __init__(out self, ctx: Context):
        self._state = ctx._state
        ref st = self._state[]
        self._raw = st.lib.call["Z3_mk_solver", Int](st.ctx)
        self._is_tactic = False
        if self._raw != 0:
            st.lib.call["Z3_solver_inc_ref", NoneType](st.ctx, self._raw)

    def __init__(out self, state: ArcPointer[_Z3ContextState], raw: Int, is_tactic: Bool = False):
        self._state = state
        self._raw = raw
        self._is_tactic = is_tactic
        if self._raw != 0:
            ref st = self._state[]
            st.lib.call["Z3_solver_inc_ref", NoneType](st.ctx, self._raw)

    def __deinit__(deinit self):
        if self._raw != 0:
            ref st = self._state[]
            st.lib.call["Z3_solver_dec_ref", NoneType](st.ctx, self._raw)

    @staticmethod
    def for_logic(ctx: Context, logic: String) -> Solver:
        """Create a logic-specialized solver (e.g. `'QF_NRA'` — uses `nlsat` AND supports unsat cores)."""
        ref st = ctx._state[]
        var sym = ctx._mk_sym(logic)
        var raw = st.lib.call["Z3_mk_solver_for_logic", Int](st.ctx, sym)
        return Solver(ctx._state, raw, False)

    @staticmethod
    def from_tactic(ctx: Context, tactic_name: String) -> Solver:
        """Create a solver directly from a Z3 tactic (e.g. `'qfnra-nlsat'`)."""
        ref st = ctx._state[]
        var t_s = tactic_name
        var tac = st.lib.call["Z3_mk_tactic", Int](st.ctx, t_s.as_c_string_span().ptr())
        st.lib.call["Z3_tactic_inc_ref", NoneType](st.ctx, tac)
        var raw = st.lib.call["Z3_mk_solver_from_tactic", Int](st.ctx, tac)
        st.lib.call["Z3_tactic_dec_ref", NoneType](st.ctx, tac)
        return Solver(ctx._state, raw, True)

    def set_param_uint(self, key: String, val: Int):
        ref st = self._state[]
        var p = st.lib.call["Z3_mk_params", Int](st.ctx)
        st.lib.call["Z3_params_inc_ref", NoneType](st.ctx, p)
        var ks = key
        var sym = st.lib.call["Z3_mk_string_symbol", Int](st.ctx, ks.as_c_string_span().ptr())
        st.lib.call["Z3_params_set_uint", NoneType](st.ctx, p, sym, c_uint(val))
        st.lib.call["Z3_solver_set_params", NoneType](st.ctx, self._raw, p)
        st.lib.call["Z3_params_dec_ref", NoneType](st.ctx, p)

    def set_param_bool(self, key: String, val: Bool):
        ref st = self._state[]
        var p = st.lib.call["Z3_mk_params", Int](st.ctx)
        st.lib.call["Z3_params_inc_ref", NoneType](st.ctx, p)
        var ks = key
        var sym = st.lib.call["Z3_mk_string_symbol", Int](st.ctx, ks.as_c_string_span().ptr())
        st.lib.call["Z3_params_set_bool", NoneType](st.ctx, p, sym, val)
        st.lib.call["Z3_solver_set_params", NoneType](st.ctx, self._raw, p)
        st.lib.call["Z3_params_dec_ref", NoneType](st.ctx, p)

    def set_timeout_ms(self, ms: Int):
        self.set_param_uint("timeout", ms)

    def set_rlimit(self, limit: Int):
        self.set_param_uint("rlimit", limit)

    def set_seed(self, seed: Int):
        if self._is_tactic:
            self.set_param_uint("seed", seed)
        else:
            self.set_param_uint("random_seed", seed)

    def set_unsat_core(self, enable: Bool = True):
        self.set_param_bool("unsat_core", enable)

    def push(self):
        ref st = self._state[]
        st.lib.call["Z3_solver_push", NoneType](st.ctx, self._raw)

    def pop(self, n: Int = 1):
        ref st = self._state[]
        st.lib.call["Z3_solver_pop", NoneType](st.ctx, self._raw, c_uint(n))

    def reset(self):
        ref st = self._state[]
        st.lib.call["Z3_solver_reset", NoneType](st.ctx, self._raw)

    def assert_formula(self, formula: Ast):
        ref st = self._state[]
        st.lib.call["Z3_solver_assert", NoneType](st.ctx, self._raw, formula._raw)

    def assert_and_track(self, formula: Ast, tracker: Ast):
        ref st = self._state[]
        st.lib.call["Z3_solver_assert_and_track", NoneType](st.ctx, self._raw, formula._raw, tracker._raw)

    def check(self) -> CheckResult:
        ref st = self._state[]
        var res = st.lib.call["Z3_solver_check", c_int](st.ctx, self._raw)
        if res == Z3_L_TRUE:
            return CheckResult(CHECK_SAT)
        if res == Z3_L_FALSE:
            return CheckResult(CHECK_UNSAT)
        return CheckResult(CHECK_UNKNOWN)

    def check_assumptions(self, assumptions: List[Ast]) -> CheckResult:
        ref st = self._state[]
        var arr = List[Int](capacity=len(assumptions))
        for i in range(len(assumptions)):
            arr.append(assumptions[i]._raw)
        var res = st.lib.call["Z3_solver_check_assumptions", c_int](
            st.ctx, self._raw, c_uint(len(arr)), arr.unsafe_ptr()
        )
        if res == Z3_L_TRUE:
            return CheckResult(CHECK_SAT)
        if res == Z3_L_FALSE:
            return CheckResult(CHECK_UNSAT)
        return CheckResult(CHECK_UNKNOWN)

    def get_model(self) -> Optional[Model]:
        ref st = self._state[]
        var m = st.lib.call["Z3_solver_get_model", Int](st.ctx, self._raw)
        if m == 0:
            return None
        return Model(self._state, m)

    def get_unsat_core(self) -> List[Ast]:
        ref st = self._state[]
        var vec = st.lib.call["Z3_solver_get_unsat_core", Int](st.ctx, self._raw)
        if vec == 0:
            return List[Ast]()
        st.lib.call["Z3_ast_vector_inc_ref", NoneType](st.ctx, vec)
        var n = Int(st.lib.call["Z3_ast_vector_size", c_uint](st.ctx, vec))
        var out = List[Ast](capacity=n)
        for i in range(n):
            var a = st.lib.call["Z3_ast_vector_get", Int](st.ctx, vec, c_uint(i))
            out.append(Ast(self._state, a))
        st.lib.call["Z3_ast_vector_dec_ref", NoneType](st.ctx, vec)
        return out^

    def reason_unknown(self) -> String:
        ref st = self._state[]
        var p = st.lib.call["Z3_solver_get_reason_unknown", Optional[Pointer[c_char, ImmutAnyOrigin]]](st.ctx, self._raw)
        return _cstr_to_string(p)
