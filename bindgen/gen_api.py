"""Generate the idiomatic public Mojo API (`src/z3_mojo/api.mojo` and
`src/z3_mojo/__init__.mojo`) from `api/z3-api.json`.

Every Z3 C API symbol referenced by the generated wrappers is verified
against `api/z3-api.json` during generation so upstream renames or removals
fail loudly at `pixi run generate` time. Handle ownership (`inc_ref` /
`dec_ref` / `del_fn`) is read directly from `snap["handles"]`.

Usage: python -m bindgen.gen_api
"""

import json
import re

from . import config


def _require(snap, *fn_names):
    """Assert every referenced Z3 C function exists in the verified snapshot."""
    missing = [n for n in fn_names if n not in snap["c_functions"]]
    if missing:
        raise RuntimeError(f"gen_api references Z3 C functions missing from snapshot: {', '.join(missing)}")


def _emit_rc_boilerplate(struct_name, c_handle, snap, doc):
    info = snap["handles"][c_handle]
    ownership = info["ownership"]
    if ownership == "refcounted":
        inc_fn, dec_fn = info["inc_ref"], info["dec_ref"]
        _require(snap, inc_fn, dec_fn)
        return f'''
struct {struct_name}(Movable):
    """{doc}"""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: {c_handle}

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: {c_handle}) raises:
        self._owner = owner
        self._raw = raw
        if not self._raw.is_null():
            self._owner[].api[].{inc_fn}(self._owner[].ctx, self._raw)

    def __deinit__(deinit self):
        if not self._raw.is_null():
            self._owner[].api[].{dec_fn}(self._owner[].ctx, self._raw)
'''
    if ownership == "explicit_del":
        del_fn = info["del_fn"]
        _require(snap, del_fn)
        return f'''
struct {struct_name}(Movable):
    """{doc}"""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: {c_handle}

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: {c_handle}):
        self._owner = owner
        self._raw = raw

    def __deinit__(deinit self):
        if not self._raw.is_null():
            self._owner[].api[].{del_fn}(self._owner[].ctx, self._raw)
'''
    raise RuntimeError(f"unexpected ownership {ownership} for {c_handle}")


def emit_api(snap):
    version = snap["z3"]["version"]
    # Verify every C API symbol emitted in the public API exists in the snapshot.
    required = [
        "Z3_get_full_version", "Z3_mk_config", "Z3_del_config", "Z3_set_param_value",
        "Z3_mk_context", "Z3_del_context", "Z3_set_error_handler", "Z3_update_param_value",
        "Z3_mk_string_symbol", "Z3_mk_int_symbol", "Z3_get_symbol_kind", "Z3_get_symbol_string", "Z3_get_symbol_int",
        "Z3_mk_bool_sort", "Z3_mk_int_sort", "Z3_mk_real_sort", "Z3_mk_bv_sort", "Z3_mk_array_sort",
        "Z3_mk_string_sort", "Z3_mk_uninterpreted_sort", "Z3_get_sort_kind", "Z3_sort_to_string",
        "Z3_mk_func_decl", "Z3_mk_app", "Z3_get_decl_name", "Z3_get_arity", "Z3_get_range",
        "Z3_mk_true", "Z3_mk_false", "Z3_mk_const", "Z3_mk_int64", "Z3_mk_real_int64", "Z3_mk_numeral",
        "Z3_is_eq_ast", "Z3_get_ast_hash", "Z3_ast_to_string", "Z3_get_ast_kind", "Z3_get_sort",
        "Z3_is_numeral_ast", "Z3_is_algebraic_number", "Z3_get_numeral_string", "Z3_get_bool_value",
        "Z3_simplify", "Z3_to_app",
        "Z3_mk_unary_minus", "Z3_mk_add", "Z3_mk_sub", "Z3_mk_mul", "Z3_mk_div", "Z3_mk_mod", "Z3_mk_rem",
        "Z3_mk_power", "Z3_mk_int2real", "Z3_mk_real2int", "Z3_mk_is_int",
        "Z3_mk_eq", "Z3_mk_distinct", "Z3_mk_lt", "Z3_mk_le", "Z3_mk_gt", "Z3_mk_ge",
        "Z3_mk_not", "Z3_mk_and", "Z3_mk_or", "Z3_mk_xor", "Z3_mk_implies", "Z3_mk_iff", "Z3_mk_ite",
        "Z3_mk_bvadd", "Z3_mk_bvsub", "Z3_mk_bvmul", "Z3_mk_bvand", "Z3_mk_bvor", "Z3_mk_bvxor",
        "Z3_mk_bvnot", "Z3_mk_bvneg", "Z3_mk_bvult", "Z3_mk_bvule", "Z3_mk_bvslt", "Z3_mk_bvsle",
        "Z3_mk_concat", "Z3_mk_extract",
        "Z3_mk_select", "Z3_mk_store",
        "Z3_mk_forall_const", "Z3_mk_exists_const",
        "Z3_mk_params", "Z3_params_set_bool", "Z3_params_set_uint", "Z3_params_set_double", "Z3_params_set_symbol", "Z3_params_to_string",
        "Z3_mk_tactic", "Z3_tactic_and_then", "Z3_tactic_or_else", "Z3_tactic_try_for", "Z3_tactic_using_params", "Z3_tactic_apply",
        "Z3_mk_goal", "Z3_goal_assert", "Z3_goal_size", "Z3_goal_formula", "Z3_goal_to_string",
        "Z3_apply_result_get_num_subgoals", "Z3_apply_result_get_subgoal",
        "Z3_model_eval", "Z3_model_to_string", "Z3_model_get_num_consts", "Z3_model_get_const_decl",
        "Z3_mk_solver", "Z3_mk_solver_for_logic", "Z3_mk_solver_from_tactic", "Z3_solver_set_params",
        "Z3_solver_push", "Z3_solver_pop", "Z3_solver_reset", "Z3_solver_assert", "Z3_solver_assert_and_track",
        "Z3_solver_check", "Z3_solver_check_assumptions", "Z3_solver_get_model", "Z3_solver_get_unsat_core",
        "Z3_solver_get_reason_unknown", "Z3_solver_to_string", "Z3_solver_from_string", "Z3_solver_get_assertions",
        "Z3_ast_vector_size", "Z3_ast_vector_get",
        "Z3_mk_optimize", "Z3_optimize_set_params", "Z3_optimize_push", "Z3_optimize_pop",
        "Z3_optimize_assert", "Z3_optimize_assert_soft", "Z3_optimize_maximize", "Z3_optimize_minimize",
        "Z3_optimize_check", "Z3_optimize_get_model", "Z3_optimize_get_lower", "Z3_optimize_get_upper",
        "Z3_optimize_to_string",
        "Z3_rcf_mk_rational", "Z3_rcf_mk_small_int", "Z3_rcf_mk_pi", "Z3_rcf_mk_e", "Z3_rcf_mk_infinitesimal",
        "Z3_rcf_add", "Z3_rcf_sub", "Z3_rcf_mul", "Z3_rcf_div", "Z3_rcf_neg", "Z3_rcf_inv", "Z3_rcf_power",
        "Z3_rcf_lt", "Z3_rcf_gt", "Z3_rcf_le", "Z3_rcf_ge", "Z3_rcf_eq", "Z3_rcf_neq",
        "Z3_rcf_is_rational", "Z3_rcf_is_algebraic", "Z3_rcf_is_infinitesimal", "Z3_rcf_is_transcendental",
        "Z3_rcf_num_to_string", "Z3_rcf_num_to_decimal_string", "Z3_rcf_mk_roots",
    ]
    _require(snap, *required)

    params_hdr = _emit_rc_boilerplate("Params", "Z3_params", snap, "RAII Z3 parameter set for configuring solvers, tactics, and optimizers.")
    tactic_hdr = _emit_rc_boilerplate("Tactic", "Z3_tactic", snap, "RAII Z3 tactic for composing custom solver pipelines (e.g. `qfnra-nlsat`).")
    goal_hdr = _emit_rc_boilerplate("Goal", "Z3_goal", snap, "RAII Z3 goal for applying tactics directly.")
    apply_res_hdr = _emit_rc_boilerplate("ApplyResult", "Z3_apply_result", snap, "RAII collection of subgoals produced by applying a `Tactic` to a `Goal`.")
    model_hdr = _emit_rc_boilerplate("Model", "Z3_model", snap, "RAII Z3 satisfying model with exact `apn_mojo` `Integer`/`Rational` extraction.")
    solver_hdr = _emit_rc_boilerplate("Solver", "Z3_solver", snap, "RAII Z3 SMT solver (`QF_NRA` / `qfnra-nlsat`, quantified `NRA`, incremental `push`/`pop`, unsat cores).")
    optimize_hdr = _emit_rc_boilerplate("Optimize", "Z3_optimize", snap, "RAII Z3 optimization solver (`maximize`, `minimize`, soft assertions).")
    rcf_hdr = _emit_rc_boilerplate("RcfNum", "Z3_rcf_num", snap, "RAII Z3 Real Closed Field number (rationals, real algebraic roots, `pi`, `e`, infinitesimals).")

    code = f'''# Generated by bindgen.gen_api from the Z3 {version} API snapshot. Do not edit.
# Regenerate with `pixi run generate`.
"""Idiomatic Mojo 1.2 bindings to Z3 {version} (`libz3`) with exact `apn_mojo` interop.

Memory safety & error handling:
  - `Context` registers `Z3_set_error_handler(ctx, NULL)` so API misuse never
    aborts the process; every raw call checks `Z3_get_error_code` and raises a
    Mojo `Error`.
  - Every handle retains an `ArcPointer[_ContextOwner]`, guaranteeing that all
    `*_dec_ref` / `Z3_rcf_del` destructors run strictly before `Z3_del_context`.
"""

from std.memory import ArcPointer
from apn_mojo import Integer, Rational
from .enums import Lbool, SymbolKind, SortKind, AstKind, ErrorCode
from ._c.ffi import c_bytes, to_string, null, is_null, to_c_int32, to_c_uint32
from ._c.raw import (
    CApiPtr, c_api,
    Z3_context, Z3_symbol, Z3_sort, Z3_func_decl, Z3_ast, Z3_app,
    Z3_params, Z3_tactic, Z3_goal, Z3_apply_result,
    Z3_model, Z3_solver, Z3_optimize, Z3_rcf_num,
)


comptime CHECK_UNSAT: Int8 = -1
comptime CHECK_UNKNOWN: Int8 = 0
comptime CHECK_SAT: Int8 = 1


@fieldwise_init
struct CheckResult(Copyable, ImplicitlyCopyable, Movable, Equatable, Writable):
    """Result of `Solver.check()`, `Solver.check_assumptions()`, or `Optimize.check()`."""

    var code: Int8

    def is_sat(self) -> Bool:
        return self.code == CHECK_SAT

    def is_unsat(self) -> Bool:
        return self.code == CHECK_UNSAT

    def is_unknown(self) -> Bool:
        return self.code == CHECK_UNKNOWN

    def __eq__(self, other: Self) -> Bool:
        return self.code == other.code

    def write_to(self, mut writer: Some[Writer]):
        if self.code == CHECK_SAT:
            writer.write("sat")
        elif self.code == CHECK_UNSAT:
            writer.write("unsat")
        else:
            writer.write("unknown")


def _lbool_to_check(v: Lbool) -> CheckResult:
    if v == Lbool.TRUE:
        return CheckResult(CHECK_SAT)
    if v == Lbool.FALSE:
        return CheckResult(CHECK_UNSAT)
    return CheckResult(CHECK_UNKNOWN)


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


struct _ContextOwner(Movable):
    """Reference-counted owner of a `Z3_context` and the process-wide `CApiPtr`."""

    var api: CApiPtr
    var ctx: Z3_context

    def __init__(out self, api: CApiPtr, ctx: Z3_context):
        self.api = api
        self.ctx = ctx

    def __deinit__(deinit self):
        if not self.ctx.is_null():
            self.api[].Z3_del_context(self.ctx)


struct Symbol(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Z3 symbol handle (string or integer identifier)."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_symbol

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_symbol):
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        return self._raw == other._raw

    def kind(self) raises -> SymbolKind:
        return self._owner[].api[].Z3_get_symbol_kind(self._owner[].ctx, self._raw)

    def to_string(self) raises -> String:
        if self.kind() == SymbolKind.INT_SYMBOL:
            return String(Int(self._owner[].api[].Z3_get_symbol_int(self._owner[].ctx, self._raw)))
        return to_string(self._owner[].api[].Z3_get_symbol_string(self._owner[].ctx, self._raw))


struct Sort(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Z3 sort handle (`Bool`, `Int`, `Real`, `BitVec`, `Array`, `String`, uninterpreted)."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_sort

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_sort):
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        return self._raw == other._raw

    def kind(self) raises -> SortKind:
        return self._owner[].api[].Z3_get_sort_kind(self._owner[].ctx, self._raw)

    def to_string(self) raises -> String:
        return to_string(self._owner[].api[].Z3_sort_to_string(self._owner[].ctx, self._raw))


struct FuncDecl(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Z3 function declaration handle."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_func_decl

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_func_decl):
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        return self._raw == other._raw

    def name(self) raises -> String:
        var sym = self._owner[].api[].Z3_get_decl_name(self._owner[].ctx, self._raw)
        return Symbol(self._owner, sym).to_string()

    def arity(self) raises -> Int:
        return Int(self._owner[].api[].Z3_get_arity(self._owner[].ctx, self._raw))

    def range(self) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_get_range(self._owner[].ctx, self._raw))


struct Ast(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Z3 AST term or formula handle."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_ast

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_ast):
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        if self._raw == other._raw:
            return True
        try:
            return self._owner[].api[].Z3_is_eq_ast(self._owner[].ctx, self._raw, other._raw)
        except:
            return False

    def hash_code(self) raises -> UInt32:
        return self._owner[].api[].Z3_get_ast_hash(self._owner[].ctx, self._raw)

    def kind(self) raises -> AstKind:
        return self._owner[].api[].Z3_get_ast_kind(self._owner[].ctx, self._raw)

    def sort(self) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_get_sort(self._owner[].ctx, self._raw))

    def simplify(self) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_simplify(self._owner[].ctx, self._raw))

    def to_string(self) raises -> String:
        return to_string(self._owner[].api[].Z3_ast_to_string(self._owner[].ctx, self._raw))

    def is_numeral(self) raises -> Bool:
        return self._owner[].api[].Z3_is_numeral_ast(self._owner[].ctx, self._raw)

    def is_algebraic_number(self) raises -> Bool:
        return self._owner[].api[].Z3_is_algebraic_number(self._owner[].ctx, self._raw)

    def as_bool(self) raises -> Optional[Bool]:
        var lb = self._owner[].api[].Z3_get_bool_value(self._owner[].ctx, self._raw)
        if lb == Lbool.TRUE:
            return True
        if lb == Lbool.FALSE:
            return False
        return None

    def as_integer(self) raises -> Optional[Integer]:
        """Extract exact arbitrary-precision `apn_mojo.Integer` if this AST is an integer numeral."""
        if not self.is_numeral() or self.is_algebraic_number():
            return None
        var s = String(to_string(self._owner[].api[].Z3_get_numeral_string(self._owner[].ctx, self._raw)).strip())
        if s.byte_length() == 0 or s.find("/") >= 0 or s.find(".") >= 0:
            return None
        try:
            return Integer(s)
        except:
            return None

    def as_rational(self) raises -> Optional[Rational]:
        """Extract exact arbitrary-precision `apn_mojo.Rational` if this AST is a rational numeral."""
        if not self.is_numeral() or self.is_algebraic_number():
            return None
        var s = to_string(self._owner[].api[].Z3_get_numeral_string(self._owner[].ctx, self._raw))
        try:
            return _parse_rational_str(s)
        except:
            return None


struct Context(Copyable, Movable):
    """Z3 logical context owning sorts, symbols, ASTs, solvers, tactics, and RCF numerals."""

    var _owner: ArcPointer[_ContextOwner]

    def __init__(out self) raises:
        var api = c_api()
        var cfg = api[].Z3_mk_config()
        var ctx = api[].Z3_mk_context(cfg)
        api[].Z3_del_config(cfg)
        if ctx.is_null():
            raise Error("z3_mojo: Z3_mk_context returned NULL")
        # Disable default aborting error handler; raw.mojo checks Z3_get_error_code.
        api[].Z3_set_error_handler(ctx, null[NoneType]())
        self._owner = ArcPointer(_ContextOwner(api, ctx))

    def __init__(out self, *, copy: Self):
        self._owner = copy._owner

    def version(self) raises -> String:
        return to_string(self._owner[].api[].Z3_get_full_version())

    def update_param(self, key: String, val: String) raises:
        var kb = c_bytes(key)
        var vb = c_bytes(val)
        self._owner[].api[].Z3_update_param_value(self._owner[].ctx, kb.unsafe_ptr(), vb.unsafe_ptr())

    def _mk_sym(self, name: String) raises -> Z3_symbol:
        var nb = c_bytes(name)
        return self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, nb.unsafe_ptr())

    def mk_symbol(self, name: String) raises -> Symbol:
        return Symbol(self._owner, self._mk_sym(name))

    def mk_int_symbol(self, i: Int) raises -> Symbol:
        return Symbol(self._owner, self._owner[].api[].Z3_mk_int_symbol(self._owner[].ctx, to_c_int32(i)))

    # ---- Sorts ----

    def bool_sort(self) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_mk_bool_sort(self._owner[].ctx))

    def int_sort(self) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_mk_int_sort(self._owner[].ctx))

    def real_sort(self) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_mk_real_sort(self._owner[].ctx))

    def string_sort(self) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_mk_string_sort(self._owner[].ctx))

    def bv_sort(self, width: Int) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_mk_bv_sort(self._owner[].ctx, to_c_uint32(width)))

    def array_sort(self, domain: Sort, range_: Sort) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_mk_array_sort(self._owner[].ctx, domain._raw, range_._raw))

    def uninterpreted_sort(self, name: String) raises -> Sort:
        return Sort(self._owner, self._owner[].api[].Z3_mk_uninterpreted_sort(self._owner[].ctx, self._mk_sym(name)))

    # ---- Functions & Constants ----

    def mk_func_decl(self, name: String, domain: List[Sort], range_: Sort) raises -> FuncDecl:
        var dom = List[Z3_sort](capacity=len(domain))
        for i in range(len(domain)):
            dom.append(domain[i]._raw)
        var raw = self._owner[].api[].Z3_mk_func_decl(
            self._owner[].ctx, self._mk_sym(name), to_c_uint32(len(dom)), dom.unsafe_ptr(), range_._raw
        )
        return FuncDecl(self._owner, raw)

    def mk_app(self, decl: FuncDecl, args: List[Ast]) raises -> Ast:
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(
            self._owner,
            self._owner[].api[].Z3_mk_app(self._owner[].ctx, decl._raw, to_c_uint32(len(arr)), arr.unsafe_ptr()),
        )

    def mk_true(self) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_true(self._owner[].ctx))

    def mk_false(self) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_false(self._owner[].ctx))

    def mk_bool(self, val: Bool) raises -> Ast:
        return self.mk_true() if val else self.mk_false()

    def mk_const(self, name: String, sort: Sort) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_const(self._owner[].ctx, self._mk_sym(name), sort._raw))

    def mk_bool_const(self, name: String) raises -> Ast:
        return self.mk_const(name, self.bool_sort())

    def mk_int_const(self, name: String) raises -> Ast:
        return self.mk_const(name, self.int_sort())

    def mk_real_const(self, name: String) raises -> Ast:
        return self.mk_const(name, self.real_sort())

    def mk_bv_const(self, name: String, width: Int) raises -> Ast:
        return self.mk_const(name, self.bv_sort(width))

    def mk_int(self, val: Int) raises -> Ast:
        var isort = self._owner[].api[].Z3_mk_int_sort(self._owner[].ctx)
        return Ast(self._owner, self._owner[].api[].Z3_mk_int64(self._owner[].ctx, Int64(val), isort))

    def mk_integer(self, val: Integer) raises -> Ast:
        var isort = self._owner[].api[].Z3_mk_int_sort(self._owner[].ctx)
        var sb = c_bytes(String(val))
        return Ast(self._owner, self._owner[].api[].Z3_mk_numeral(self._owner[].ctx, sb.unsafe_ptr(), isort))

    def mk_real(self, val: Int) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_real_int64(self._owner[].ctx, Int64(val), Int64(1)))

    def mk_real(self, val: Rational) raises -> Ast:
        """Create an exact arbitrary-precision Z3 Real numeral from `apn_mojo.Rational`."""
        var num = val.numerator()
        var den = val.denominator()
        try:
            var ni = Int64(Int(num))
            var di = Int64(Int(den))
            return Ast(self._owner, self._owner[].api[].Z3_mk_real_int64(self._owner[].ctx, ni, di))
        except:
            var rsort = self._owner[].api[].Z3_mk_real_sort(self._owner[].ctx)
            var sb = c_bytes(String(num, "/", den))
            return Ast(self._owner, self._owner[].api[].Z3_mk_numeral(self._owner[].ctx, sb.unsafe_ptr(), rsort))

    def mk_bv(self, val: Int, width: Int) raises -> Ast:
        var bvs = self.bv_sort(width)
        return Ast(self._owner, self._owner[].api[].Z3_mk_int64(self._owner[].ctx, Int64(val), bvs._raw))

    # ---- Arithmetic ----

    def mk_neg(self, a: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_unary_minus(self._owner[].ctx, a._raw))

    def mk_add(self, a: Ast, b: Ast) raises -> Ast:
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_add(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_add(self, args: List[Ast]) raises -> Ast:
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_add(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_sub(self, a: Ast, b: Ast) raises -> Ast:
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_sub(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_mul(self, a: Ast, b: Ast) raises -> Ast:
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_mul(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_mul(self, args: List[Ast]) raises -> Ast:
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_mul(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_div(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_div(self._owner[].ctx, a._raw, b._raw))

    def mk_mod(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_mod(self._owner[].ctx, a._raw, b._raw))

    def mk_rem(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_rem(self._owner[].ctx, a._raw, b._raw))

    def mk_pow(self, base: Ast, exp: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_power(self._owner[].ctx, base._raw, exp._raw))

    def mk_int2real(self, a: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_int2real(self._owner[].ctx, a._raw))

    def mk_real2int(self, a: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_real2int(self._owner[].ctx, a._raw))

    def mk_is_int(self, a: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_is_int(self._owner[].ctx, a._raw))

    # ---- Relations & Boolean Connectives ----

    def mk_eq(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_eq(self._owner[].ctx, a._raw, b._raw))

    def mk_distinct(self, args: List[Ast]) raises -> Ast:
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_distinct(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_lt(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_lt(self._owner[].ctx, a._raw, b._raw))

    def mk_le(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_le(self._owner[].ctx, a._raw, b._raw))

    def mk_gt(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_gt(self._owner[].ctx, a._raw, b._raw))

    def mk_ge(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_ge(self._owner[].ctx, a._raw, b._raw))

    def mk_not(self, a: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_not(self._owner[].ctx, a._raw))

    def mk_and(self, a: Ast, b: Ast) raises -> Ast:
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_and(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_and(self, args: List[Ast]) raises -> Ast:
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_and(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_or(self, a: Ast, b: Ast) raises -> Ast:
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_or(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_or(self, args: List[Ast]) raises -> Ast:
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_or(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_xor(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_xor(self._owner[].ctx, a._raw, b._raw))

    def mk_implies(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_implies(self._owner[].ctx, a._raw, b._raw))

    def mk_iff(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_iff(self._owner[].ctx, a._raw, b._raw))

    def mk_ite(self, cond: Ast, then_t: Ast, else_t: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_ite(self._owner[].ctx, cond._raw, then_t._raw, else_t._raw))

    # ---- BitVectors & Arrays ----

    def mk_bvadd(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvadd(self._owner[].ctx, a._raw, b._raw))

    def mk_bvsub(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvsub(self._owner[].ctx, a._raw, b._raw))

    def mk_bvmul(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvmul(self._owner[].ctx, a._raw, b._raw))

    def mk_bvand(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvand(self._owner[].ctx, a._raw, b._raw))

    def mk_bvor(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvor(self._owner[].ctx, a._raw, b._raw))

    def mk_bvxor(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvxor(self._owner[].ctx, a._raw, b._raw))

    def mk_bvnot(self, a: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvnot(self._owner[].ctx, a._raw))

    def mk_bvneg(self, a: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvneg(self._owner[].ctx, a._raw))

    def mk_bvult(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvult(self._owner[].ctx, a._raw, b._raw))

    def mk_bvule(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvule(self._owner[].ctx, a._raw, b._raw))

    def mk_bvslt(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvslt(self._owner[].ctx, a._raw, b._raw))

    def mk_bvsle(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvsle(self._owner[].ctx, a._raw, b._raw))

    def mk_concat(self, a: Ast, b: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_concat(self._owner[].ctx, a._raw, b._raw))

    def mk_extract(self, high: Int, low: Int, a: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_extract(self._owner[].ctx, to_c_uint32(high), to_c_uint32(low), a._raw))

    def mk_select(self, arr: Ast, idx: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_select(self._owner[].ctx, arr._raw, idx._raw))

    def mk_store(self, arr: Ast, idx: Ast, val: Ast) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_mk_store(self._owner[].ctx, arr._raw, idx._raw, val._raw))

    # ---- Quantifiers ----

    def mk_forall(self, bound_consts: List[Ast], body: Ast) raises -> Ast:
        var apps = List[Z3_app](capacity=len(bound_consts))
        for i in range(len(bound_consts)):
            apps.append(self._owner[].api[].Z3_to_app(self._owner[].ctx, bound_consts[i]._raw))
        var raw = self._owner[].api[].Z3_mk_forall_const(
            self._owner[].ctx, UInt32(0), to_c_uint32(len(apps)), apps.unsafe_ptr(),
            UInt32(0), null[Z3_pattern](), body._raw,
        )
        return Ast(self._owner, raw)

    def mk_exists(self, bound_consts: List[Ast], body: Ast) raises -> Ast:
        var apps = List[Z3_app](capacity=len(bound_consts))
        for i in range(len(bound_consts)):
            apps.append(self._owner[].api[].Z3_to_app(self._owner[].ctx, bound_consts[i]._raw))
        var raw = self._owner[].api[].Z3_mk_exists_const(
            self._owner[].ctx, UInt32(0), to_c_uint32(len(apps)), apps.unsafe_ptr(),
            UInt32(0), null[Z3_pattern](), body._raw,
        )
        return Ast(self._owner, raw)

    # ---- RCF Numerals ----

    def mk_rcf_rational(self, val: Rational) raises -> RcfNum:
        var sb = c_bytes(String(val.numerator(), "/", val.denominator()))
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_rational(self._owner[].ctx, sb.unsafe_ptr()))

    def mk_rcf_int(self, val: Int) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_small_int(self._owner[].ctx, to_c_int32(val)))

    def mk_rcf_pi(self) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_pi(self._owner[].ctx))

    def mk_rcf_e(self) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_e(self._owner[].ctx))

    def mk_rcf_infinitesimal(self) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_infinitesimal(self._owner[].ctx))
{params_hdr}
    @staticmethod
    def create(ctx: Context) raises -> Params:
        var raw = ctx._owner[].api[].Z3_mk_params(ctx._owner[].ctx)
        return Params(ctx._owner, raw)

    def set_bool(self, key: String, val: Bool) raises:
        var kb = c_bytes(key)
        var sym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, kb.unsafe_ptr())
        self._owner[].api[].Z3_params_set_bool(self._owner[].ctx, self._raw, sym, val)

    def set_uint(self, key: String, val: Int) raises:
        var kb = c_bytes(key)
        var sym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, kb.unsafe_ptr())
        self._owner[].api[].Z3_params_set_uint(self._owner[].ctx, self._raw, sym, to_c_uint32(val))

    def set_double(self, key: String, val: Float64) raises:
        var kb = c_bytes(key)
        var sym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, kb.unsafe_ptr())
        self._owner[].api[].Z3_params_set_double(self._owner[].ctx, self._raw, sym, val)

    def set_symbol(self, key: String, val: String) raises:
        var kb = c_bytes(key)
        var vb = c_bytes(val)
        var ksym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, kb.unsafe_ptr())
        var vsym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, vb.unsafe_ptr())
        self._owner[].api[].Z3_params_set_symbol(self._owner[].ctx, self._raw, ksym, vsym)

    def to_string(self) raises -> String:
        return to_string(self._owner[].api[].Z3_params_to_string(self._owner[].ctx, self._raw))
{goal_hdr}
    @staticmethod
    def create(ctx: Context, models: Bool = True, unsat_cores: Bool = False, proofs: Bool = False) raises -> Goal:
        var raw = ctx._owner[].api[].Z3_mk_goal(ctx._owner[].ctx, models, unsat_cores, proofs)
        return Goal(ctx._owner, raw)

    def assert_formula(self, formula: Ast) raises:
        self._owner[].api[].Z3_goal_assert(self._owner[].ctx, self._raw, formula._raw)

    def size(self) raises -> Int:
        return Int(self._owner[].api[].Z3_goal_size(self._owner[].ctx, self._raw))

    def formula(self, index: Int) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_goal_formula(self._owner[].ctx, self._raw, to_c_uint32(index)))

    def to_string(self) raises -> String:
        return to_string(self._owner[].api[].Z3_goal_to_string(self._owner[].ctx, self._raw))
{apply_res_hdr}
    def num_subgoals(self) raises -> Int:
        return Int(self._owner[].api[].Z3_apply_result_get_num_subgoals(self._owner[].ctx, self._raw))

    def subgoal(self, index: Int) raises -> Goal:
        var raw = self._owner[].api[].Z3_apply_result_get_subgoal(self._owner[].ctx, self._raw, to_c_uint32(index))
        return Goal(self._owner, raw)
{tactic_hdr}
    @staticmethod
    def create(ctx: Context, name: String) raises -> Tactic:
        var nb = c_bytes(name)
        var raw = ctx._owner[].api[].Z3_mk_tactic(ctx._owner[].ctx, nb.unsafe_ptr())
        return Tactic(ctx._owner, raw)

    def and_then(self, other: Tactic) raises -> Tactic:
        var raw = self._owner[].api[].Z3_tactic_and_then(self._owner[].ctx, self._raw, other._raw)
        return Tactic(self._owner, raw)

    def or_else(self, other: Tactic) raises -> Tactic:
        var raw = self._owner[].api[].Z3_tactic_or_else(self._owner[].ctx, self._raw, other._raw)
        return Tactic(self._owner, raw)

    def try_for(self, ms: Int) raises -> Tactic:
        var raw = self._owner[].api[].Z3_tactic_try_for(self._owner[].ctx, self._raw, to_c_uint32(ms))
        return Tactic(self._owner, raw)

    def with_params(self, params: Params) raises -> Tactic:
        var raw = self._owner[].api[].Z3_tactic_using_params(self._owner[].ctx, self._raw, params._raw)
        return Tactic(self._owner, raw)

    def apply(self, goal: Goal) raises -> ApplyResult:
        var raw = self._owner[].api[].Z3_tactic_apply(self._owner[].ctx, self._raw, goal._raw)
        return ApplyResult(self._owner, raw)

    def to_solver(self) raises -> Solver:
        var raw = self._owner[].api[].Z3_mk_solver_from_tactic(self._owner[].ctx, self._raw)
        return Solver(self._owner, raw, is_tactic=True)
{model_hdr}
    def eval(self, ast: Ast, model_completion: Bool = True) raises -> Optional[Ast]:
        if self._raw.is_null():
            return None
        var out_raw = Z3_ast(null[NoneType]())
        var ok = self._owner[].api[].Z3_model_eval(
            self._owner[].ctx, self._raw, ast._raw, model_completion, Pointer(to=out_raw)
        )
        if not ok or out_raw.is_null():
            return None
        return Ast(self._owner, out_raw)

    def get_bool(self, ast: Ast) raises -> Optional[Bool]:
        var ev = self.eval(ast, model_completion=True)
        if ev:
            return ev.value().as_bool()
        return None

    def get_integer(self, ast: Ast) raises -> Optional[Integer]:
        var ev = self.eval(ast, model_completion=True)
        if ev:
            return ev.value().as_integer()
        return None

    def get_rational(self, ast: Ast) raises -> Optional[Rational]:
        var ev = self.eval(ast, model_completion=True)
        if ev:
            return ev.value().as_rational()
        return None

    def num_consts(self) raises -> Int:
        return Int(self._owner[].api[].Z3_model_get_num_consts(self._owner[].ctx, self._raw))

    def const_decl(self, index: Int) raises -> FuncDecl:
        return FuncDecl(self._owner, self._owner[].api[].Z3_model_get_const_decl(self._owner[].ctx, self._raw, to_c_uint32(index)))

    def to_string(self) raises -> String:
        return to_string(self._owner[].api[].Z3_model_to_string(self._owner[].ctx, self._raw))


struct Solver(Movable):
    """RAII Z3 SMT solver (`QF_NRA` / `qfnra-nlsat`, quantified `NRA`, incremental `push`/`pop`, unsat cores)."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_solver
    var _is_tactic: Bool

    def __init__(out self, ctx: Context) raises:
        self._owner = ctx._owner
        self._raw = self._owner[].api[].Z3_mk_solver(self._owner[].ctx)
        self._is_tactic = False
        if not self._raw.is_null():
            self._owner[].api[].{snap["handles"]["Z3_solver"]["inc_ref"]}(self._owner[].ctx, self._raw)

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_solver, is_tactic: Bool = False) raises:
        self._owner = owner
        self._raw = raw
        self._is_tactic = is_tactic
        if not self._raw.is_null():
            self._owner[].api[].{snap["handles"]["Z3_solver"]["inc_ref"]}(self._owner[].ctx, self._raw)

    def __deinit__(deinit self):
        if not self._raw.is_null():
            self._owner[].api[].{snap["handles"]["Z3_solver"]["dec_ref"]}(self._owner[].ctx, self._raw)

    @staticmethod
    def for_logic(ctx: Context, logic: String) raises -> Solver:
        """Create a logic-specialized solver (e.g. `'QF_NRA'` — uses `nlsat` AND supports unsat cores)."""
        var sym = ctx._mk_sym(logic)
        var raw = ctx._owner[].api[].Z3_mk_solver_for_logic(ctx._owner[].ctx, sym)
        return Solver(ctx._owner, raw, is_tactic=False)

    @staticmethod
    def from_tactic(ctx: Context, tactic_name: String) raises -> Solver:
        """Create a solver directly from a named Z3 tactic (e.g. `'qfnra-nlsat'`)."""
        var tac = Tactic.create(ctx, tactic_name)
        return tac.to_solver()

    def set_params(self, params: Params) raises:
        self._owner[].api[].Z3_solver_set_params(self._owner[].ctx, self._raw, params._raw)

    def set_param_uint(self, key: String, val: Int) raises:
        var p = Params(self._owner, self._owner[].api[].Z3_mk_params(self._owner[].ctx))
        p.set_uint(key, val)
        self.set_params(p)

    def set_param_bool(self, key: String, val: Bool) raises:
        var p = Params(self._owner, self._owner[].api[].Z3_mk_params(self._owner[].ctx))
        p.set_bool(key, val)
        self.set_params(p)

    def set_timeout_ms(self, ms: Int) raises:
        self.set_param_uint("timeout", ms)

    def set_rlimit(self, limit: Int) raises:
        self.set_param_uint("rlimit", limit)

    def set_seed(self, seed: Int) raises:
        if self._is_tactic:
            self.set_param_uint("seed", seed)
        else:
            self.set_param_uint("random_seed", seed)

    def set_unsat_core(self, enable: Bool = True) raises:
        self.set_param_bool("unsat_core", enable)

    def push(self) raises:
        self._owner[].api[].Z3_solver_push(self._owner[].ctx, self._raw)

    def pop(self, n: Int = 1) raises:
        self._owner[].api[].Z3_solver_pop(self._owner[].ctx, self._raw, to_c_uint32(n))

    def reset(self) raises:
        self._owner[].api[].Z3_solver_reset(self._owner[].ctx, self._raw)

    def assert_formula(self, formula: Ast) raises:
        self._owner[].api[].Z3_solver_assert(self._owner[].ctx, self._raw, formula._raw)

    def assert_and_track(self, formula: Ast, tracker: Ast) raises:
        self._owner[].api[].Z3_solver_assert_and_track(self._owner[].ctx, self._raw, formula._raw, tracker._raw)

    def from_string(self, smt2: String) raises:
        var sb = c_bytes(smt2)
        self._owner[].api[].Z3_solver_from_string(self._owner[].ctx, self._raw, sb.unsafe_ptr())

    def to_string(self) raises -> String:
        return to_string(self._owner[].api[].Z3_solver_to_string(self._owner[].ctx, self._raw))

    def assertions(self) raises -> List[Ast]:
        var vec = self._owner[].api[].Z3_solver_get_assertions(self._owner[].ctx, self._raw)
        if vec.is_null():
            return List[Ast]()
        self._owner[].api[].{snap["handles"]["Z3_ast_vector"]["inc_ref"]}(self._owner[].ctx, vec)
        var n = Int(self._owner[].api[].Z3_ast_vector_size(self._owner[].ctx, vec))
        var out = List[Ast](capacity=n)
        for i in range(n):
            out.append(Ast(self._owner, self._owner[].api[].Z3_ast_vector_get(self._owner[].ctx, vec, to_c_uint32(i))))
        self._owner[].api[].{snap["handles"]["Z3_ast_vector"]["dec_ref"]}(self._owner[].ctx, vec)
        return out^

    def check(self) raises -> CheckResult:
        return _lbool_to_check(self._owner[].api[].Z3_solver_check(self._owner[].ctx, self._raw))

    def check_assumptions(self, assumptions: List[Ast]) raises -> CheckResult:
        var arr = List[Z3_ast](capacity=len(assumptions))
        for i in range(len(assumptions)):
            arr.append(assumptions[i]._raw)
        var res = self._owner[].api[].Z3_solver_check_assumptions(
            self._owner[].ctx, self._raw, to_c_uint32(len(arr)), arr.unsafe_ptr()
        )
        return _lbool_to_check(res)

    def get_model(self) raises -> Optional[Model]:
        var m = self._owner[].api[].Z3_solver_get_model(self._owner[].ctx, self._raw)
        if m.is_null():
            return None
        return Model(self._owner, m)

    def get_unsat_core(self) raises -> List[Ast]:
        var vec = self._owner[].api[].Z3_solver_get_unsat_core(self._owner[].ctx, self._raw)
        if vec.is_null():
            return List[Ast]()
        self._owner[].api[].{snap["handles"]["Z3_ast_vector"]["inc_ref"]}(self._owner[].ctx, vec)
        var n = Int(self._owner[].api[].Z3_ast_vector_size(self._owner[].ctx, vec))
        var out = List[Ast](capacity=n)
        for i in range(n):
            out.append(Ast(self._owner, self._owner[].api[].Z3_ast_vector_get(self._owner[].ctx, vec, to_c_uint32(i))))
        self._owner[].api[].{snap["handles"]["Z3_ast_vector"]["dec_ref"]}(self._owner[].ctx, vec)
        return out^

    def reason_unknown(self) raises -> String:
        return to_string(self._owner[].api[].Z3_solver_get_reason_unknown(self._owner[].ctx, self._raw))
{optimize_hdr}
    @staticmethod
    def create(ctx: Context) raises -> Optimize:
        var raw = ctx._owner[].api[].Z3_mk_optimize(ctx._owner[].ctx)
        return Optimize(ctx._owner, raw)

    def set_params(self, params: Params) raises:
        self._owner[].api[].Z3_optimize_set_params(self._owner[].ctx, self._raw, params._raw)

    def set_timeout_ms(self, ms: Int) raises:
        var p = Params(self._owner, self._owner[].api[].Z3_mk_params(self._owner[].ctx))
        p.set_uint("timeout", ms)
        self.set_params(p)

    def push(self) raises:
        self._owner[].api[].Z3_optimize_push(self._owner[].ctx, self._raw)

    def pop(self) raises:
        self._owner[].api[].Z3_optimize_pop(self._owner[].ctx, self._raw)

    def assert_formula(self, formula: Ast) raises:
        self._owner[].api[].Z3_optimize_assert(self._owner[].ctx, self._raw, formula._raw)

    def assert_soft(self, formula: Ast, weight: String = "1", group: String = "") raises -> Int:
        var wb = c_bytes(weight)
        var gsym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, c_bytes(group).unsafe_ptr())
        return Int(self._owner[].api[].Z3_optimize_assert_soft(self._owner[].ctx, self._raw, formula._raw, wb.unsafe_ptr(), gsym))

    def maximize(self, expr: Ast) raises -> Int:
        return Int(self._owner[].api[].Z3_optimize_maximize(self._owner[].ctx, self._raw, expr._raw))

    def minimize(self, expr: Ast) raises -> Int:
        return Int(self._owner[].api[].Z3_optimize_minimize(self._owner[].ctx, self._raw, expr._raw))

    def check(self) raises -> CheckResult:
        var res = self._owner[].api[].Z3_optimize_check(self._owner[].ctx, self._raw, UInt32(0), null[Z3_ast]())
        return _lbool_to_check(res)

    def get_model(self) raises -> Optional[Model]:
        var m = self._owner[].api[].Z3_optimize_get_model(self._owner[].ctx, self._raw)
        if m.is_null():
            return None
        return Model(self._owner, m)

    def get_lower(self, handle: Int) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_optimize_get_lower(self._owner[].ctx, self._raw, to_c_uint32(handle)))

    def get_upper(self, handle: Int) raises -> Ast:
        return Ast(self._owner, self._owner[].api[].Z3_optimize_get_upper(self._owner[].ctx, self._raw, to_c_uint32(handle)))

    def to_string(self) raises -> String:
        return to_string(self._owner[].api[].Z3_optimize_to_string(self._owner[].ctx, self._raw))
{rcf_hdr}
    def add(self, other: RcfNum) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_add(self._owner[].ctx, self._raw, other._raw))

    def sub(self, other: RcfNum) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_sub(self._owner[].ctx, self._raw, other._raw))

    def mul(self, other: RcfNum) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mul(self._owner[].ctx, self._raw, other._raw))

    def div(self, other: RcfNum) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_div(self._owner[].ctx, self._raw, other._raw))

    def neg(self) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_neg(self._owner[].ctx, self._raw))

    def inv(self) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_inv(self._owner[].ctx, self._raw))

    def power(self, k: Int) raises -> RcfNum:
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_power(self._owner[].ctx, self._raw, to_c_uint32(k)))

    def lt(self, other: RcfNum) raises -> Bool:
        return self._owner[].api[].Z3_rcf_lt(self._owner[].ctx, self._raw, other._raw)

    def le(self, other: RcfNum) raises -> Bool:
        return self._owner[].api[].Z3_rcf_le(self._owner[].ctx, self._raw, other._raw)

    def gt(self, other: RcfNum) raises -> Bool:
        return self._owner[].api[].Z3_rcf_gt(self._owner[].ctx, self._raw, other._raw)

    def ge(self, other: RcfNum) raises -> Bool:
        return self._owner[].api[].Z3_rcf_ge(self._owner[].ctx, self._raw, other._raw)

    def eq(self, other: RcfNum) raises -> Bool:
        return self._owner[].api[].Z3_rcf_eq(self._owner[].ctx, self._raw, other._raw)

    def is_rational(self) raises -> Bool:
        return self._owner[].api[].Z3_rcf_is_rational(self._owner[].ctx, self._raw)

    def is_algebraic(self) raises -> Bool:
        return self._owner[].api[].Z3_rcf_is_algebraic(self._owner[].ctx, self._raw)

    def is_infinitesimal(self) raises -> Bool:
        return self._owner[].api[].Z3_rcf_is_infinitesimal(self._owner[].ctx, self._raw)

    def is_transcendental(self) raises -> Bool:
        return self._owner[].api[].Z3_rcf_is_transcendental(self._owner[].ctx, self._raw)

    def to_string(self, compact: Bool = True, html: Bool = False) raises -> String:
        return to_string(self._owner[].api[].Z3_rcf_num_to_string(self._owner[].ctx, self._raw, compact, html))

    def to_decimal(self, prec: Int = 15) raises -> String:
        return to_string(self._owner[].api[].Z3_rcf_num_to_decimal_string(self._owner[].ctx, self._raw, to_c_uint32(prec)))

    @staticmethod
    def mk_roots(ctx: Context, coeffs: List[RcfNum]) raises -> List[RcfNum]:
        """Isolate all real roots of `coeffs[0] + coeffs[1]*x + ... + coeffs[n-1]*x^(n-1)`."""
        var n = len(coeffs)
        var raw_a = List[Z3_rcf_num](capacity=n)
        var raw_roots = List[Z3_rcf_num](capacity=n)
        for i in range(n):
            raw_a.append(coeffs[i]._raw)
            raw_roots.append(Z3_rcf_num(null[NoneType]()))
        var count = Int(
            ctx._owner[].api[].Z3_rcf_mk_roots(
                ctx._owner[].ctx, to_c_uint32(n), raw_a.unsafe_ptr(), raw_roots.unsafe_ptr()
            )
        )
        var out = List[RcfNum](capacity=count)
        for i in range(count):
            out.append(RcfNum(ctx._owner, raw_roots[i]))
        return out^
'''
    # Import Z3_pattern used by mk_forall / mk_exists
    code = code.replace(
        "Z3_context, Z3_symbol, Z3_sort, Z3_func_decl, Z3_ast, Z3_app,",
        "Z3_context, Z3_symbol, Z3_sort, Z3_func_decl, Z3_ast, Z3_app, Z3_pattern,",
    )
    return code


def emit_init(snap):
    version = snap["z3"]["version"]
    enum_names = ", ".join(sorted(info["mojo_name"] for info in snap["enums"].values()))
    return f'''# Generated by bindgen.gen_api from the Z3 {version} API snapshot. Do not edit.
# Regenerate with `pixi run generate`.
"""In-process Mojo 1.2 bindings to the Z3 {version} SMT solver C API (`libz3`)."""

from .api import (
    Context, Symbol, Sort, FuncDecl, Ast,
    Params, Goal, ApplyResult, Tactic,
    Model, Solver, Optimize, RcfNum,
    CheckResult, CHECK_SAT, CHECK_UNSAT, CHECK_UNKNOWN,
)
from .enums import {enum_names}
'''


def main():
    snap = json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
    api_path = config.PACKAGE_DIR / "api.mojo"
    init_path = config.PACKAGE_DIR / "__init__.mojo"
    api_path.write_text(emit_api(snap), encoding="utf-8")
    init_path.write_text(emit_init(snap), encoding="utf-8")
    print(f"Wrote {api_path.relative_to(config.ROOT)} and {init_path.relative_to(config.ROOT)} for Z3 {snap['z3']['version']}")


if __name__ == "__main__":
    main()
