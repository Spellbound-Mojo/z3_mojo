"""Auto-generate the complete public Mojo API (`src/z3_mojo/api.mojo` and
`src/z3_mojo/__init__.mojo`) directly from `api/z3-api.json`.

Design:
  - Every one of Z3's 29 opaque handle types has a typed, memory-safe Mojo struct
    (17 ref-counted RAII structs, 5 explicit-delete RAII structs, 6 context-managed
    `ImplicitlyCopyable` handles, and 1 borrowed `SolverCallback`).
  - `classify_public(snap, ov)` accounts for 100% (817/817) of the Z3 C API:
      * `lifecycle` — automatic RAII `*_inc_ref` / `*_dec_ref` / `Z3_del_*` / `Z3_set_error_handler`
      * `manual`    — ergonomic wrappers (exact `apn_mojo` `Integer`/`Rational`, `CheckResult`,
                      overloaded arithmetic, tuple/enum/datatype/list constructors, `rcf_mk_roots`, etc.)
      * `auto`      — auto-generated safe Mojo methods across `Context`, all handle structs, and globals
      * `excluded`  — explicitly justified in `bindgen/overrides.toml` (raw C callbacks & manual RC)
      * `unresolved`— fails `pixi run check-api` if a future Z3 release adds an unsupported signature!

Usage: python -m bindgen.gen_api
"""

import json
import re

from . import config

RESERVED = {
    "and", "as", "assert", "async", "await", "break", "case", "class", "comptime",
    "continue", "def", "del", "deinit", "elif", "else", "except", "finally", "fn",
    "for", "from", "global", "if", "import", "in", "inout", "is", "lambda", "len",
    "match", "mut", "nonlocal", "not", "or", "out", "owned", "pass", "raise", "raises",
    "range", "read", "ref", "return", "self", "struct", "trait", "try", "type", "var",
    "while", "with", "yield",
}

HANDLE_STRUCTS = {
    "Z3_config": "Config",
    "Z3_context": "Context",
    "Z3_symbol": "Symbol",
    "Z3_sort": "Sort",
    "Z3_func_decl": "FuncDecl",
    "Z3_ast": "Ast",
    "Z3_app": "App",
    "Z3_pattern": "Pattern",
    "Z3_model": "Model",
    "Z3_constructor": "Constructor",
    "Z3_constructor_list": "ConstructorList",
    "Z3_params": "Params",
    "Z3_param_descrs": "ParamDescrs",
    "Z3_parser_context": "ParserContext",
    "Z3_goal": "Goal",
    "Z3_tactic": "Tactic",
    "Z3_simplifier": "Simplifier",
    "Z3_probe": "Probe",
    "Z3_stats": "Stats",
    "Z3_solver": "Solver",
    "Z3_solver_callback": "SolverCallback",
    "Z3_ast_vector": "AstVector",
    "Z3_ast_map": "AstMap",
    "Z3_apply_result": "ApplyResult",
    "Z3_func_interp": "FuncInterp",
    "Z3_func_entry": "FuncEntry",
    "Z3_fixedpoint": "Fixedpoint",
    "Z3_optimize": "Optimize",
    "Z3_rcf_num": "RcfNum",
}

# Handle types that own dedicated receiver methods when appearing as param 1 after `Z3_context`
# (matched by function name prefix `Z3_<stem>_`).
RECEIVER_STEMS = {
    "Z3_solver": ("Solver", "Z3_solver_"),
    "Z3_model": ("Model", "Z3_model_"),
    "Z3_optimize": ("Optimize", "Z3_optimize_"),
    "Z3_fixedpoint": ("Fixedpoint", "Z3_fixedpoint_"),
    "Z3_goal": ("Goal", "Z3_goal_"),
    "Z3_tactic": ("Tactic", "Z3_tactic_"),
    "Z3_probe": ("Probe", "Z3_probe_"),
    "Z3_simplifier": ("Simplifier", "Z3_simplifier_"),
    "Z3_params": ("Params", "Z3_params_"),
    "Z3_param_descrs": ("ParamDescrs", "Z3_param_descrs_"),
    "Z3_stats": ("Stats", "Z3_stats_"),
    "Z3_ast_vector": ("AstVector", "Z3_ast_vector_"),
    "Z3_ast_map": ("AstMap", "Z3_ast_map_"),
    "Z3_apply_result": ("ApplyResult", "Z3_apply_result_"),
    "Z3_func_interp": ("FuncInterp", "Z3_func_interp_"),
    "Z3_func_entry": ("FuncEntry", "Z3_func_entry_"),
    "Z3_parser_context": ("ParserContext", "Z3_parser_context_"),
    "Z3_rcf_num": ("RcfNum", "Z3_rcf_"),
    "Z3_constructor": ("Constructor", "Z3_constructor_"),
    "Z3_solver_callback": ("SolverCallback", "Z3_solver_propagate_"),
}

# Hand-curated ergonomic bindings that provide exact `apn_mojo` interop, overloads,
# `CheckResult`, or idiomatic multi-out-array return values.
MANUAL_BINDINGS = {
    "Z3_mk_config": "Config.__init__",
    "Z3_set_param_value": "Config.set_param_value",
    "Z3_mk_context": "Context.__init__",
    "Z3_get_full_version": "get_full_version",
    "Z3_get_version": "get_version",
    "Z3_global_param_get": "global_param_get",
    "Z3_mk_bool_sort": "Context.bool_sort",
    "Z3_mk_int_sort": "Context.int_sort",
    "Z3_mk_real_sort": "Context.real_sort",
    "Z3_mk_string_sort": "Context.string_sort",
    "Z3_mk_bv_sort": "Context.bv_sort",
    "Z3_mk_array_sort": "Context.array_sort",
    "Z3_mk_uninterpreted_sort": "Context.uninterpreted_sort",
    "Z3_mk_string_symbol": "Context.mk_symbol",
    "Z3_mk_int_symbol": "Context.mk_int_symbol",
    "Z3_mk_func_decl": "Context.mk_func_decl",
    "Z3_mk_app": "Context.mk_app",
    "Z3_mk_true": "Context.mk_true",
    "Z3_mk_false": "Context.mk_false",
    "Z3_mk_const": "Context.mk_const",
    "Z3_mk_int64": "Context.mk_int",
    "Z3_mk_real_int64": "Context.mk_real",
    "Z3_mk_real": "Context.mk_real_frac",
    "Z3_mk_numeral": "Context.mk_numeral",
    "Z3_mk_unary_minus": "Context.mk_neg",
    "Z3_mk_add": "Context.mk_add",
    "Z3_mk_sub": "Context.mk_sub",
    "Z3_mk_mul": "Context.mk_mul",
    "Z3_mk_div": "Context.mk_div",
    "Z3_mk_mod": "Context.mk_mod",
    "Z3_mk_rem": "Context.mk_rem",
    "Z3_mk_power": "Context.mk_pow",
    "Z3_mk_int2real": "Context.mk_int2real",
    "Z3_mk_real2int": "Context.mk_real2int",
    "Z3_mk_is_int": "Context.mk_is_int",
    "Z3_mk_eq": "Context.mk_eq",
    "Z3_mk_distinct": "Context.mk_distinct",
    "Z3_mk_lt": "Context.mk_lt",
    "Z3_mk_le": "Context.mk_le",
    "Z3_mk_gt": "Context.mk_gt",
    "Z3_mk_ge": "Context.mk_ge",
    "Z3_mk_not": "Context.mk_not",
    "Z3_mk_and": "Context.mk_and",
    "Z3_mk_or": "Context.mk_or",
    "Z3_mk_xor": "Context.mk_xor",
    "Z3_mk_implies": "Context.mk_implies",
    "Z3_mk_iff": "Context.mk_iff",
    "Z3_mk_ite": "Context.mk_ite",
    "Z3_mk_bvadd": "Context.mk_bvadd",
    "Z3_mk_bvsub": "Context.mk_bvsub",
    "Z3_mk_bvmul": "Context.mk_bvmul",
    "Z3_mk_bvand": "Context.mk_bvand",
    "Z3_mk_bvor": "Context.mk_bvor",
    "Z3_mk_bvxor": "Context.mk_bvxor",
    "Z3_mk_bvnot": "Context.mk_bvnot",
    "Z3_mk_bvneg": "Context.mk_bvneg",
    "Z3_mk_bvult": "Context.mk_bvult",
    "Z3_mk_bvule": "Context.mk_bvule",
    "Z3_mk_bvslt": "Context.mk_bvslt",
    "Z3_mk_bvsle": "Context.mk_bvsle",
    "Z3_mk_concat": "Context.mk_concat",
    "Z3_mk_extract": "Context.mk_extract",
    "Z3_mk_select": "Context.mk_select",
    "Z3_mk_store": "Context.mk_store",
    "Z3_mk_forall_const": "Context.mk_forall",
    "Z3_mk_exists_const": "Context.mk_exists",
    "Z3_update_param_value": "Context.update_param",
    "Z3_mk_params": "Params.create",
    "Z3_params_set_bool": "Params.set_bool",
    "Z3_params_set_uint": "Params.set_uint",
    "Z3_params_set_double": "Params.set_double",
    "Z3_params_set_symbol": "Params.set_symbol",
    "Z3_params_to_string": "Params.to_string",
    "Z3_mk_goal": "Goal.create",
    "Z3_goal_assert": "Goal.assert_formula",
    "Z3_goal_size": "Goal.size",
    "Z3_goal_formula": "Goal.formula",
    "Z3_goal_to_string": "Goal.to_string",
    "Z3_apply_result_get_num_subgoals": "ApplyResult.num_subgoals",
    "Z3_apply_result_get_subgoal": "ApplyResult.subgoal",
    "Z3_mk_tactic": "Tactic.create",
    "Z3_tactic_and_then": "Tactic.and_then",
    "Z3_tactic_or_else": "Tactic.or_else",
    "Z3_tactic_try_for": "Tactic.try_for",
    "Z3_tactic_using_params": "Tactic.with_params",
    "Z3_tactic_apply": "Tactic.apply",
    "Z3_mk_solver_from_tactic": "Tactic.to_solver",
    "Z3_model_eval": "Model.eval",
    "Z3_model_get_num_consts": "Model.num_consts",
    "Z3_model_get_const_decl": "Model.const_decl",
    "Z3_model_to_string": "Model.to_string",
    "Z3_mk_solver": "Solver.__init__",
    "Z3_mk_solver_for_logic": "Solver.for_logic",
    "Z3_solver_set_params": "Solver.set_params",
    "Z3_solver_push": "Solver.push",
    "Z3_solver_pop": "Solver.pop",
    "Z3_solver_reset": "Solver.reset",
    "Z3_solver_assert": "Solver.assert_formula",
    "Z3_solver_assert_and_track": "Solver.assert_and_track",
    "Z3_solver_from_string": "Solver.from_string",
    "Z3_solver_to_string": "Solver.to_string",
    "Z3_solver_get_assertions": "Solver.assertions",
    "Z3_solver_check": "Solver.check",
    "Z3_solver_check_assumptions": "Solver.check_assumptions",
    "Z3_solver_get_model": "Solver.get_model",
    "Z3_solver_get_unsat_core": "Solver.get_unsat_core",
    "Z3_solver_get_reason_unknown": "Solver.reason_unknown",
    "Z3_solver_register_on_clause": "Solver.register_on_clause",
    "Z3_solver_propagate_init": "Solver.set_propagator",
    "Z3_solver_propagate_fixed": "Solver.set_propagator",
    "Z3_solver_propagate_final": "Solver.set_propagator",
    "Z3_solver_propagate_eq": "Solver.set_propagator",
    "Z3_solver_propagate_diseq": "Solver.set_propagator",
    "Z3_solver_propagate_created": "Solver.set_propagator",
    "Z3_solver_propagate_decide": "Solver.set_propagator",
    "Z3_solver_propagate_on_binding": "Solver.set_propagator",
    "Z3_mk_optimize": "Optimize.create",
    "Z3_optimize_set_params": "Optimize.set_params",
    "Z3_optimize_push": "Optimize.push",
    "Z3_optimize_pop": "Optimize.pop",
    "Z3_optimize_assert": "Optimize.assert_formula",
    "Z3_optimize_assert_soft": "Optimize.assert_soft",
    "Z3_optimize_maximize": "Optimize.maximize",
    "Z3_optimize_minimize": "Optimize.minimize",
    "Z3_optimize_check": "Optimize.check",
    "Z3_optimize_get_model": "Optimize.get_model",
    "Z3_optimize_get_lower": "Optimize.get_lower",
    "Z3_optimize_get_upper": "Optimize.get_upper",
    "Z3_optimize_to_string": "Optimize.to_string",
    "Z3_optimize_register_model_eh": "Optimize.set_on_model",
    "Z3_rcf_mk_rational": "Context.mk_rcf_rational",
    "Z3_rcf_mk_small_int": "Context.mk_rcf_int",
    "Z3_rcf_mk_pi": "Context.mk_rcf_pi",
    "Z3_rcf_mk_e": "Context.mk_rcf_e",
    "Z3_rcf_mk_infinitesimal": "Context.mk_rcf_infinitesimal",
    "Z3_rcf_mk_roots": "RcfNum.mk_roots",
    "Z3_rcf_num_to_string": "RcfNum.to_string",
    "Z3_rcf_num_to_decimal_string": "RcfNum.to_decimal",
    "Z3_rcf_get_numerator_denominator": "RcfNum.numerator_denominator",
    "Z3_rcf_interval": "RcfNum.interval",
    "Z3_mk_list_sort": "Context.mk_list_sort",
    "Z3_mk_tuple_sort": "Context.mk_tuple_sort",
    "Z3_mk_enumeration_sort": "Context.mk_enumeration_sort",
    "Z3_mk_datatype": "Context.mk_datatype",
    "Z3_mk_polymorphic_datatype": "Context.mk_polymorphic_datatype",
    "Z3_mk_datatypes": "Context.mk_datatypes",
    "Z3_query_constructor": "Context.query_constructor",
    "Z3_get_lstring": "Context.get_lstring",
    "Z3_get_string_contents": "Context.get_string_contents",
    "Z3_solver_get_levels": "Solver.get_levels",
    "Z3_get_implied_equalities": "Solver.get_implied_equalities",
}

SCALAR_PUBLIC = {
    "bool": ("Bool", "bool"),
    "int": ("Int32", "plain"),
    "signed": ("Int32", "plain"),
    "unsigned": ("UInt32", "plain"),
    "int64_t": ("Int64", "plain"),
    "uint64_t": ("UInt64", "plain"),
    "float": ("Float32", "plain"),
    "double": ("Float64", "plain"),
    "void": ("NoneType", "void"),
}


def _ident(name, idx=0):
    if not name:
        return f"arg{idx}"
    return name + "_" if name in RESERVED else name


def _lifecycle_functions(snap):
    out = {"Z3_set_error_handler": "Context.__init__"}
    for h, info in snap["handles"].items():
        if info["ownership"] == "refcounted":
            out[info["inc_ref"]] = f"{HANDLE_STRUCTS[h]}.__init__"
            out[info["dec_ref"]] = f"{HANDLE_STRUCTS[h]}.__deinit__"
        elif info["ownership"] == "explicit_del":
            out[info["del_fn"]] = f"{HANDLE_STRUCTS[h]}.__deinit__"
    return out


def _base_ptr_type(ctype):
    s = ctype.strip()
    is_ptr = s.endswith("*")
    base = re.sub(r"\bconst\b", "", s.rstrip("*")).strip()
    return base, is_ptr


def _public_value_type(ctype, c_types, enum_mojo):
    """Map a non-pointer C value type to `(mojo_type, kind)` or `None` if unsupported."""
    if ctype in ("Z3_string", "Z3_char_ptr"):
        return ("String", "string")
    if ctype in SCALAR_PUBLIC:
        return SCALAR_PUBLIC[ctype]
    if ctype in HANDLE_STRUCTS:
        return (HANDLE_STRUCTS[ctype], "handle")
    if ctype in enum_mojo:
        return (enum_mojo[ctype], "enum")
    return None


def _plan_auto_method(name, fn, snap, enum_mojo):
    """Attempt to plan an auto-generated public Mojo method/function for `name`.

    Returns a dict describing `(owner, method_name, kind, ...)` or `None` if unsupported.
    """
    c_types = snap["c_types"]
    params = fn["params"]
    ret_c = fn["returns"]
    ret_info = _public_value_type(ret_c, c_types, enum_mojo)
    if ret_info is None:
        return None

    # Determine receiver struct & method name.
    has_ctx = len(params) >= 1 and params[0]["type"] == "Z3_context"
    if not has_ctx:
        if len(params) >= 1 and params[0]["type"] == "Z3_config":
            owner = "Config"
            method_name = _ident(name.removeprefix("Z3_"))
            skip_indices = {0}
        else:
            owner = "__global__"
            method_name = _ident(name.removeprefix("Z3_"))
            skip_indices = set()
    else:
        owner = "Context"
        method_name = _ident(name.removeprefix("Z3_"))
        skip_indices = {0}
        if len(params) >= 2 and params[1]["type"] in RECEIVER_STEMS:
            struct_name, prefix = RECEIVER_STEMS[params[1]["type"]]
            if name.startswith(prefix):
                owner = struct_name
                method_name = _ident(name.removeprefix(prefix))
                skip_indices = {0, 1}

    # Check parameter directions.
    pdirs = [p.get("dir", "in") for p in params]
    if any(d in ("fnptr", "out_array", "inout_array") for d in pdirs):
        return None

    # Pattern 1: pure `in` + `in_array` (collapsing length params into Mojo `List[T]`).
    out_indices = [i for i, d in enumerate(pdirs) if d == "out"]
    if out_indices:
        # Support Pattern A: `bool` return + 1 or 2 scalar/handle/string `_out` params -> Optional[T] / Optional[Tuple[T1, T2]]
        if ret_c != "bool" or len(out_indices) > 2:
            return None
        out_specs = []
        for oi in out_indices:
            ot = params[oi]["type"]
            if ot == "Z3_string_ptr":
                out_specs.append((oi, "String", "string_out", "CChars"))
            else:
                base, is_ptr = _base_ptr_type(ot)
                if not is_ptr:
                    return None
                vinfo = _public_value_type(base, c_types, enum_mojo)
                if vinfo is None or vinfo[1] == "void":
                    return None
                if vinfo[1] == "bool":
                    out_specs.append((oi, "Bool", "bool_out", "UInt8"))
                elif vinfo[1] == "plain":
                    out_specs.append((oi, vinfo[0], "scalar_out", vinfo[0]))
                elif vinfo[1] == "handle":
                    out_specs.append((oi, vinfo[0], "handle_out", base))
                else:
                    return None
        # Remaining non-out, non-skipped params must be plain `in` values.
        in_specs = []
        for i, p in enumerate(params):
            if i in skip_indices or i in out_indices:
                continue
            if p.get("dir", "in") != "in":
                return None
            vinfo = _public_value_type(p["type"], c_types, enum_mojo)
            if vinfo is None:
                return None
            in_specs.append((i, _ident(p["name"], i), vinfo[0], vinfo[1], p["type"]))
        return {
            "owner": owner,
            "method": method_name,
            "pattern": "bool_out",
            "has_ctx": has_ctx,
            "skip_indices": sorted(skip_indices),
            "in_specs": in_specs,
            "out_specs": out_specs,
            "ret_info": ret_info,
        }

    # Map `in_array` parameters to their length parameter index.
    len_to_arrays = {}
    arr_elem_specs = {}
    for i, p in enumerate(params):
        if p.get("dir") == "in_array":
            lidx = p.get("len_idx")
            if lidx is None or lidx >= len(params) or params[lidx]["type"] != "unsigned":
                return None
            base, is_ptr = _base_ptr_type(p["type"])
            if not is_ptr:
                return None
            einfo = _public_value_type(base, c_types, enum_mojo)
            if einfo is None or einfo[1] in ("void", "string"):
                return None
            len_to_arrays.setdefault(lidx, []).append(i)
            arr_elem_specs[i] = (base, einfo[0], einfo[1])

    # Build public parameter list (skipping receiver & auto-derived array length params).
    pub_params = []
    for i, p in enumerate(params):
        if i in skip_indices or i in len_to_arrays:
            continue
        pname = _ident(p["name"], i)
        if i in arr_elem_specs:
            base, mtype, ekind = arr_elem_specs[i]
            pub_params.append((i, pname, f"List[{mtype}]", "in_array", (base, mtype, ekind)))
        else:
            vinfo = _public_value_type(p["type"], c_types, enum_mojo)
            if vinfo is None:
                return None
            pub_params.append((i, pname, vinfo[0], vinfo[1], p["type"]))

    return {
        "owner": owner,
        "method": method_name,
        "pattern": "direct",
        "has_ctx": has_ctx,
        "skip_indices": sorted(skip_indices),
        "len_to_arrays": len_to_arrays,
        "pub_params": pub_params,
        "ret_info": ret_info,
    }


def classify_public(snap, ov):
    """Classify all 817 C functions for public API coverage & completeness checking."""
    lifecycle = _lifecycle_functions(snap)
    excluded = ov.get("public_exclude", {})
    enum_mojo = {c_enum: info["mojo_name"] for c_enum, info in snap["enums"].items()}

    # Reserve manual method names per owner so auto-generated methods never collide.
    used_names = {}
    for fn_name, target in MANUAL_BINDINGS.items():
        if "." in target:
            o, m = target.split(".", 1)
            used_names.setdefault(o, set()).add(m)
        else:
            used_names.setdefault("__global__", set()).add(target)

    # Extra manual convenience methods that don't have a 1-to-1 C name.
    for o, extras in [
        ("Context", {"version", "mk_bool", "mk_bool_const", "mk_int_const", "mk_real_const", "mk_bv_const", "mk_integer", "mk_bv", "from_config"}),
        ("Symbol", {"kind", "to_string"}),
        ("Sort", {"kind", "to_string"}),
        ("FuncDecl", {"name", "arity", "range"}),
        ("Ast", {"hash_code", "kind", "sort", "simplify", "to_string", "is_numeral", "is_algebraic_number", "as_bool", "as_integer", "as_rational"}),
        ("Model", {"get_bool", "get_integer", "get_rational"}),
        ("Solver", {"set_param_uint", "set_param_bool", "set_timeout_ms", "set_rlimit", "set_seed", "set_unsat_core"}),
        ("Optimize", {"set_timeout_ms"}),
        ("RcfNum", {"to_string", "to_decimal"}),
    ]:
        used_names.setdefault(o, set()).update(extras)

    result = {}
    plans = {}
    for name, fn in snap["c_functions"].items():
        if name in lifecycle:
            result[name] = {"status": "lifecycle", "target": lifecycle[name]}
            continue
        if name in excluded:
            result[name] = {"status": "excluded", "reason": excluded[name]}
            continue
        if name in MANUAL_BINDINGS:
            result[name] = {"status": "manual", "target": MANUAL_BINDINGS[name]}
            continue
        plan = _plan_auto_method(name, fn, snap, enum_mojo)
        if plan is None:
            result[name] = {"status": "unresolved", "reason": "signature pattern not handled by gen_api"}
            continue
        owner = plan["owner"]
        mname = plan["method"]
        if mname in used_names.setdefault(owner, set()):
            mname = _ident(name.removeprefix("Z3_"))
            if mname in used_names[owner]:
                mname = name
            plan["method"] = mname
        used_names[owner].add(mname)
        target = mname if owner == "__global__" else f"{owner}.{mname}"
        result[name] = {"status": "auto", "target": target}
        plans[name] = plan

    return result, plans


def _escape_mojo_doc(text: str) -> str:
    """Escape text for safe embedding inside a Mojo triple-quoted docstring."""
    text = text.replace("\\", "\\\\")
    text = text.replace('"""', '\\"\\"\\"')
    return text


def _format_mojo_docstring(fn_name: str, fn: dict, body_ind: str) -> str:
    """Format a Mojo docstring from structured Doxygen metadata in `fn.get('doc')`."""
    doc = fn.get("doc") or {}
    summary = " ".join(str(doc.get("summary") or "").split())
    if summary and summary[0].islower():
        summary = summary[0].upper() + summary[1:]
    if not summary:
        lead = f"Safe wrapper for `{fn_name}`."
    elif summary.endswith("."):
        lead = f"{summary} Wraps `{fn_name}`."
    else:
        lead = f"{summary} (Z3 C API: `{fn_name}`)."

    pre_raw = doc.get("pre")
    if isinstance(pre_raw, str):
        pre_items = [" ".join(pre_raw.split())] if pre_raw.strip() else []
    elif isinstance(pre_raw, list):
        pre_items = [" ".join(str(p).split()) for p in pre_raw if str(p).strip()]
    else:
        pre_items = []

    # Upstream summaries can contain several paragraphs' worth of detail.
    # Preserve every sentence, keeping the first one visible in editor tooltips.
    escaped_lead = _escape_mojo_doc(lead)
    details = ""
    if len(escaped_lead) > 160:
        first, sep, rest = escaped_lead.partition(". ")
        if sep and len(first) < 160:
            escaped_lead, details = first + ".", rest
        else:
            escaped_lead, details = f"Call `{fn_name}`.", escaped_lead
    if not pre_items and not details:
        if escaped_lead.endswith('"'):
            escaped_lead += " "
        return f'{body_ind}"""{escaped_lead}"""'

    doc_lines = [f'{body_ind}"""{escaped_lead}', ""]
    if details:
        doc_lines.append(f"{body_ind}{details}")
        if pre_items:
            doc_lines.append("")
    if len(pre_items) == 1:
        doc_lines.append(f"{body_ind}Precondition: {_escape_mojo_doc(pre_items[0])}")
    elif pre_items:
        doc_lines.append(f"{body_ind}Preconditions:")
        for item in pre_items:
            doc_lines.append(f"{body_ind}- {_escape_mojo_doc(item)}")
    doc_lines.append(f'{body_ind}"""')
    return "\n".join(doc_lines)


def _emit_auto_method(fn_name, fn, plan, snap):
    """Emit one Mojo method or top-level function from `plan`."""
    owner = plan["owner"]
    method = plan["method"]
    is_global = owner == "__global__"
    indent = "" if is_global else "    "
    body_ind = indent + "    "
    ret_t, ret_kind = plan["ret_info"]
    ret_c = fn["returns"]
    params = fn["params"]
    handles = snap["handles"]

    if is_global:
        ctx_expr = None
        api_expr = "c_api()[]"
        owner_expr = None
    elif owner == "Config":
        ctx_expr = None
        api_expr = "self._api[]"
        owner_expr = None
    elif owner == "Context":
        ctx_expr = "self._owner[].ctx"
        api_expr = "self._owner[].api[]"
        owner_expr = "self._owner"
    else:
        ctx_expr = "self._owner[].ctx"
        api_expr = "self._owner[].api[]"
        owner_expr = "self._owner"

    # Deduplicate parameter names
    if plan["pattern"] == "bool_out":
        in_specs = plan["in_specs"]
        out_specs = plan["out_specs"]
        seen_p = set()
        sig_parts = [] if is_global else ["self"]
        in_name_map = {}
        for idx, pname, mtype, vkind, ctype in in_specs:
            while pname in seen_p:
                pname += "_"
            seen_p.add(pname)
            in_name_map[idx] = (pname, mtype, vkind, ctype)
            sig_parts.append(f"{pname}: {mtype}")
        if len(out_specs) == 1:
            ret_sig = f"Optional[{out_specs[0][1]}]"
        else:
            ret_sig = f"Optional[Tuple[{', '.join(o[1] for o in out_specs)}]]"

        lines = [
            f"{indent}def {method}({', '.join(sig_parts)}) raises -> {ret_sig}:",
            _format_mojo_docstring(fn_name, fn, body_ind),
        ]
        # Declare string buffers and out locals
        str_bufs = {}
        for idx, (pname, mtype, vkind, _) in in_name_map.items():
            if vkind == "string":
                bvar = f"_sb_{idx}"
                str_bufs[idx] = bvar
                lines.append(f"{body_ind}var {bvar} = c_bytes({pname})")
        out_vars = {}
        for oi, mtype, okind, raw_t in out_specs:
            ovar = f"_out_{oi}"
            out_vars[oi] = (ovar, mtype, okind, raw_t)
            if okind == "string_out":
                lines.append(f"{body_ind}var {ovar}: CChars = null[Int8]()")
            elif okind == "bool_out":
                lines.append(f"{body_ind}var {ovar}: UInt8 = 0")
            elif okind == "scalar_out":
                lines.append(f"{body_ind}var {ovar}: {raw_t} = 0")
            elif okind == "handle_out":
                lines.append(f"{body_ind}var {ovar} = {raw_t}(null[NoneType]())")

        call_args = []
        for i in range(len(params)):
            if i == 0 and plan["has_ctx"]:
                call_args.append(ctx_expr)
            elif i in plan["skip_indices"]:
                call_args.append("self._raw")
            elif i in out_vars:
                call_args.append(f"Pointer(to={out_vars[i][0]})")
            else:
                pname, _, vkind, _ = in_name_map[i]
                if vkind == "string":
                    call_args.append(f"{str_bufs[i]}.unsafe_ptr()")
                elif vkind == "handle":
                    call_args.append(f"{pname}._raw")
                else:
                    call_args.append(pname)
        lines.append(f"{body_ind}var _ok = {api_expr}.{fn_name}({', '.join(call_args)})")
        lines.append(f"{body_ind}if not _ok:")
        lines.append(f"{body_ind}    return None")
        wrapped = []
        for oi, _, okind, _ in out_specs:
            ovar, mtype, _, _ = out_vars[oi]
            if okind == "string_out":
                wrapped.append(f"to_string({ovar})")
            elif okind == "bool_out":
                wrapped.append(f"({ovar} != 0)")
            elif okind == "scalar_out":
                wrapped.append(ovar)
            elif okind == "handle_out":
                wrapped.append(f"{mtype}({owner_expr}, {ovar})")
        if len(wrapped) == 1:
            lines.append(f"{body_ind}return {wrapped[0]}")
        else:
            lines.append(f"{body_ind}return ({', '.join(wrapped)})")
        return "\n".join(lines)

    # Pattern 2: direct (`in` + `in_array`)
    seen_p = set()
    sig_parts = [] if is_global else ["self"]
    param_map = {}
    for idx, pname, mtype, pkind, extra in plan["pub_params"]:
        while pname in seen_p:
            pname += "_"
        seen_p.add(pname)
        param_map[idx] = (pname, mtype, pkind, extra)
        sig_parts.append(f"{pname}: {mtype}")

    ret_ann = "" if ret_kind == "void" else f" -> {ret_t}"
    lines = [
        f"{indent}def {method}({', '.join(sig_parts)}) raises{ret_ann}:",
        _format_mojo_docstring(fn_name, fn, body_ind),
    ]

    # Length consistency checks for shared array lengths
    for lidx, aidxs in plan["len_to_arrays"].items():
        first_p = param_map[aidxs[0]][0]
        for other_i in aidxs[1:]:
            other_p = param_map[other_i][0]
            lines.append(f"{body_ind}if len({other_p}) != len({first_p}):")
            lines.append(f'{body_ind}    raise Error("z3_mojo: mismatched array lengths in {fn_name}")')

    # Prepare string buffers and raw arrays
    str_bufs = {}
    arr_bufs = {}
    for idx, (pname, _, pkind, extra) in param_map.items():
        if pkind == "string":
            bvar = f"_sb_{idx}"
            str_bufs[idx] = bvar
            lines.append(f"{body_ind}var {bvar} = c_bytes({pname})")
        elif pkind == "in_array":
            base, mtype, ekind = extra
            avar = f"_arr_{idx}"
            arr_bufs[idx] = avar
            if ekind == "handle":
                lines.append(f"{body_ind}var {avar} = List[{base}](capacity=len({pname}))")
                lines.append(f"{body_ind}for _i in range(len({pname})):")
                lines.append(f"{body_ind}    {avar}.append({pname}[_i]._raw)")
            elif ekind == "bool":
                lines.append(f"{body_ind}var {avar} = List[UInt8](capacity=len({pname}))")
                lines.append(f"{body_ind}for _i in range(len({pname})):")
                lines.append(f"{body_ind}    {avar}.append(UInt8(1) if {pname}[_i] else UInt8(0))")
            elif ekind == "enum":
                lines.append(f"{body_ind}var {avar} = List[Int32](capacity=len({pname}))")
                lines.append(f"{body_ind}for _i in range(len({pname})):")
                lines.append(f"{body_ind}    {avar}.append({pname}[_i].value)")
            else:
                # Copy into a local mutable buffer when C declares non-const T* (e.g. unsigned args[]).
                if "const" not in params[idx]["type"]:
                    lines.append(f"{body_ind}var {avar} = {pname}.copy()")
                else:
                    arr_bufs[idx] = pname

    # If a method takes a destination `Context` (e.g. `Z3_*_translate`), returned handles
    # belong to that target Context's owner rather than `self._owner`!
    ret_owner_expr = owner_expr
    for idx, (pname, mtype, pkind, _) in param_map.items():
        if pkind == "handle" and mtype == "Context":
            ret_owner_expr = f"{pname}._owner"

    call_args = []
    for i in range(len(params)):
        if i == 0 and plan["has_ctx"]:
            call_args.append(ctx_expr)
        elif i in plan["skip_indices"]:
            call_args.append("self._raw")
        elif i in plan["len_to_arrays"]:
            first_p = param_map[plan["len_to_arrays"][i][0]][0]
            call_args.append(f"to_c_uint32(len({first_p}))")
        else:
            pname, mtype, pkind, _ = param_map[i]
            if pkind == "string":
                call_args.append(f"{str_bufs[i]}.unsafe_ptr()")
            elif pkind == "handle":
                if mtype == "Context":
                    call_args.append(f"{pname}._owner[].ctx")
                else:
                    call_args.append(f"{pname}._raw")
            elif pkind == "in_array":
                call_args.append(f"{arr_bufs[i]}.unsafe_ptr()")
            else:
                call_args.append(pname)

    call_expr = f"{api_expr}.{fn_name}({', '.join(call_args)})"
    if ret_kind == "void":
        lines.append(f"{body_ind}{call_expr}")
    elif ret_kind == "string":
        lines.append(f"{body_ind}return to_string({call_expr})")
    elif ret_kind == "handle":
        if ret_c == "Z3_config":
            lines.append(f"{body_ind}return Config(c_api(), {call_expr})")
        elif ret_c == "Z3_context":
            lines.append(f"{body_ind}var _ctx = {call_expr}")
            lines.append(f"{body_ind}c_api()[].Z3_set_error_handler(_ctx, null[NoneType]())")
            lines.append(f"{body_ind}return Context(ArcPointer(_ContextOwner(c_api(), _ctx)))")
        else:
            lines.append(f"{body_ind}return {ret_t}({ret_owner_expr}, {call_expr})")
    else:
        lines.append(f"{body_ind}return {call_expr}")
    return "\n".join(lines)


def _emit_rc_struct(struct_name, c_handle, snap, doc, extra_body, copyable=False, extra_traits="", has_callbacks=False):
    info = snap["handles"][c_handle]
    ownership = info["ownership"]
    if ownership == "refcounted":
        inc_fn, dec_fn = info["inc_ref"], info["dec_ref"]
        traits = "Copyable, Movable" if copyable else "Movable"
        if extra_traits:
            traits = f"{traits}, {extra_traits}"
        cb_field = "\n    var _callbacks: ArcPointer[_CallbackRegistry]" if has_callbacks else ""
        cb_init = "\n        self._callbacks = ArcPointer(_CallbackRegistry())" if has_callbacks else ""
        copy_block = (
            f'''
    def __init__(out self, *, copy: Self):
        """Copy-construct a `{struct_name}` handle, incrementing its Z3 reference count."""
        self._owner = copy._owner
        self._raw = copy._raw
        if not self._raw.is_null():
            try:
                self._owner[].api[].{inc_fn}(self._owner[].ctx, self._raw)
            except:
                pass
'''
            if copyable
            else ""
        )
        hdr = f'''
struct {struct_name}({traits}):
    """{doc}"""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: {c_handle}{cb_field}

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: {c_handle}) raises:
        """Wrap a raw `{c_handle}` handle owned by `owner` and increment its reference count."""
        self._owner = owner
        self._raw = raw{cb_init}
        if not self._raw.is_null():
            self._owner[].api[].{inc_fn}(self._owner[].ctx, self._raw)
{copy_block}
    def __deinit__(deinit self):
        """Decrement the Z3 reference count and release this `{struct_name}` handle."""
        if not self._raw.is_null():
            self._owner[].api[].{dec_fn}(self._owner[].ctx, self._raw)

    def is_null(self) -> Bool:
        """Return `True` if this `{struct_name}` wraps a null Z3 pointer."""
        return self._raw.is_null()
'''
    elif ownership == "explicit_del":
        del_fn = info["del_fn"]
        hdr = f'''
struct {struct_name}(Movable):
    """{doc}"""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: {c_handle}

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: {c_handle}):
        """Wrap an explicitly deleted `{c_handle}` handle owned by `owner`."""
        self._owner = owner
        self._raw = raw

    def __deinit__(deinit self):
        """Delete the underlying Z3 `{c_handle}` handle."""
        if not self._raw.is_null():
            self._owner[].api[].{del_fn}(self._owner[].ctx, self._raw)

    def is_null(self) -> Bool:
        """Return `True` if this `{struct_name}` wraps a null Z3 pointer."""
        return self._raw.is_null()
'''
    else:
        raise RuntimeError(f"unexpected ownership {ownership} for {c_handle}")
    return hdr + ("\n" + extra_body if extra_body else "")


def emit_api(snap, ov):
    version = snap["z3"]["version"]
    bindings, plans = classify_public(snap, ov)
    unresolved = [n for n, b in bindings.items() if b["status"] == "unresolved"]
    if unresolved:
        raise RuntimeError(f"unresolved Z3 C API functions in gen_api: {', '.join(unresolved)}")

    # Group auto-generated methods by owner.
    auto_by_owner = {}
    for fn_name, plan in plans.items():
        auto_by_owner.setdefault(plan["owner"], []).append(
            _emit_auto_method(fn_name, snap["c_functions"][fn_name], plan, snap)
        )

    def auto_block(owner):
        items = auto_by_owner.get(owner, [])
        return "\n\n".join(items)

    raw_handles = ", ".join(sorted(HANDLE_STRUCTS.keys()))
    enum_imports = ", ".join(sorted(info["mojo_name"] for info in snap["enums"].values()))

    # Build structs that only have auto-generated methods + minimal create/helpers
    extra_structs = []
    for c_h, sname, doc in [
        ("Z3_constructor", "Constructor", "RAII Z3 datatype constructor descriptor."),
        ("Z3_constructor_list", "ConstructorList", "RAII Z3 datatype constructor list."),
        ("Z3_param_descrs", "ParamDescrs", "RAII Z3 parameter description metadata."),
        ("Z3_parser_context", "ParserContext", "RAII Z3 incremental SMT-LIB2 parser context."),
        ("Z3_simplifier", "Simplifier", "RAII Z3 goal simplifier pipeline."),
        ("Z3_ast_map", "AstMap", "RAII Z3 AST-to-AST hash map."),
        ("Z3_func_entry", "FuncEntry", "RAII Z3 function interpretation entry."),
    ]:
        extra_structs.append(_emit_rc_struct(sname, c_h, snap, doc, auto_block(sname)))

    extra_structs.append(_emit_rc_struct(
        "Stats", "Z3_stats", snap,
        "RAII Z3 solver/optimizer statistics snapshot.",
        f'''    def entries(self) raises -> List[Tuple[String, String]]:
        """Return all `(key, value_string)` pairs in this statistics snapshot."""
        var n = Int(self.size())
        var out = List[Tuple[String, String]](capacity=n)
        for i in range(n):
            var idx = UInt32(i)
            var k = self.get_key(idx)
            var v: String
            if self.is_uint(idx):
                v = String(self.get_uint_value(idx))
            elif self.is_double(idx):
                v = String(self.get_double_value(idx))
            else:
                v = ""
            out.append((k, v))
        return out^

    def get_uint(self, key: String) raises -> Optional[UInt32]:
        """Look up an unsigned integer statistic by `key`."""
        var n = Int(self.size())
        for i in range(n):
            var idx = UInt32(i)
            if self.get_key(idx) == key and self.is_uint(idx):
                return self.get_uint_value(idx)
        return None

    def get_double(self, key: String) raises -> Optional[Float64]:
        """Look up a floating-point statistic by `key`."""
        var n = Int(self.size())
        for i in range(n):
            var idx = UInt32(i)
            if self.get_key(idx) == key and self.is_double(idx):
                return self.get_double_value(idx)
        return None

{auto_block("Stats")}''',
    ))

    extra_structs.append(_emit_rc_struct(
        "FuncInterp", "Z3_func_interp", snap,
        "RAII Z3 model function interpretation.",
        f'''    def else_value(self) raises -> Ast:
        """Return the default (`else`) value of this function interpretation."""
        return self.get_else()

    def entries(self) raises -> List[Tuple[List[Ast], Ast]]:
        """Return all finite table rows as `(args, value)` pairs."""
        var n = Int(self.get_num_entries())
        var out = List[Tuple[List[Ast], Ast]](capacity=n)
        for i in range(n):
            var e = self.get_entry(UInt32(i))
            var arity = Int(e.get_num_args())
            var args = List[Ast](capacity=arity)
            for j in range(arity):
                args.append(e.get_arg(UInt32(j)))
            out.append((args^, e.get_value()))
        return out^

{auto_block("FuncInterp")}''',
    ))

    extra_structs.append(_emit_rc_struct(
        "Fixedpoint", "Z3_fixedpoint", snap,
        "RAII Z3 fixedpoint / Horn / Spacer solver.",
        f'''    def __init__(out self, ctx: Context) raises:
        """Create a new Z3 Fixedpoint / Horn / Spacer solver."""
        self._owner = ctx._owner
        self._raw = self._owner[].api[].Z3_mk_fixedpoint(self._owner[].ctx)
        if not self._raw.is_null():
            self._owner[].api[].Z3_fixedpoint_inc_ref(self._owner[].ctx, self._raw)

    @staticmethod
    def create(ctx: Context) raises -> Fixedpoint:
        """Create a new Z3 Fixedpoint / Horn / Spacer solver."""
        return Fixedpoint(ctx)

    def add_rule(self, rule: Ast, name: String) raises:
        """Add a Horn rule with string label `name`."""
        var sym = Context(self._owner).mk_symbol(name)
        self._owner[].api[].Z3_fixedpoint_add_rule(self._owner[].ctx, self._raw, rule._raw, sym._raw)

    def rule(self, rule: Ast, name: String = "") raises:
        """Python Z3 alias for `add_rule(rule, name)`."""
        self.add_rule(rule, name)

    def fact(self, fact: Ast) raises:
        """Add a ground or universally quantified fact rule."""
        self.add_rule(fact, "")

    def add(self, *axioms: Ast) raises:
        """Assert one or more background axioms into this fixedpoint engine."""
        for i in range(len(axioms)):
            self.assert_(axioms[i])

    def add(self, axioms: List[Ast]) raises:
        """Assert a list of background axioms into this fixedpoint engine."""
        for i in range(len(axioms)):
            self.assert_(axioms[i])

    def append(self, *axioms: Ast) raises:
        """Alias for `add(*axioms)` asserting background axioms into this fixedpoint engine."""
        for i in range(len(axioms)):
            self.assert_(axioms[i])

    def insert(self, *axioms: Ast) raises:
        """Alias for `add(*axioms)` asserting background axioms into this fixedpoint engine."""
        for i in range(len(axioms)):
            self.assert_(axioms[i])

    def assert_exprs(self, *axioms: Ast) raises:
        """Python Z3 alias for `add(*axioms)` asserting background axioms into this fixedpoint engine."""
        for i in range(len(axioms)):
            self.assert_(axioms[i])

    def parse_string(self, smt2: String) raises -> List[Ast]:
        """Parse Datalog / Horn SMT-LIB2 rules from a string and return queries."""
        return self.from_string(smt2).to_list()

    def parse_file(self, path: String) raises -> List[Ast]:
        """Parse Datalog / Horn SMT-LIB2 rules from a file and return queries."""
        return self.from_file(path).to_list()

    def assertions(self) raises -> List[Ast]:
        """Return all asserted formulas in this fixedpoint engine."""
        return self.get_assertions().to_list()

    def reason_unknown(self) raises -> String:
        """Return the reason the last query returned `unknown`."""
        return self.get_reason_unknown()

    def help(self) raises -> String:
        """Return Z3 parameter help text for Fixedpoint."""
        return self.get_help()

    def param_descrs(self) raises -> ParamDescrs:
        """Return parameter descriptions for Fixedpoint."""
        return self.get_param_descrs()

    def sexpr(self) raises -> String:
        """Return the SMT-LIB2 string representation of this fixedpoint engine."""
        return self.to_string(List[Ast]())

    def set(self, key: String, val: Bool) raises:
        """Set a Boolean parameter on this fixedpoint engine."""
        var p = Params.create(Context(self._owner))
        p.set_bool(key, val)
        self.set_params(p)

    def set(self, key: String, val: Int) raises:
        """Set an unsigned-integer parameter on this fixedpoint engine."""
        var p = Params.create(Context(self._owner))
        p.set_uint(key, val)
        self.set_params(p)

    def set(self, key: String, val: Float64) raises:
        """Set a floating-point parameter on this fixedpoint engine."""
        var p = Params.create(Context(self._owner))
        p.set_double(key, val)
        self.set_params(p)

    def set(self, key: String, val: String) raises:
        """Set a symbol parameter on this fixedpoint engine."""
        var p = Params.create(Context(self._owner))
        p.set_symbol(key, val)
        self.set_params(p)

    def query_check(self, query: Ast) raises -> CheckResult:
        """Run `Z3_fixedpoint_query` and return a `CheckResult` (`sat`/`unsat`/`unknown`)."""
        return _lbool_to_check(self.query(query))

    def statistics(self) raises -> Stats:
        """Return solver statistics for this fixedpoint engine."""
        return self.get_statistics()

{auto_block("Fixedpoint")}''',
    ))

    extra_structs.append(_emit_rc_struct(
        "AstVector", "Z3_ast_vector", snap,
        "RAII Z3 AST vector container.",
        f'''    def to_list(self) raises -> List[Ast]:
        """Copy every AST in this vector into a Mojo `List[Ast]`, pinning each AST to the context."""
        var n = Int(self._owner[].api[].Z3_ast_vector_size(self._owner[].ctx, self._raw))
        var out = List[Ast](capacity=n)
        for i in range(n):
            var raw = self._owner[].api[].Z3_ast_vector_get(self._owner[].ctx, self._raw, to_c_uint32(i))
            if not raw.is_null():
                self._owner[].api[].Z3_inc_ref(self._owner[].ctx, raw)
            out.append(Ast(self._owner, raw))
        return out^

{auto_block("AstVector")}''',
    ))

    extra_structs.append(_emit_rc_struct(
        "Probe", "Z3_probe", snap,
        "RAII Z3 goal probe predicate/metric with comparison and Boolean operators.",
        f'''    def __init__(out self, name: String, ctx: Context) raises:
        """Create a named Z3 goal probe (e.g. `Probe("num-consts", ctx)`)."""
        self._owner = ctx._owner
        var nb = c_bytes(name)
        self._raw = self._owner[].api[].Z3_mk_probe(self._owner[].ctx, nb.unsafe_ptr())
        if not self._raw.is_null():
            self._owner[].api[].Z3_probe_inc_ref(self._owner[].ctx, self._raw)

    @staticmethod
    def create(ctx: Context, name: String) raises -> Probe:
        """Create a named Z3 goal probe (e.g. `'num-consts'`, `'is-qfnra'`)."""
        return Probe(name, ctx)

    @staticmethod
    def const(ctx: Context, val: Float64) raises -> Probe:
        """Create a constant numeric probe."""
        return Probe(ctx._owner, ctx._owner[].api[].Z3_probe_const(ctx._owner[].ctx, val))

    def ctx(self) -> Context:
        """Return a `Context` handle referencing this probe's owning Z3 context."""
        return Context(self._owner)

    def __lt__(self, other: Probe) raises -> Probe:
        """Return a probe testing `self < other`."""
        return self.lt(other)

    def __lt__(self, val: Float64) raises -> Probe:
        """Return a probe testing `self < val`."""
        return self.lt(Probe.const(self.ctx(), val))

    def __lt__(self, val: Int) raises -> Probe:
        """Return a probe testing `self < val`."""
        return self.lt(Probe.const(self.ctx(), Float64(val)))

    def __le__(self, other: Probe) raises -> Probe:
        """Return a probe testing `self <= other`."""
        return self.le(other)

    def __le__(self, val: Float64) raises -> Probe:
        """Return a probe testing `self <= val`."""
        return self.le(Probe.const(self.ctx(), val))

    def __le__(self, val: Int) raises -> Probe:
        """Return a probe testing `self <= val`."""
        return self.le(Probe.const(self.ctx(), Float64(val)))

    def __gt__(self, other: Probe) raises -> Probe:
        """Return a probe testing `self > other`."""
        return self.gt(other)

    def __gt__(self, val: Float64) raises -> Probe:
        """Return a probe testing `self > val`."""
        return self.gt(Probe.const(self.ctx(), val))

    def __gt__(self, val: Int) raises -> Probe:
        """Return a probe testing `self > val`."""
        return self.gt(Probe.const(self.ctx(), Float64(val)))

    def __ge__(self, other: Probe) raises -> Probe:
        """Return a probe testing `self >= other`."""
        return self.ge(other)

    def __ge__(self, val: Float64) raises -> Probe:
        """Return a probe testing `self >= val`."""
        return self.ge(Probe.const(self.ctx(), val))

    def __ge__(self, val: Int) raises -> Probe:
        """Return a probe testing `self >= val`."""
        return self.ge(Probe.const(self.ctx(), Float64(val)))

    def eq(self, val: Float64) raises -> Probe:
        """Return a probe testing `self == val`."""
        return self.eq(Probe.const(self.ctx(), val))

    def eq(self, val: Int) raises -> Probe:
        """Return a probe testing `self == val`."""
        return self.eq(Probe.const(self.ctx(), Float64(val)))

    def __and__(self, other: Probe) raises -> Probe:
        """Return the logical conjunction of two probes (`Z3_probe_and`)."""
        return self.and_(other)

    def __or__(self, other: Probe) raises -> Probe:
        """Return the logical disjunction of two probes (`Z3_probe_or`)."""
        return self.or_(other)

    def __invert__(self) raises -> Probe:
        """Return the logical negation of this probe (`Z3_probe_not`)."""
        return self.not_()

{auto_block("Probe")}''',
        copyable=True,
    ))

    params_struct = _emit_rc_struct(
        "Params", "Z3_params", snap,
        "RAII Z3 parameter set for configuring solvers, tactics, and optimizers.",
        f'''    def __init__(out self, ctx: Context) raises:
        """Create a new parameter set."""
        self._owner = ctx._owner
        self._raw = self._owner[].api[].Z3_mk_params(self._owner[].ctx)
        if not self._raw.is_null():
            self._owner[].api[].Z3_params_inc_ref(self._owner[].ctx, self._raw)

    @staticmethod
    def create(ctx: Context) raises -> Params:
        """Create a new empty `Params` set in `ctx` (`Z3_mk_params`)."""
        return Params(ctx)

    def set_bool(self, key: String, val: Bool) raises:
        """Set Boolean parameter `key` to `val` (`Z3_params_set_bool`)."""
        var kb = c_bytes(key)
        var sym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, kb.unsafe_ptr())
        self._owner[].api[].Z3_params_set_bool(self._owner[].ctx, self._raw, sym, val)

    def set_uint(self, key: String, val: Int) raises:
        """Set unsigned-integer parameter `key` to `val` (`Z3_params_set_uint`)."""
        var kb = c_bytes(key)
        var sym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, kb.unsafe_ptr())
        self._owner[].api[].Z3_params_set_uint(self._owner[].ctx, self._raw, sym, to_c_uint32(val))

    def set_double(self, key: String, val: Float64) raises:
        """Set floating-point parameter `key` to `val` (`Z3_params_set_double`)."""
        var kb = c_bytes(key)
        var sym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, kb.unsafe_ptr())
        self._owner[].api[].Z3_params_set_double(self._owner[].ctx, self._raw, sym, val)

    def set_symbol(self, key: String, val: String) raises:
        """Set symbol parameter `key` to `val` (`Z3_params_set_symbol`)."""
        var kb = c_bytes(key)
        var vb = c_bytes(val)
        var ksym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, kb.unsafe_ptr())
        var vsym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, vb.unsafe_ptr())
        self._owner[].api[].Z3_params_set_symbol(self._owner[].ctx, self._raw, ksym, vsym)

    def to_string(self) raises -> String:
        """Format this parameter set as a string (`Z3_params_to_string`)."""
        return to_string(self._owner[].api[].Z3_params_to_string(self._owner[].ctx, self._raw))

{auto_block("Params")}''',
    )

    goal_struct = _emit_rc_struct(
        "Goal", "Z3_goal", snap,
        "RAII Z3 goal for applying tactics and simplifiers.",
        f'''    def __init__(out self, ctx: Context, models: Bool = True, unsat_cores: Bool = False, proofs: Bool = False) raises:
        """Create a new Z3 Goal."""
        self._owner = ctx._owner
        self._raw = self._owner[].api[].Z3_mk_goal(self._owner[].ctx, models, unsat_cores, proofs)
        if not self._raw.is_null():
            self._owner[].api[].Z3_goal_inc_ref(self._owner[].ctx, self._raw)

    @staticmethod
    def create(ctx: Context, models: Bool = True, unsat_cores: Bool = False, proofs: Bool = False) raises -> Goal:
        """Create a new `Goal` in `ctx` with optional model, unsat-core, and proof tracking (`Z3_mk_goal`)."""
        return Goal(ctx, models, unsat_cores, proofs)

    def assert_formula(self, formula: Ast) raises:
        """Assert a Boolean `formula` into this goal (`Z3_goal_assert`)."""
        self._owner[].api[].Z3_goal_assert(self._owner[].ctx, self._raw, formula._raw)

    def add(self, *formulas: Ast) raises:
        """Assert one or more formulas into this goal."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def add(self, formulas: List[Ast]) raises:
        """Assert a list of formulas into this goal."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def size(self) raises -> Int:
        """Return the number of formulas in this goal (`Z3_goal_size`)."""
        return Int(self._owner[].api[].Z3_goal_size(self._owner[].ctx, self._raw))

    def formula(self, index: Int) raises -> Ast:
        """Return the formula at `index` in this goal (`Z3_goal_formula`)."""
        var raw = self._owner[].api[].Z3_goal_formula(self._owner[].ctx, self._raw, to_c_uint32(index))
        if not raw.is_null():
            self._owner[].api[].Z3_inc_ref(self._owner[].ctx, raw)
        return Ast(self._owner, raw)

    def to_string(self) raises -> String:
        """Format this goal as a string (`Z3_goal_to_string`)."""
        return to_string(self._owner[].api[].Z3_goal_to_string(self._owner[].ctx, self._raw))

    def __len__(self) -> Int:
        """Return the number of formulas in this goal (`len(goal)`)."""
        try:
            return self.size()
        except:
            return 0

    def __getitem__(self, index: Int) raises -> Ast:
        """Return the formula at `index` in this goal (`goal[index]`)."""
        return self.formula(index)

    def get(self, index: Int) raises -> Ast:
        """Return the formula at `index` in this goal (alias for `formula(index)`)."""
        return self.formula(index)

    def append(self, *formulas: Ast) raises:
        """Alias for `add(*formulas)` asserting formulas into this goal."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def insert(self, *formulas: Ast) raises:
        """Alias for `add(*formulas)` asserting formulas into this goal."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def assert_exprs(self, *formulas: Ast) raises:
        """Python Z3 alias for `add(*formulas)`."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def assert_exprs(self, formulas: List[Ast]) raises:
        """Python Z3 alias for `add(formulas)`."""
        self.add(formulas)

    def as_expr(self) raises -> Ast:
        """Return the conjunction of all formulas in this goal."""
        var c = Context(self._owner)
        var n = self.size()
        if n == 0:
            return c.mk_true()
        if n == 1:
            return self.formula(0)
        var fs = List[Ast](capacity=n)
        for i in range(n):
            fs.append(self.formula(i))
        return c.mk_and(fs)

    def sexpr(self) raises -> String:
        """Return the SMT-LIB2 string representation of this goal."""
        return self.to_string()

    def dimacs(self, include_names: Bool = True) raises -> String:
        """Return the DIMACS CNF representation of this goal."""
        return self.to_dimacs_string(include_names)

    def prec(self) raises -> GoalPrec:
        """Return the approximation precision (`GoalPrec`) of this goal."""
        return self.precision()

    def simplify(self) raises -> Goal:
        """Apply Z3's default `simplify` tactic to this goal and return the simplified subgoal."""
        var t = Tactic.create(Context(self._owner), "simplify")
        var res = t.apply(self)
        if res.num_subgoals() == 0:
            return Goal.create(Context(self._owner))
        return res.subgoal(0)

{auto_block("Goal")}''',
        extra_traits="Sized",
    )

    apply_result_struct = _emit_rc_struct(
        "ApplyResult", "Z3_apply_result", snap,
        "RAII collection of subgoals produced by applying a `Tactic` to a `Goal`.",
        f'''    def num_subgoals(self) raises -> Int:
        """Return the number of subgoals in this tactic result (`Z3_apply_result_get_num_subgoals`)."""
        return Int(self._owner[].api[].Z3_apply_result_get_num_subgoals(self._owner[].ctx, self._raw))

    def subgoal(self, index: Int) raises -> Goal:
        """Return the subgoal at `index` (`Z3_apply_result_get_subgoal`)."""
        var raw = self._owner[].api[].Z3_apply_result_get_subgoal(self._owner[].ctx, self._raw, to_c_uint32(index))
        return Goal(self._owner, raw)

{auto_block("ApplyResult")}''',
    )

    tactic_struct = _emit_rc_struct(
        "Tactic", "Z3_tactic", snap,
        "RAII Z3 tactic for composing custom solver pipelines (e.g. `qfnra-nlsat`).",
        f'''    def __init__(out self, name: String, ctx: Context) raises:
        """Create a named Z3 tactic (e.g. `Tactic("simplify", ctx)`)."""
        self._owner = ctx._owner
        var nb = c_bytes(name)
        self._raw = self._owner[].api[].Z3_mk_tactic(self._owner[].ctx, nb.unsafe_ptr())
        if not self._raw.is_null():
            self._owner[].api[].Z3_tactic_inc_ref(self._owner[].ctx, self._raw)

    @staticmethod
    def create(ctx: Context, name: String) raises -> Tactic:
        """Create a named Z3 tactic in `ctx` (`Z3_mk_tactic`)."""
        return Tactic(name, ctx)

    def ctx(self) -> Context:
        """Return a `Context` handle referencing this tactic's owning Z3 context."""
        return Context(self._owner)

    def and_then(self, other: Tactic) raises -> Tactic:
        """Compose this tactic sequentially with `other` (`Z3_tactic_and_then`)."""
        var raw = self._owner[].api[].Z3_tactic_and_then(self._owner[].ctx, self._raw, other._raw)
        return Tactic(self._owner, raw)

    def or_else(self, other: Tactic) raises -> Tactic:
        """Try this tactic and fall back to `other` on failure (`Z3_tactic_or_else`)."""
        var raw = self._owner[].api[].Z3_tactic_or_else(self._owner[].ctx, self._raw, other._raw)
        return Tactic(self._owner, raw)

    def try_for(self, ms: Int) raises -> Tactic:
        """Apply this tactic with a timeout of `ms` milliseconds (`Z3_tactic_try_for`)."""
        var raw = self._owner[].api[].Z3_tactic_try_for(self._owner[].ctx, self._raw, to_c_uint32(ms))
        return Tactic(self._owner, raw)

    def with_params(self, params: Params) raises -> Tactic:
        """Configure this tactic with `params` (`Z3_tactic_using_params`)."""
        var raw = self._owner[].api[].Z3_tactic_using_params(self._owner[].ctx, self._raw, params._raw)
        return Tactic(self._owner, raw)

    def apply(self, goal: Goal) raises -> ApplyResult:
        """Apply this tactic to `goal` and return the resulting subgoals (`Z3_tactic_apply`)."""
        var raw = self._owner[].api[].Z3_tactic_apply(self._owner[].ctx, self._raw, goal._raw)
        return ApplyResult(self._owner, raw)

    def to_solver(self) raises -> Solver:
        """Create a `Solver` backed by this tactic (`Z3_mk_solver_from_tactic`)."""
        var raw = self._owner[].api[].Z3_mk_solver_from_tactic(self._owner[].ctx, self._raw)
        return Solver(self._owner, raw, is_tactic=True)

    def solver(self) raises -> Solver:
        """Python Z3 alias for `to_solver()`."""
        return self.to_solver()

    def help(self) raises -> String:
        """Return Z3 parameter help text for this tactic."""
        return self.get_help()

    def param_descrs(self) raises -> ParamDescrs:
        """Return parameter descriptions (`ParamDescrs`) for this tactic."""
        return self.get_param_descrs()

{auto_block("Tactic")}''',
        copyable=True,
    )

    model_struct = _emit_rc_struct(
        "Model", "Z3_model", snap,
        "RAII Z3 satisfying model with exact `apn_mojo` `Integer`/`Rational` extraction.",
        f'''    def eval(self, ast: Ast, model_completion: Bool = True) raises -> Optional[Ast]:
        """Evaluate `ast` in this model, optionally assigning default values to unconstrained symbols (`Z3_model_eval`)."""
        if self._raw.is_null():
            return None
        var out_raw = Z3_ast(null[NoneType]())
        var ok = self._owner[].api[].Z3_model_eval(
            self._owner[].ctx, self._raw, ast._raw, model_completion, Pointer(to=out_raw)
        )
        if not ok or out_raw.is_null():
            return None
        return Ast(self._owner, out_raw)

    def evaluate(self, ast: Ast, model_completion: Bool = False) raises -> Optional[Ast]:
        """Python Z3 alias for `eval(ast, model_completion)` (defaults `model_completion=False`)."""
        return self.eval(ast, model_completion)

    def __getitem__(self, ast: Ast) raises -> Optional[Ast]:
        """Evaluate `ast` in this model with model completion enabled."""
        return self.eval(ast, model_completion=True)

    def get_bool(self, ast: Ast) raises -> Optional[Bool]:
        """Evaluate `ast` in this model and extract its `Bool` value if concrete."""
        var ev = self.eval(ast, model_completion=True)
        if ev:
            return ev.value().as_bool()
        return None

    def get_integer(self, ast: Ast) raises -> Optional[Integer]:
        """Evaluate `ast` in this model and extract its exact `apn_mojo.Integer` value if an integer numeral."""
        var ev = self.eval(ast, model_completion=True)
        if ev:
            return ev.value().as_integer()
        return None

    def get_rational(self, ast: Ast) raises -> Optional[Rational]:
        """Evaluate `ast` in this model and extract its exact `apn_mojo.Rational` value if a rational numeral."""
        var ev = self.eval(ast, model_completion=True)
        if ev:
            return ev.value().as_rational()
        return None

    def num_consts(self) raises -> Int:
        """Return the number of constant interpretations in this model (`Z3_model_get_num_consts`)."""
        return Int(self._owner[].api[].Z3_model_get_num_consts(self._owner[].ctx, self._raw))

    def const_decl(self, index: Int) raises -> FuncDecl:
        """Return the `index`-th constant declaration interpreted in this model (`Z3_model_get_const_decl`)."""
        return FuncDecl(self._owner, self._owner[].api[].Z3_model_get_const_decl(self._owner[].ctx, self._raw, to_c_uint32(index)))

    def consts(self) raises -> List[FuncDecl]:
        """Return all constant declarations interpreted in this model."""
        var n = self.num_consts()
        var out = List[FuncDecl](capacity=n)
        for i in range(n):
            out.append(self.const_decl(i))
        return out^

    def funcs(self) raises -> List[FuncDecl]:
        """Return all non-constant function declarations interpreted in this model."""
        var n = Int(self.get_num_funcs())
        var out = List[FuncDecl](capacity=n)
        for i in range(n):
            out.append(self.get_func_decl(UInt32(i)))
        return out^

    def decls(self) raises -> List[FuncDecl]:
        """Return all constant and function declarations interpreted in this model."""
        var out = self.consts()
        var fs = self.funcs()
        for i in range(len(fs)):
            out.append(fs[i])
        return out^

    def func_interp(self, f: FuncDecl) raises -> Optional[FuncInterp]:
        """Return the `FuncInterp` for `f` if present in this model."""
        if not self.has_interp(f):
            return None
        var fi = self.get_func_interp(f)
        if fi.is_null():
            return None
        return fi^

    def to_string(self) raises -> String:
        """Format this model as a string (`Z3_model_to_string`)."""
        return to_string(self._owner[].api[].Z3_model_to_string(self._owner[].ctx, self._raw))

    def sexpr(self) raises -> String:
        """Return the SMT-LIB2 string representation of this model."""
        return self.to_string()

    def num_sorts(self) raises -> Int:
        """Return the number of uninterpreted sorts with finite universes in this model."""
        return Int(self.get_num_sorts())

    def sorts(self) raises -> List[Sort]:
        """Return all uninterpreted sorts with finite universes in this model."""
        var n = self.num_sorts()
        var out = List[Sort](capacity=n)
        for i in range(n):
            out.append(self.get_sort(UInt32(i)))
        return out^

    def get_universe(self, s: Sort) raises -> List[Ast]:
        """Return the finite universe of uninterpreted sort `s` in this model."""
        return self.get_sort_universe(s).to_list()

    def project(self, vars: List[Ast], formula: Ast) raises -> Ast:
        """Model-based projection of `formula` eliminating `vars` using this model."""
        var c = Context(self._owner)
        var apps = List[App](capacity=len(vars))
        for i in range(len(vars)):
            apps.append(c.to_app(vars[i]))
        return c.qe_model_project(self, apps, formula)

{auto_block("Model")}''',
    )

    optimize_struct = _emit_rc_struct(
        "Optimize", "Z3_optimize", snap,
        "RAII Z3 optimization solver (`maximize`, `minimize`, soft assertions).",
        f'''    def __init__(out self, ctx: Context) raises:
        """Create a new Z3 Optimize solver."""
        self._owner = ctx._owner
        self._raw = self._owner[].api[].Z3_mk_optimize(self._owner[].ctx)
        self._callbacks = ArcPointer(_CallbackRegistry())
        if not self._raw.is_null():
            self._owner[].api[].Z3_optimize_inc_ref(self._owner[].ctx, self._raw)

    @staticmethod
    def create(ctx: Context) raises -> Optimize:
        """Create a new Z3 `Optimize` solver in `ctx` (`Z3_mk_optimize`)."""
        return Optimize(ctx)

    def set_on_model[H: ModelHandler](self, handler: ArcPointer[H]) raises:
        """Register a `ModelHandler` called whenever optimization finds an improving model (`Z3_optimize_register_model_eh`)."""
        var model = Context(self._owner).mk_model()
        var model_raw = model._raw
        var reg = _CallbackRegistration(_ModelHandlerState[H](handler, model^, self._callbacks))
        var state_ptr = reg.state
        self._callbacks[].registrations.append(reg^)
        self._owner[].api[].Z3_optimize_register_model_eh(
            self._owner[].ctx, self._raw, model_raw, state_ptr, _fn_to_ptr(_on_model_trampoline[H])
        )

    def set_params(self, params: Params) raises:
        """Apply `params` to this optimizer (`Z3_optimize_set_params`)."""
        self._owner[].api[].Z3_optimize_set_params(self._owner[].ctx, self._raw, params._raw)

    def set_timeout_ms(self, ms: Int) raises:
        """Set the optimizer timeout in milliseconds."""
        var p = Params(self._owner, self._owner[].api[].Z3_mk_params(self._owner[].ctx))
        p.set_uint("timeout", ms)
        self.set_params(p)

    def push(self) raises:
        """Create a backtracking scope on this optimizer (`Z3_optimize_push`)."""
        self._owner[].api[].Z3_optimize_push(self._owner[].ctx, self._raw)

    def pop(self) raises:
        """Pop the most recent backtracking scope on this optimizer (`Z3_optimize_pop`)."""
        self._owner[].api[].Z3_optimize_pop(self._owner[].ctx, self._raw)

    def assert_formula(self, formula: Ast) raises:
        """Assert a hard constraint `formula` into this optimizer (`Z3_optimize_assert`)."""
        self._owner[].api[].Z3_optimize_assert(self._owner[].ctx, self._raw, formula._raw)

    def add(self, *formulas: Ast) raises:
        """Assert one or more hard constraints into this optimizer."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def add(self, formulas: List[Ast]) raises:
        """Assert a list of hard constraints into this optimizer."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def assert_soft(self, formula: Ast, weight: String = "1", group: String = "") raises -> Int:
        """Assert a soft constraint with decimal `weight` and optional `group`, returning its objective handle (`Z3_optimize_assert_soft`)."""
        var wb = c_bytes(weight)
        var gsym = self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, c_bytes(group).unsafe_ptr())
        return Int(self._owner[].api[].Z3_optimize_assert_soft(self._owner[].ctx, self._raw, formula._raw, wb.unsafe_ptr(), gsym))

    def maximize(self, expr: Ast) raises -> Int:
        """Add an objective to maximize `expr`, returning its handle (`Z3_optimize_maximize`)."""
        return Int(self._owner[].api[].Z3_optimize_maximize(self._owner[].ctx, self._raw, expr._raw))

    def minimize(self, expr: Ast) raises -> Int:
        """Add an objective to minimize `expr`, returning its handle (`Z3_optimize_minimize`)."""
        return Int(self._owner[].api[].Z3_optimize_minimize(self._owner[].ctx, self._raw, expr._raw))

    def check(self) raises -> CheckResult:
        """Solve the constraints and objectives and return `sat`, `unsat`, or `unknown` (`Z3_optimize_check`)."""
        var res = self._owner[].api[].Z3_optimize_check(self._owner[].ctx, self._raw, UInt32(0), null[Z3_ast]())
        self._callbacks[]._check()
        return _lbool_to_check(res)

    def get_model(self) raises -> Optional[Model]:
        """Return the satisfying optimal `Model` if available, or `None` (`Z3_optimize_get_model`)."""
        var m = self._owner[].api[].Z3_optimize_get_model(self._owner[].ctx, self._raw)
        if m.is_null():
            return None
        return Model(self._owner, m)

    def model(self) raises -> Model:
        """Return the current satisfying `Model`, raising if none is available."""
        var m = self._owner[].api[].Z3_optimize_get_model(self._owner[].ctx, self._raw)
        if m.is_null():
            raise Error("z3_mojo: optimize has no model (check() did not return sat)")
        return Model(self._owner, m)

    def get_lower(self, handle: Int) raises -> Ast:
        """Return the lower bound AST for objective `handle` (`Z3_optimize_get_lower`)."""
        return Ast(self._owner, self._owner[].api[].Z3_optimize_get_lower(self._owner[].ctx, self._raw, to_c_uint32(handle)))

    def get_upper(self, handle: Int) raises -> Ast:
        """Return the upper bound AST for objective `handle` (`Z3_optimize_get_upper`)."""
        return Ast(self._owner, self._owner[].api[].Z3_optimize_get_upper(self._owner[].ctx, self._raw, to_c_uint32(handle)))

    def to_string(self) raises -> String:
        """Format this optimizer's assertions and objectives as a string (`Z3_optimize_to_string`)."""
        return to_string(self._owner[].api[].Z3_optimize_to_string(self._owner[].ctx, self._raw))

    def sexpr(self) raises -> String:
        """Return the SMT-LIB2 string representation of this optimizer."""
        return self.to_string()

    def assert_exprs(self, *formulas: Ast) raises:
        """Python Z3 alias for `add(*formulas)`."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def assert_exprs(self, formulas: List[Ast]) raises:
        """Python Z3 alias for `add(formulas)`."""
        self.add(formulas)

    def append(self, *formulas: Ast) raises:
        """Alias for `add(*formulas)` asserting hard constraints into this optimizer."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def insert(self, *formulas: Ast) raises:
        """Alias for `add(*formulas)` asserting hard constraints into this optimizer."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def add_soft(self, formula: Ast, weight: String = "1", id: String = "") raises -> Int:
        """Python Z3 alias for `assert_soft(formula, weight, id)`."""
        return self.assert_soft(formula, weight, id)

    def add_soft(self, formula: Ast, weight: Int, id: String = "") raises -> Int:
        """Assert a soft constraint with integer `weight`."""
        return self.assert_soft(formula, String(weight), id)

    def lower(self, handle: Int) raises -> Ast:
        """Python Z3 alias for `get_lower(handle)`."""
        return self.get_lower(handle)

    def upper(self, handle: Int) raises -> Ast:
        """Python Z3 alias for `get_upper(handle)`."""
        return self.get_upper(handle)

    def lower_values(self, handle: Int) raises -> List[Ast]:
        """Return `(inf, val, eps)` lower-bound vector for objective `handle`."""
        return self.get_lower_as_vector(to_c_uint32(handle)).to_list()

    def upper_values(self, handle: Int) raises -> List[Ast]:
        """Return `(inf, val, eps)` upper-bound vector for objective `handle`."""
        return self.get_upper_as_vector(to_c_uint32(handle)).to_list()

    def assertions(self) raises -> List[Ast]:
        """Return all asserted hard constraints."""
        return self.get_assertions().to_list()

    def objectives(self) raises -> List[Ast]:
        """Return all registered optimization objectives."""
        return self.get_objectives().to_list()

    def unsat_core(self) raises -> List[Ast]:
        """Return the unsatisfiable core of tracked assertions."""
        return self.get_unsat_core().to_list()

    def reason_unknown(self) raises -> String:
        """Return the reason the last `check()` returned `unknown`."""
        return self.get_reason_unknown()

    def help(self) raises -> String:
        """Return Z3 parameter help text for `Optimize`."""
        return self.get_help()

    def param_descrs(self) raises -> ParamDescrs:
        """Return parameter descriptions (`ParamDescrs`) for `Optimize`."""
        return self.get_param_descrs()

    def set(self, key: String, val: Bool) raises:
        """Set a Boolean parameter on this optimizer."""
        var p = Params.create(Context(self._owner))
        p.set_bool(key, val)
        self.set_params(p)

    def set(self, key: String, val: Int) raises:
        """Set an unsigned-integer parameter on this optimizer."""
        var p = Params.create(Context(self._owner))
        p.set_uint(key, val)
        self.set_params(p)

    def set(self, key: String, val: Float64) raises:
        """Set a floating-point parameter on this optimizer."""
        var p = Params.create(Context(self._owner))
        p.set_double(key, val)
        self.set_params(p)

    def set(self, key: String, val: String) raises:
        """Set a symbol parameter on this optimizer."""
        var p = Params.create(Context(self._owner))
        p.set_symbol(key, val)
        self.set_params(p)

    def statistics(self) raises -> Stats:
        """Return solver statistics for this optimizer."""
        return self.get_statistics()

{auto_block("Optimize")}''',
        has_callbacks=True,
    )

    rcf_struct = _emit_rc_struct(
        "RcfNum", "Z3_rcf_num", snap,
        "RAII Z3 Real Closed Field number (rationals, real algebraic roots, `pi`, `e`, infinitesimals).",
        f'''    def to_string(self, compact: Bool = True, html: Bool = False) raises -> String:
        """Format this RCF number as a string (`Z3_rcf_num_to_string`)."""
        return to_string(self._owner[].api[].Z3_rcf_num_to_string(self._owner[].ctx, self._raw, compact, html))

    def to_decimal(self, prec: Int = 15) raises -> String:
        """Format this RCF number as a decimal string with `prec` digits (`Z3_rcf_num_to_decimal_string`)."""
        return to_string(self._owner[].api[].Z3_rcf_num_to_decimal_string(self._owner[].ctx, self._raw, to_c_uint32(prec)))

    def numerator_denominator(self) raises -> Tuple[RcfNum, RcfNum]:
        """Split a rational/extended RCF number into `(numerator, denominator)`."""
        var n_raw = Z3_rcf_num(null[NoneType]())
        var d_raw = Z3_rcf_num(null[NoneType]())
        self._owner[].api[].Z3_rcf_get_numerator_denominator(
            self._owner[].ctx, self._raw, Pointer(to=n_raw), Pointer(to=d_raw)
        )
        return (RcfNum(self._owner, n_raw), RcfNum(self._owner, d_raw))

    def interval(self) raises -> Tuple[Int32, Bool, Bool, RcfNum, Bool, Bool, RcfNum]:
        """Return isolating interval `(status, lo_inf, lo_open, lo, hi_inf, hi_open, hi)`."""
        var lo_inf: UInt8 = 0
        var lo_open: UInt8 = 0
        var lo_raw = Z3_rcf_num(null[NoneType]())
        var hi_inf: UInt8 = 0
        var hi_open: UInt8 = 0
        var hi_raw = Z3_rcf_num(null[NoneType]())
        var st = self._owner[].api[].Z3_rcf_interval(
            self._owner[].ctx, self._raw,
            Pointer(to=lo_inf), Pointer(to=lo_open), Pointer(to=lo_raw),
            Pointer(to=hi_inf), Pointer(to=hi_open), Pointer(to=hi_raw),
        )
        return (st, lo_inf != 0, lo_open != 0, RcfNum(self._owner, lo_raw), hi_inf != 0, hi_open != 0, RcfNum(self._owner, hi_raw))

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

    def __neg__(self) raises -> RcfNum:
        """Negate this RCF number (`Z3_rcf_neg`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_neg(self._owner[].ctx, self._raw))

    def __pos__(self) raises -> RcfNum:
        """Return a copy of this RCF number (unary plus)."""
        var zero = RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_small_int(self._owner[].ctx, Int32(0)))
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_add(self._owner[].ctx, self._raw, zero._raw))

    def __add__(self, other: RcfNum) raises -> RcfNum:
        """Add two RCF numbers (`Z3_rcf_add`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_add(self._owner[].ctx, self._raw, other._raw))

    def __sub__(self, other: RcfNum) raises -> RcfNum:
        """Subtract `other` from this RCF number (`Z3_rcf_sub`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_sub(self._owner[].ctx, self._raw, other._raw))

    def __mul__(self, other: RcfNum) raises -> RcfNum:
        """Multiply two RCF numbers (`Z3_rcf_mul`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mul(self._owner[].ctx, self._raw, other._raw))

    def __truediv__(self, other: RcfNum) raises -> RcfNum:
        """Divide this RCF number by `other` (`Z3_rcf_div`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_div(self._owner[].ctx, self._raw, other._raw))

    def __pow__(self, exp: Int) raises -> RcfNum:
        """Raise this RCF number to non-negative integer power `exp` (`Z3_rcf_power`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_power(self._owner[].ctx, self._raw, to_c_uint32(exp)))

    def __lt__(self, other: RcfNum) raises -> Bool:
        """Return `True` if `self < other` (`Z3_rcf_lt`)."""
        return self._owner[].api[].Z3_rcf_lt(self._owner[].ctx, self._raw, other._raw)

    def __le__(self, other: RcfNum) raises -> Bool:
        """Return `True` if `self <= other` (`Z3_rcf_le`)."""
        return self._owner[].api[].Z3_rcf_le(self._owner[].ctx, self._raw, other._raw)

    def __gt__(self, other: RcfNum) raises -> Bool:
        """Return `True` if `self > other` (`Z3_rcf_gt`)."""
        return self._owner[].api[].Z3_rcf_gt(self._owner[].ctx, self._raw, other._raw)

    def __ge__(self, other: RcfNum) raises -> Bool:
        """Return `True` if `self >= other` (`Z3_rcf_ge`)."""
        return self._owner[].api[].Z3_rcf_ge(self._owner[].ctx, self._raw, other._raw)

{auto_block("RcfNum")}''',
    )

    code = f'''# Generated by bindgen.gen_api from the Z3 {version} API snapshot. Do not edit.
# Regenerate with `pixi run generate`.
"""Complete idiomatic Mojo 1.3 bindings to Z3 {version} (`libz3`) with exact `apn_mojo` interop.

Covers all 29 Z3 handle types and auto-generates safe Mojo methods across the
entire Z3 C API (QF_NRA/nlsat, quantified NRA, FPA, BitVectors, Strings/Regex,
Arrays, Datatypes, Algebraic numbers, Polynomials, Optimize, Fixedpoint/Spacer,
Tactics, Probes, Simplifiers, and native Real Closed Fields `RcfNum`).
"""

from std.memory import ArcPointer, OwnedPointer
from std.sys import size_of
from apn_mojo import Integer, Rational
from .enums import {enum_imports}
from ._c.ffi import CChars, Ptr, c_bytes, to_string, null, is_null, to_c_int32, to_c_uint32
from ._c.raw import (
    CApiPtr, c_api,
    {raw_handles},
)


comptime CHECK_UNSAT: Int8 = -1
comptime CHECK_UNKNOWN: Int8 = 0
comptime CHECK_SAT: Int8 = 1


@fieldwise_init
struct CheckResult(Copyable, ImplicitlyCopyable, Movable, Equatable, Writable):
    """Result of `Solver.check()`, `Solver.check_assumptions()`, or `Optimize.check()`."""

    var code: Int8

    def is_sat(self) -> Bool:
        """Return `True` if the check result is `sat`."""
        return self.code == CHECK_SAT

    def is_unsat(self) -> Bool:
        """Return `True` if the check result is `unsat`."""
        return self.code == CHECK_UNSAT

    def is_unknown(self) -> Bool:
        """Return `True` if the check result is `unknown`."""
        return self.code == CHECK_UNKNOWN

    def __eq__(self, other: Self) -> Bool:
        """Return `True` if two `CheckResult` values have the same code."""
        return self.code == other.code

    def write_to(self, mut writer: Some[Writer]):
        """Write `"sat"`, `"unsat"`, or `"unknown"` to `writer`."""
        if self.code == CHECK_SAT:
            writer.write("sat")
        elif self.code == CHECK_UNSAT:
            writer.write("unsat")
        else:
            writer.write("unknown")


comptime sat = CheckResult(CHECK_SAT)
comptime unsat = CheckResult(CHECK_UNSAT)
comptime unknown = CheckResult(CHECK_UNKNOWN)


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
    if case .some(slash) = trimmed.find("/"):
        var num_s = String(trimmed[byte=:slash].strip())
        var den_s = String(trimmed[byte=slash + 1:].strip())
        var num = Integer(num_s)
        var den = Integer(den_s)
        if den == Integer(0):
            return None
        return Rational(num, den)
    if case .some(dot) = trimmed.find("."):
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


# ---- Global Z3 functions ----

def get_full_version() raises -> String:
    """Return the full Z3 version string."""
    return to_string(c_api()[].Z3_get_full_version())


def get_version() raises -> Tuple[UInt32, UInt32, UInt32, UInt32]:
    """Return Z3 `(major, minor, build_number, revision_number)`."""
    var major: UInt32 = 0
    var minor: UInt32 = 0
    var build: UInt32 = 0
    var rev: UInt32 = 0
    c_api()[].Z3_get_version(Pointer(to=major), Pointer(to=minor), Pointer(to=build), Pointer(to=rev))
    return (major, minor, build, rev)


def global_param_get(param_id: String) raises -> Optional[String]:
    """Read a global Z3 configuration parameter, or `None` if unset."""
    var kb = c_bytes(param_id)
    var out: CChars = null[Int8]()
    var ok = c_api()[].Z3_global_param_get(kb.unsafe_ptr(), Pointer(to=out))
    if not ok:
        return None
    return to_string(out)


{auto_block("__global__")}


struct Config(Movable):
    """RAII Z3 configuration object passed to `Context.from_config`."""

    var _api: CApiPtr
    var _raw: Z3_config

    def __init__(out self) raises:
        """Create a new Z3 configuration object (`Z3_mk_config`)."""
        self._api = c_api()
        self._raw = self._api[].Z3_mk_config()

    def __init__(out self, api: CApiPtr, raw: Z3_config):
        """Wrap an existing raw `Z3_config` handle."""
        self._api = api
        self._raw = raw

    def __deinit__(deinit self):
        """Delete the underlying `Z3_config` handle (`Z3_del_config`)."""
        if not self._raw.is_null():
            self._api[].Z3_del_config(self._raw)

    def set_param_value(self, param_id: String, param_value: String) raises:
        """Set configuration parameter `param_id` to `param_value` (`Z3_set_param_value`)."""
        var kb = c_bytes(param_id)
        var vb = c_bytes(param_value)
        self._api[].Z3_set_param_value(self._raw, kb.unsafe_ptr(), vb.unsafe_ptr())

{auto_block("Config")}


struct _ContextOwner(Movable):
    """Reference-counted owner of a `Z3_context` and the process-wide `CApiPtr`."""

    var api: CApiPtr
    var ctx: Z3_context
    var owns_ctx: Bool

    def __init__(out self, api: CApiPtr, ctx: Z3_context, owns_ctx: Bool = True):
        self.api = api
        self.ctx = ctx
        self.owns_ctx = owns_ctx

    def __deinit__(deinit self):
        if self.owns_ctx and not self.ctx.is_null():
            self.api[].Z3_del_context(self.ctx)


struct Symbol(Copyable, ImplicitlyCopyable, Movable, Equatable, Writable):
    """Z3 symbol handle (string or integer identifier)."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_symbol

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_symbol):
        """Wrap a raw `Z3_symbol` handle owned by `owner`."""
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        """Copy-construct a `Symbol` handle."""
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        """Return `True` if two `Symbol` handles refer to the same Z3 symbol."""
        return self._raw == other._raw

    def is_null(self) -> Bool:
        """Return `True` if this `Symbol` wraps a null Z3 pointer."""
        return self._raw.is_null()

    def kind(self) raises -> SymbolKind:
        """Return the `SymbolKind` (`INT_SYMBOL` or `STRING_SYMBOL`, `Z3_get_symbol_kind`)."""
        return self._owner[].api[].Z3_get_symbol_kind(self._owner[].ctx, self._raw)

    def to_string(self) raises -> String:
        """Return the string or decimal-integer text of this symbol."""
        if self.kind() == SymbolKind.INT_SYMBOL:
            return String(Int(self._owner[].api[].Z3_get_symbol_int(self._owner[].ctx, self._raw)))
        return to_string(self._owner[].api[].Z3_get_symbol_string(self._owner[].ctx, self._raw))

    def write_to(self, mut writer: Some[Writer]):
        """Write this symbol's string representation to `writer`."""
        try:
            writer.write(self.to_string())
        except:
            writer.write("<Symbol>")


struct Sort(Copyable, ImplicitlyCopyable, Movable, Equatable, Writable):
    """Z3 sort handle (`Bool`, `Int`, `Real`, `BitVec`, `Array`, `String`, `FPA`, datatypes)."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_sort

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_sort):
        """Wrap a raw `Z3_sort` handle owned by `owner`."""
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        """Copy-construct a `Sort` handle."""
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        """Return `True` if two `Sort` handles refer to the same Z3 sort."""
        return self._raw == other._raw

    def is_null(self) -> Bool:
        """Return `True` if this `Sort` wraps a null Z3 pointer."""
        return self._raw.is_null()

    def kind(self) raises -> SortKind:
        """Return the `SortKind` of this sort (`Z3_get_sort_kind`)."""
        return self._owner[].api[].Z3_get_sort_kind(self._owner[].ctx, self._raw)

    def to_string(self) raises -> String:
        """Format this sort as a string (`Z3_sort_to_string`)."""
        return to_string(self._owner[].api[].Z3_sort_to_string(self._owner[].ctx, self._raw))

    def sexpr(self) raises -> String:
        """Return the SMT-LIB2 string representation of this sort."""
        return self.to_string()

    def name(self) raises -> String:
        """Return the name of this sort."""
        var sym = self._owner[].api[].Z3_get_sort_name(self._owner[].ctx, self._raw)
        return Symbol(self._owner, sym).to_string()

    def get_id(self) raises -> UInt32:
        """Return the unique Z3 sort identifier."""
        return self._owner[].api[].Z3_get_sort_id(self._owner[].ctx, self._raw)

    def ctx(self) -> Context:
        """Return a `Context` handle referencing this sort's owning Z3 context."""
        return Context(self._owner)

    def write_to(self, mut writer: Some[Writer]):
        """Write this sort's string representation to `writer`."""
        try:
            writer.write(self.to_string())
        except:
            writer.write("<Sort>")


struct FuncDecl(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Z3 function declaration handle."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_func_decl

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_func_decl):
        """Wrap a raw `Z3_func_decl` handle owned by `owner`."""
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        """Copy-construct a `FuncDecl` handle."""
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        """Return `True` if two `FuncDecl` handles refer to the same declaration."""
        return self._raw == other._raw

    def is_null(self) -> Bool:
        """Return `True` if this `FuncDecl` wraps a null Z3 pointer."""
        return self._raw.is_null()

    def name(self) raises -> String:
        """Return the name of this function declaration (`Z3_get_decl_name`)."""
        var sym = self._owner[].api[].Z3_get_decl_name(self._owner[].ctx, self._raw)
        return Symbol(self._owner, sym).to_string()

    def arity(self) raises -> Int:
        """Return the number of parameters of this function declaration (`Z3_get_arity`)."""
        return Int(self._owner[].api[].Z3_get_arity(self._owner[].ctx, self._raw))

    def range(self) raises -> Sort:
        """Return the return `Sort` of this function declaration (`Z3_get_range`)."""
        return Sort(self._owner, self._owner[].api[].Z3_get_range(self._owner[].ctx, self._raw))

    def domain(self, index: Int) raises -> Sort:
        """Return the `Sort` of parameter `index` of this function declaration."""
        return Sort(self._owner, self._owner[].api[].Z3_get_domain(self._owner[].ctx, self._raw, to_c_uint32(index)))

    def kind(self) raises -> DeclKind:
        """Return the `DeclKind` of this function declaration."""
        return self._owner[].api[].Z3_get_decl_kind(self._owner[].ctx, self._raw)

    def sexpr(self) raises -> String:
        """Return the SMT-LIB2 string representation of this function declaration."""
        return to_string(self._owner[].api[].Z3_func_decl_to_string(self._owner[].ctx, self._raw))

    def get_id(self) raises -> UInt32:
        """Return the unique Z3 identifier of this function declaration."""
        return self._owner[].api[].Z3_get_func_decl_id(self._owner[].ctx, self._raw)

    def hash(self) raises -> UInt32:
        """Return the Z3 AST hash of this function declaration."""
        var ast = self._owner[].api[].Z3_func_decl_to_ast(self._owner[].ctx, self._raw)
        return self._owner[].api[].Z3_get_ast_hash(self._owner[].ctx, ast)

    def ctx(self) -> Context:
        """Return a `Context` handle referencing this declaration's owning Z3 context."""
        return Context(self._owner)

    def __call__(self, *args: Ast) raises -> Ast:
        """Apply this function declaration to positional `Ast` arguments."""
        var n = len(args)
        var raw_args = List[Z3_ast](capacity=n)
        for i in range(n):
            if args[i]._owner[].ctx != self._owner[].ctx:
                raise Error("z3_mojo: FuncDecl argument belongs to a different Context")
            raw_args.append(args[i]._raw)
        var ptr = raw_args.unsafe_ptr() if n > 0 else null[Z3_ast]()
        return Ast(self._owner, self._owner[].api[].Z3_mk_app(self._owner[].ctx, self._raw, to_c_uint32(n), ptr))

    def __call__(self, args: List[Ast]) raises -> Ast:
        """Apply this function declaration to a list of `Ast` arguments."""
        var n = len(args)
        var raw_args = List[Z3_ast](capacity=n)
        for i in range(n):
            if args[i]._owner[].ctx != self._owner[].ctx:
                raise Error("z3_mojo: FuncDecl argument belongs to a different Context")
            raw_args.append(args[i]._raw)
        var ptr = raw_args.unsafe_ptr() if n > 0 else null[Z3_ast]()
        return Ast(self._owner, self._owner[].api[].Z3_mk_app(self._owner[].ctx, self._raw, to_c_uint32(n), ptr))


struct App(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Z3 function application AST handle."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_app

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_app):
        """Wrap a raw `Z3_app` handle owned by `owner`."""
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        """Copy-construct an `App` handle."""
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        """Return `True` if two `App` handles refer to the same Z3 application node."""
        return self._raw == other._raw

    def is_null(self) -> Bool:
        """Return `True` if this `App` wraps a null Z3 pointer."""
        return self._raw.is_null()


struct Pattern(Copyable, ImplicitlyCopyable, Movable, Equatable):
    """Z3 quantifier instantiation pattern handle."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_pattern

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_pattern):
        """Wrap a raw `Z3_pattern` handle owned by `owner`."""
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        """Copy-construct a `Pattern` handle."""
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        """Return `True` if two `Pattern` handles refer to the same Z3 pattern."""
        return self._raw == other._raw

    def is_null(self) -> Bool:
        """Return `True` if this `Pattern` wraps a null Z3 pointer."""
        return self._raw.is_null()


struct SolverCallback(Copyable, ImplicitlyCopyable, Movable):
    """Borrowed handle passed by Z3 inside user-propagator callbacks."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_solver_callback

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_solver_callback):
        """Wrap a borrowed `Z3_solver_callback` handle."""
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        """Copy-construct a `SolverCallback` handle."""
        self._owner = copy._owner
        self._raw = copy._raw

    def ctx(self) -> Context:
        """Return the `Context` associated with this callback."""
        return Context(self._owner)

    def add(self, expr: Ast) raises:
        """Dynamically register `expr` for propagation during a callback (`Z3_solver_propagate_register_cb`)."""
        self.register_cb(expr)

    def propagate(self, conseq: Ast, deps: List[Ast]) raises -> Bool:
        """Propagate `conseq` justified by fixed terms `deps` (`Z3_solver_propagate_consequence`)."""
        return self.consequence(deps, List[Ast](), List[Ast](), conseq)

    def propagate(self, conseq: Ast, deps: List[Ast], eq_lhs: List[Ast], eq_rhs: List[Ast]) raises -> Bool:
        """Propagate `conseq` justified by fixed terms `deps` and equalities `eq_lhs[i] == eq_rhs[i]`."""
        return self.consequence(deps, eq_lhs, eq_rhs, conseq)

    def conflict(self, deps: List[Ast]) raises -> Bool:
        """Report a theory conflict justified by fixed terms `deps`."""
        var false_ast = Context(self._owner).mk_false()
        return self.consequence(deps, List[Ast](), List[Ast](), false_ast)

    def conflict(self, deps: List[Ast], eq_lhs: List[Ast], eq_rhs: List[Ast]) raises -> Bool:
        """Report a theory conflict justified by fixed terms `deps` and equalities `eq_lhs[i] == eq_rhs[i]`."""
        var false_ast = Context(self._owner).mk_false()
        return self.consequence(deps, eq_lhs, eq_rhs, false_ast)

    def next_split(self, term: Ast, idx: Int = 0, phase: Lbool = Lbool.UNDEF) raises -> Bool:
        """Guide the solver's next decision on `term` (bit `idx`, preferred `phase`)."""
        return self._owner[].api[].Z3_solver_next_split(
            self._owner[].ctx, self._raw, term._raw, to_c_uint32(idx), phase
        )

{auto_block("SolverCallback")}


struct Ast(Copyable, ImplicitlyCopyable, Movable, Equatable, Writable):
    """Z3 AST term or formula handle."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_ast

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_ast):
        """Wrap a raw `Z3_ast` handle owned by `owner`."""
        self._owner = owner
        self._raw = raw

    def __init__(out self, *, copy: Self):
        """Copy-construct an `Ast` handle."""
        self._owner = copy._owner
        self._raw = copy._raw

    def __eq__(self, other: Self) -> Bool:
        """Return `True` if two `Ast` handles are structurally identical (`Z3_is_eq_ast`)."""
        if self._raw == other._raw:
            return True
        try:
            return self._owner[].api[].Z3_is_eq_ast(self._owner[].ctx, self._raw, other._raw)
        except:
            return False

    def is_null(self) -> Bool:
        """Return `True` if this `Ast` wraps a null Z3 pointer."""
        return self._raw.is_null()

    def write_to(self, mut writer: Some[Writer]):
        """Write this AST's SMT-LIB2 string representation to `writer`."""
        try:
            writer.write(self.to_string())
        except:
            writer.write("<Ast>")

    def hash_code(self) raises -> UInt32:
        """Return the Z3 structural hash code of this AST (`Z3_get_ast_hash`)."""
        return self._owner[].api[].Z3_get_ast_hash(self._owner[].ctx, self._raw)

    def hash(self) raises -> UInt32:
        """Python Z3 alias for `hash_code()`."""
        return self.hash_code()

    def get_id(self) raises -> UInt32:
        """Return the unique Z3 AST identifier."""
        return self._owner[].api[].Z3_get_ast_id(self._owner[].ctx, self._raw)

    def kind(self) raises -> AstKind:
        """Return the `AstKind` of this AST (`Z3_get_ast_kind`)."""
        return self._owner[].api[].Z3_get_ast_kind(self._owner[].ctx, self._raw)

    def sort(self) raises -> Sort:
        """Return the `Sort` of this AST (`Z3_get_sort`)."""
        return Sort(self._owner, self._owner[].api[].Z3_get_sort(self._owner[].ctx, self._raw))

    def sort_kind(self) raises -> SortKind:
        """Return the `SortKind` of this AST's sort."""
        return self._sort_kind()

    def simplify(self) raises -> Ast:
        """Simplify this AST using Z3's default simplifier (`Z3_simplify`)."""
        return Ast(self._owner, self._owner[].api[].Z3_simplify(self._owner[].ctx, self._raw))

    def to_string(self) raises -> String:
        """Format this AST as an SMT-LIB2 string (`Z3_ast_to_string`)."""
        return to_string(self._owner[].api[].Z3_ast_to_string(self._owner[].ctx, self._raw))

    def sexpr(self) raises -> String:
        """Python Z3 alias for `to_string()`."""
        return self.to_string()

    def translate(self, target: Context) raises -> Ast:
        """Translate this AST into `target` `Context`."""
        return Ast(target._owner, self._owner[].api[].Z3_translate(self._owner[].ctx, self._raw, target._owner[].ctx))

    def is_numeral(self) raises -> Bool:
        """Return `True` if this AST is a numeral value (`Z3_is_numeral_ast`)."""
        return self._owner[].api[].Z3_is_numeral_ast(self._owner[].ctx, self._raw)

    def is_algebraic_number(self) raises -> Bool:
        """Return `True` if this AST is an irrational real algebraic numeral (`Z3_is_algebraic_number`)."""
        return self._owner[].api[].Z3_is_algebraic_number(self._owner[].ctx, self._raw)

    def as_bool(self) raises -> Optional[Bool]:
        """Extract `True` or `False` if this AST is a Boolean constant, or `None` (`Z3_get_bool_value`)."""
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
        if s.byte_length() == 0 or "/" in s or "." in s:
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

    def is_app(self) raises -> Bool:
        """Return `True` if this AST is an application (constants and compound terms)."""
        return self._owner[].api[].Z3_is_app(self._owner[].ctx, self._raw)

    def is_const(self) raises -> Bool:
        """Return `True` if this AST is a 0-arity application (constant or numeral)."""
        return self.is_app() and self.num_args() == 0

    def is_quantifier(self) raises -> Bool:
        """Return `True` if this AST is a quantifier (`ForAll`, `Exists`, or `Lambda`)."""
        return self.kind() == AstKind.QUANTIFIER_AST

    def is_true(self) raises -> Bool:
        """Return `True` if this AST is the Boolean constant `true`."""
        return self._owner[].api[].Z3_get_bool_value(self._owner[].ctx, self._raw) == Lbool.TRUE

    def is_false(self) raises -> Bool:
        """Return `True` if this AST is the Boolean constant `false`."""
        return self._owner[].api[].Z3_get_bool_value(self._owner[].ctx, self._raw) == Lbool.FALSE

    def is_bool(self) raises -> Bool:
        """Return `True` if this AST has `Bool` sort."""
        return self._sort_kind() == SortKind.BOOL_SORT

    def is_int(self) raises -> Bool:
        """Return `True` if this AST has `Int` sort."""
        return self._sort_kind() == SortKind.INT_SORT

    def is_real(self) raises -> Bool:
        """Return `True` if this AST has `Real` sort."""
        return self._sort_kind() == SortKind.REAL_SORT

    def is_bv(self) raises -> Bool:
        """Return `True` if this AST has `BitVec` sort."""
        return self._sort_kind() == SortKind.BV_SORT

    def is_string(self) raises -> Bool:
        """Return `True` if this AST has `String` sort."""
        return self._owner[].api[].Z3_is_string_sort(self._owner[].ctx, self.sort()._raw)

    def is_array(self) raises -> Bool:
        """Return `True` if this AST has `Array` sort."""
        return self._sort_kind() == SortKind.ARRAY_SORT

    def is_fp(self) raises -> Bool:
        """Return `True` if this AST has IEEE-754 `FloatingPoint` sort."""
        return self._sort_kind() == SortKind.FLOATING_POINT_SORT

    def is_finite_field(self) raises -> Bool:
        """Return `True` if this AST has `FiniteField` sort."""
        return self._sort_kind() == SortKind.FINITE_FIELD_SORT

    def is_finite_set(self) raises -> Bool:
        """Return `True` if this AST has `FiniteSet` sort."""
        return self._owner[].api[].Z3_is_finite_set_sort(self._owner[].ctx, self.sort()._raw)

    def is_complex(self) raises -> Bool:
        """Return `True` if this AST has `Complex` sort."""
        return self._sort_kind() == SortKind.COMPLEX_SORT

    def decl(self) raises -> FuncDecl:
        """Return the top-level `FuncDecl` of an application AST (raises if not an app)."""
        if not self.is_app():
            raise Error("z3_mojo: Ast.decl() requires an application AST")
        var app = self._owner[].api[].Z3_to_app(self._owner[].ctx, self._raw)
        return FuncDecl(self._owner, self._owner[].api[].Z3_get_app_decl(self._owner[].ctx, app))

    def decl_kind(self) raises -> DeclKind:
        """Return the `DeclKind` of this application AST's top-level declaration."""
        var d = self.decl()
        return self._owner[].api[].Z3_get_decl_kind(self._owner[].ctx, d._raw)

    def num_args(self) raises -> Int:
        """Return the number of child arguments (0 for non-application ASTs)."""
        if not self.is_app():
            return 0
        var app = self._owner[].api[].Z3_to_app(self._owner[].ctx, self._raw)
        return Int(self._owner[].api[].Z3_get_app_num_args(self._owner[].ctx, app))

    def arg(self, index: Int) raises -> Ast:
        """Return child argument `index` of an application AST."""
        var n = self.num_args()
        if index < 0 or index >= n:
            raise Error("z3_mojo: Ast.arg() index out of bounds")
        var app = self._owner[].api[].Z3_to_app(self._owner[].ctx, self._raw)
        return Ast(self._owner, self._owner[].api[].Z3_get_app_arg(self._owner[].ctx, app, to_c_uint32(index)))

    def children(self) raises -> List[Ast]:
        """Return all child arguments of an application AST as a `List[Ast]`."""
        var n = self.num_args()
        var out = List[Ast](capacity=n)
        if n == 0:
            return out^
        var app = self._owner[].api[].Z3_to_app(self._owner[].ctx, self._raw)
        for i in range(n):
            out.append(Ast(self._owner, self._owner[].api[].Z3_get_app_arg(self._owner[].ctx, app, to_c_uint32(i))))
        return out^

    def ctx(self) -> Context:
        """Return a `Context` handle referencing this AST's owning Z3 context."""
        return Context(self._owner)

    def _check_same_ctx(self, other: Ast) raises:
        if self._owner[].ctx != other._owner[].ctx:
            raise Error("z3_mojo: cannot combine Ast values from different Contexts")

    def _sort_kind(self) raises -> SortKind:
        var s = self._owner[].api[].Z3_get_sort(self._owner[].ctx, self._raw)
        return self._owner[].api[].Z3_get_sort_kind(self._owner[].ctx, s)

    def _coerce_int(self, val: Int) raises -> Ast:
        var s = self.sort()
        var sk = self._owner[].api[].Z3_get_sort_kind(self._owner[].ctx, s._raw)
        if sk == SortKind.INT_SORT:
            return self.ctx().mk_int(val)
        if sk == SortKind.REAL_SORT:
            return self.ctx().mk_real(val)
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_int64(self._owner[].ctx, Int64(val), s._raw))
        if sk == SortKind.FINITE_FIELD_SORT:
            return self.ctx().mk_numeral(String(val), s)
        if sk == SortKind.COMPLEX_SORT:
            var c = self.ctx()
            return c.mk_complex(c.mk_real(val), c.mk_real(0))
        raise Error("z3_mojo: cannot coerce Int literal to this Ast sort")

    def _coerce_integer(self, val: Integer) raises -> Ast:
        var s = self.sort()
        var sk = self._owner[].api[].Z3_get_sort_kind(self._owner[].ctx, s._raw)
        if sk == SortKind.INT_SORT:
            return self.ctx().mk_integer(val)
        if sk == SortKind.REAL_SORT:
            return self.ctx().mk_real(Rational(val))
        if sk == SortKind.BV_SORT:
            if val < Integer(0):
                var pos = self.ctx().mk_numeral(String(-val), s)
                return Ast(self._owner, self._owner[].api[].Z3_mk_bvneg(self._owner[].ctx, pos._raw))
            return self.ctx().mk_numeral(String(val), s)
        if sk == SortKind.FINITE_FIELD_SORT:
            return self.ctx().mk_numeral(String(val), s)
        if sk == SortKind.COMPLEX_SORT:
            var c = self.ctx()
            return c.mk_complex(c.mk_real(Rational(val)), c.mk_real(0))
        raise Error("z3_mojo: cannot coerce Integer literal to this Ast sort")

    def _coerce_rational(self, val: Rational) raises -> Ast:
        var sk = self._sort_kind()
        if sk == SortKind.REAL_SORT:
            return self.ctx().mk_real(val)
        if sk == SortKind.INT_SORT:
            if val.denominator() == Integer(1):
                return self.ctx().mk_integer(val.numerator())
            raise Error("z3_mojo: cannot coerce non-integer Rational to Int sort")
        if sk == SortKind.COMPLEX_SORT:
            var c = self.ctx()
            return c.mk_complex(c.mk_real(val), c.mk_real(0))
        raise Error("z3_mojo: cannot coerce Rational literal to this Ast sort")

    def _coerce_bool(self, val: Bool) raises -> Ast:
        if self._sort_kind() != SortKind.BOOL_SORT:
            raise Error("z3_mojo: cannot coerce Bool literal to non-Bool sort")
        return self.ctx().mk_bool(val)

    def _coerce_string(self, val: String) raises -> Ast:
        if self._sort_kind() != SortKind.SEQ_SORT:
            raise Error("z3_mojo: cannot coerce String literal to non-String sort")
        return self.ctx().mk_string(val)

    def __neg__(self) raises -> Ast:
        """Unary negation for `Int`, `Real`, `BitVec`, `FloatingPoint`, `FiniteField`, and `Complex` ASTs."""
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvneg(self._owner[].ctx, self._raw))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT or sk == SortKind.COMPLEX_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_unary_minus(self._owner[].ctx, self._raw))
        if sk == SortKind.FLOATING_POINT_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_fpa_neg(self._owner[].ctx, self._raw))
        if sk == SortKind.FINITE_FIELD_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_ff_neg(self._owner[].ctx, self._raw))
        raise Error("z3_mojo: unary '-' requires Int, Real, BitVec, FloatingPoint, FiniteField, or Complex sort")

    def __pos__(self) raises -> Ast:
        """Unary plus for numeric ASTs."""
        var sk = self._sort_kind()
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT or sk == SortKind.BV_SORT or sk == SortKind.FLOATING_POINT_SORT or sk == SortKind.FINITE_FIELD_SORT or sk == SortKind.COMPLEX_SORT:
            return self
        raise Error("z3_mojo: unary '+' requires numeric sort")

    def __invert__(self) raises -> Ast:
        """Logical negation (`Bool`) or bitwise NOT (`BitVec`)."""
        var sk = self._sort_kind()
        if sk == SortKind.BOOL_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_not(self._owner[].ctx, self._raw))
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvnot(self._owner[].ctx, self._raw))
        raise Error("z3_mojo: '~' requires Bool or BitVec sort")

    def __add__(self, other: Ast) raises -> Ast:
        """Addition (`Int`/`Real`/`BitVec`/`FiniteField`/`Complex`) or concatenation (`String`/`Seq`/`Re`)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvadd(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.SEQ_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_seq_concat(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        if sk == SortKind.RE_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_re_concat(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        if sk == SortKind.FINITE_FIELD_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_ff_add(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT or sk == SortKind.COMPLEX_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_add(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        raise Error("z3_mojo: '+' requires Int, Real, BitVec, FiniteField, Complex, Seq/String, or Re sort")

    def __add__(self, other: Int) raises -> Ast:
        """Add an `Int` literal coerced to the sort of `self`."""
        return self + self._coerce_int(other)

    def __radd__(self, other: Int) raises -> Ast:
        """Reflected addition with an `Int` literal on the left."""
        return self._coerce_int(other) + self

    def __add__(self, other: Integer) raises -> Ast:
        """Add an `Integer` literal coerced to the sort of `self`."""
        return self + self._coerce_integer(other)

    def __radd__(self, other: Integer) raises -> Ast:
        """Reflected addition with an `Integer` literal on the left."""
        return self._coerce_integer(other) + self

    def __add__(self, other: Rational) raises -> Ast:
        """Add a `Rational` literal coerced to the sort of `self`."""
        return self + self._coerce_rational(other)

    def __radd__(self, other: Rational) raises -> Ast:
        """Reflected addition with a `Rational` literal on the left."""
        return self._coerce_rational(other) + self

    def __add__(self, other: String) raises -> Ast:
        """Concatenate a `String` literal onto a String AST."""
        return self + self._coerce_string(other)

    def __radd__(self, other: String) raises -> Ast:
        """Reflected concatenation with a `String` literal on the left."""
        return self._coerce_string(other) + self

    def __sub__(self, other: Ast) raises -> Ast:
        """Subtraction (`Int`/`Real`/`BitVec`/`FiniteField`/`Complex`)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvsub(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.FINITE_FIELD_SORT:
            var neg = self._owner[].api[].Z3_mk_ff_neg(self._owner[].ctx, other._raw)
            var arr: List[Z3_ast] = [self._raw, neg]
            return Ast(self._owner, self._owner[].api[].Z3_mk_ff_add(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT or sk == SortKind.COMPLEX_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_sub(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        raise Error("z3_mojo: '-' requires Int, Real, BitVec, FiniteField, or Complex sort")

    def __sub__(self, other: Int) raises -> Ast:
        """Subtract an `Int` literal coerced to the sort of `self`."""
        return self - self._coerce_int(other)

    def __rsub__(self, other: Int) raises -> Ast:
        """Reflected subtraction with an `Int` literal on the left."""
        return self._coerce_int(other) - self

    def __sub__(self, other: Integer) raises -> Ast:
        """Subtract an `Integer` literal coerced to the sort of `self`."""
        return self - self._coerce_integer(other)

    def __rsub__(self, other: Integer) raises -> Ast:
        """Reflected subtraction with an `Integer` literal on the left."""
        return self._coerce_integer(other) - self

    def __sub__(self, other: Rational) raises -> Ast:
        """Subtract a `Rational` literal coerced to the sort of `self`."""
        return self - self._coerce_rational(other)

    def __rsub__(self, other: Rational) raises -> Ast:
        """Reflected subtraction with a `Rational` literal on the left."""
        return self._coerce_rational(other) - self

    def __mul__(self, other: Ast) raises -> Ast:
        """Multiplication (`Int`/`Real`/`BitVec`/`FiniteField`/`Complex`)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvmul(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.FINITE_FIELD_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_ff_mul(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT or sk == SortKind.COMPLEX_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_mul(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        raise Error("z3_mojo: '*' requires Int, Real, BitVec, FiniteField, or Complex sort")

    def __mul__(self, other: Int) raises -> Ast:
        """Multiply by an `Int` literal coerced to the sort of `self`."""
        return self * self._coerce_int(other)

    def __rmul__(self, other: Int) raises -> Ast:
        """Reflected multiplication with an `Int` literal on the left."""
        return self._coerce_int(other) * self

    def __mul__(self, other: Integer) raises -> Ast:
        """Multiply by an `Integer` literal coerced to the sort of `self`."""
        return self * self._coerce_integer(other)

    def __rmul__(self, other: Integer) raises -> Ast:
        """Reflected multiplication with an `Integer` literal on the left."""
        return self._coerce_integer(other) * self

    def __mul__(self, other: Rational) raises -> Ast:
        """Multiply by a `Rational` literal coerced to the sort of `self`."""
        return self * self._coerce_rational(other)

    def __rmul__(self, other: Rational) raises -> Ast:
        """Reflected multiplication with a `Rational` literal on the left."""
        return self._coerce_rational(other) * self

    def __truediv__(self, other: Ast) raises -> Ast:
        """Division (`Real`/`Int`/`Complex` division, or signed `BitVec` division)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvsdiv(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT or sk == SortKind.COMPLEX_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_div(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '/' requires Int, Real, Complex, or BitVec sort")

    def __truediv__(self, other: Int) raises -> Ast:
        """Divide by an `Int` literal coerced to the sort of `self`."""
        return self / self._coerce_int(other)

    def __rtruediv__(self, other: Int) raises -> Ast:
        """Reflected division with an `Int` literal on the left."""
        return self._coerce_int(other) / self

    def __truediv__(self, other: Integer) raises -> Ast:
        """Divide by an `Integer` literal coerced to the sort of `self`."""
        return self / self._coerce_integer(other)

    def __rtruediv__(self, other: Integer) raises -> Ast:
        """Reflected division with an `Integer` literal on the left."""
        return self._coerce_integer(other) / self

    def __truediv__(self, other: Rational) raises -> Ast:
        """Divide by a `Rational` literal coerced to the sort of `self`."""
        return self / self._coerce_rational(other)

    def __rtruediv__(self, other: Rational) raises -> Ast:
        """Reflected division with a `Rational` literal on the left."""
        return self._coerce_rational(other) / self

    def __floordiv__(self, other: Ast) raises -> Ast:
        """Integer division (`Int`) or signed `BitVec` division."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvsdiv(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.INT_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_div(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '//' requires Int or BitVec sort")

    def __floordiv__(self, other: Int) raises -> Ast:
        """Floor-divide by an `Int` literal coerced to the sort of `self`."""
        return self // self._coerce_int(other)

    def __rfloordiv__(self, other: Int) raises -> Ast:
        """Reflected floor division with an `Int` literal on the left."""
        return self._coerce_int(other) // self

    def __floordiv__(self, other: Integer) raises -> Ast:
        """Floor-divide by an `Integer` literal coerced to the sort of `self`."""
        return self // self._coerce_integer(other)

    def __rfloordiv__(self, other: Integer) raises -> Ast:
        """Reflected floor division with an `Integer` literal on the left."""
        return self._coerce_integer(other) // self

    def __mod__(self, other: Ast) raises -> Ast:
        """Modulo (`Int`) or signed remainder (`BitVec`)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvsrem(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.INT_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_mod(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '%' requires Int or BitVec sort")

    def __mod__(self, other: Int) raises -> Ast:
        """Modulo / signed remainder by an `Int` literal coerced to the sort of `self`."""
        return self % self._coerce_int(other)

    def __rmod__(self, other: Int) raises -> Ast:
        """Reflected modulo / signed remainder with an `Int` literal on the left."""
        return self._coerce_int(other) % self

    def __mod__(self, other: Integer) raises -> Ast:
        """Modulo / signed remainder by an `Integer` literal coerced to the sort of `self`."""
        return self % self._coerce_integer(other)

    def __rmod__(self, other: Integer) raises -> Ast:
        """Reflected modulo / signed remainder with an `Integer` literal on the left."""
        return self._coerce_integer(other) % self

    def __pow__(self, other: Ast) raises -> Ast:
        """Exponentiation (`Int` or `Real`)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_power(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '**' requires Int or Real sort")

    def __pow__(self, other: Int) raises -> Ast:
        """Raise `self` to an `Int` literal exponent."""
        return self ** self._coerce_int(other)

    def __rpow__(self, other: Int) raises -> Ast:
        """Reflected exponentiation with an `Int` literal base."""
        return self._coerce_int(other) ** self

    def __pow__(self, other: Integer) raises -> Ast:
        """Raise `self` to an `Integer` literal exponent."""
        return self ** self._coerce_integer(other)

    def __rpow__(self, other: Integer) raises -> Ast:
        """Reflected exponentiation with an `Integer` literal base."""
        return self._coerce_integer(other) ** self

    def __pow__(self, other: Rational) raises -> Ast:
        """Raise `self` to a `Rational` literal exponent."""
        return self ** self._coerce_rational(other)

    def __rpow__(self, other: Rational) raises -> Ast:
        """Reflected exponentiation with a `Rational` literal base."""
        return self._coerce_rational(other) ** self

    def __and__(self, other: Ast) raises -> Ast:
        """Logical AND (`Bool`) or bitwise AND (`BitVec`)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BOOL_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_and(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvand(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '&' requires Bool or BitVec sort")

    def __and__(self, other: Bool) raises -> Ast:
        """Logical AND with a `Bool` literal."""
        return self & self._coerce_bool(other)

    def __rand__(self, other: Bool) raises -> Ast:
        """Reflected logical AND with a `Bool` literal on the left."""
        return self._coerce_bool(other) & self

    def __and__(self, other: Int) raises -> Ast:
        """Bitwise AND with an `Int` literal coerced to the BitVec sort of `self`."""
        return self & self._coerce_int(other)

    def __rand__(self, other: Int) raises -> Ast:
        """Reflected bitwise AND with an `Int` literal on the left."""
        return self._coerce_int(other) & self

    def __and__(self, other: Integer) raises -> Ast:
        """Bitwise AND with an `Integer` literal coerced to the BitVec sort of `self`."""
        return self & self._coerce_integer(other)

    def __rand__(self, other: Integer) raises -> Ast:
        """Reflected bitwise AND with an `Integer` literal on the left."""
        return self._coerce_integer(other) & self

    def __or__(self, other: Ast) raises -> Ast:
        """Logical OR (`Bool`) or bitwise OR (`BitVec`)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BOOL_SORT:
            var arr: List[Z3_ast] = [self._raw, other._raw]
            return Ast(self._owner, self._owner[].api[].Z3_mk_or(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvor(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '|' requires Bool or BitVec sort")

    def __or__(self, other: Bool) raises -> Ast:
        """Logical OR with a `Bool` literal."""
        return self | self._coerce_bool(other)

    def __ror__(self, other: Bool) raises -> Ast:
        """Reflected logical OR with a `Bool` literal on the left."""
        return self._coerce_bool(other) | self

    def __or__(self, other: Int) raises -> Ast:
        """Bitwise OR with an `Int` literal coerced to the BitVec sort of `self`."""
        return self | self._coerce_int(other)

    def __ror__(self, other: Int) raises -> Ast:
        """Reflected bitwise OR with an `Int` literal on the left."""
        return self._coerce_int(other) | self

    def __or__(self, other: Integer) raises -> Ast:
        """Bitwise OR with an `Integer` literal coerced to the BitVec sort of `self`."""
        return self | self._coerce_integer(other)

    def __ror__(self, other: Integer) raises -> Ast:
        """Reflected bitwise OR with an `Integer` literal on the left."""
        return self._coerce_integer(other) | self

    def __xor__(self, other: Ast) raises -> Ast:
        """Logical XOR (`Bool`) or bitwise XOR (`BitVec`)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BOOL_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_xor(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvxor(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '^' requires Bool or BitVec sort")

    def __xor__(self, other: Bool) raises -> Ast:
        """Logical XOR with a `Bool` literal."""
        return self ^ self._coerce_bool(other)

    def __rxor__(self, other: Bool) raises -> Ast:
        """Reflected logical XOR with a `Bool` literal on the left."""
        return self._coerce_bool(other) ^ self

    def __xor__(self, other: Int) raises -> Ast:
        """Bitwise XOR with an `Int` literal coerced to the BitVec sort of `self`."""
        return self ^ self._coerce_int(other)

    def __rxor__(self, other: Int) raises -> Ast:
        """Reflected bitwise XOR with an `Int` literal on the left."""
        return self._coerce_int(other) ^ self

    def __xor__(self, other: Integer) raises -> Ast:
        """Bitwise XOR with an `Integer` literal coerced to the BitVec sort of `self`."""
        return self ^ self._coerce_integer(other)

    def __rxor__(self, other: Integer) raises -> Ast:
        """Reflected bitwise XOR with an `Integer` literal on the left."""
        return self._coerce_integer(other) ^ self

    def __lshift__(self, other: Ast) raises -> Ast:
        """BitVector left shift (`Z3_mk_bvshl`)."""
        self._check_same_ctx(other)
        if self._sort_kind() == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvshl(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '<<' requires BitVec sort")

    def __lshift__(self, other: Int) raises -> Ast:
        """BitVector left shift by an `Int` literal."""
        return self << self._coerce_int(other)

    def __rlshift__(self, other: Int) raises -> Ast:
        """Reflected BitVector left shift with an `Int` literal on the left."""
        return self._coerce_int(other) << self

    def __lshift__(self, other: Integer) raises -> Ast:
        """BitVector left shift by an `Integer` literal."""
        return self << self._coerce_integer(other)

    def __rlshift__(self, other: Integer) raises -> Ast:
        """Reflected BitVector left shift with an `Integer` literal on the left."""
        return self._coerce_integer(other) << self

    def __rshift__(self, other: Ast) raises -> Ast:
        """BitVector arithmetic right shift (`Z3_mk_bvashr`; use `LShR` for logical shift)."""
        self._check_same_ctx(other)
        if self._sort_kind() == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvashr(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '>>' requires BitVec sort")

    def __rshift__(self, other: Int) raises -> Ast:
        """BitVector arithmetic right shift by an `Int` literal."""
        return self >> self._coerce_int(other)

    def __rrshift__(self, other: Int) raises -> Ast:
        """Reflected BitVector arithmetic right shift with an `Int` literal on the left."""
        return self._coerce_int(other) >> self

    def __rshift__(self, other: Integer) raises -> Ast:
        """BitVector arithmetic right shift by an `Integer` literal."""
        return self >> self._coerce_integer(other)

    def __rrshift__(self, other: Integer) raises -> Ast:
        """Reflected BitVector arithmetic right shift with an `Integer` literal on the left."""
        return self._coerce_integer(other) >> self

    def __lt__(self, other: Ast) raises -> Ast:
        """Strict less-than formula (`Int`/`Real`, or signed `BitVec`; use `ULT` for unsigned)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvslt(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_lt(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '<' requires Int, Real, or BitVec sort")

    def __lt__(self, other: Int) raises -> Ast:
        """Strict less-than formula against an `Int` literal."""
        return self < self._coerce_int(other)

    def __lt__(self, other: Integer) raises -> Ast:
        """Strict less-than formula against an `Integer` literal."""
        return self < self._coerce_integer(other)

    def __lt__(self, other: Rational) raises -> Ast:
        """Strict less-than formula against a `Rational` literal."""
        return self < self._coerce_rational(other)

    def __le__(self, other: Ast) raises -> Ast:
        """Less-than-or-equal formula (`Int`/`Real`, or signed `BitVec`; use `ULE` for unsigned)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvsle(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_le(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '<=' requires Int, Real, or BitVec sort")

    def __le__(self, other: Int) raises -> Ast:
        """Less-than-or-equal formula against an `Int` literal."""
        return self <= self._coerce_int(other)

    def __le__(self, other: Integer) raises -> Ast:
        """Less-than-or-equal formula against an `Integer` literal."""
        return self <= self._coerce_integer(other)

    def __le__(self, other: Rational) raises -> Ast:
        """Less-than-or-equal formula against a `Rational` literal."""
        return self <= self._coerce_rational(other)

    def __gt__(self, other: Ast) raises -> Ast:
        """Strict greater-than formula (`Int`/`Real`, or signed `BitVec`; use `UGT` for unsigned)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvsgt(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_gt(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '>' requires Int, Real, or BitVec sort")

    def __gt__(self, other: Int) raises -> Ast:
        """Strict greater-than formula against an `Int` literal."""
        return self > self._coerce_int(other)

    def __gt__(self, other: Integer) raises -> Ast:
        """Strict greater-than formula against an `Integer` literal."""
        return self > self._coerce_integer(other)

    def __gt__(self, other: Rational) raises -> Ast:
        """Strict greater-than formula against a `Rational` literal."""
        return self > self._coerce_rational(other)

    def __ge__(self, other: Ast) raises -> Ast:
        """Greater-than-or-equal formula (`Int`/`Real`, or signed `BitVec`; use `UGE` for unsigned)."""
        self._check_same_ctx(other)
        var sk = self._sort_kind()
        if sk == SortKind.BV_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_bvsge(self._owner[].ctx, self._raw, other._raw))
        if sk == SortKind.INT_SORT or sk == SortKind.REAL_SORT:
            return Ast(self._owner, self._owner[].api[].Z3_mk_ge(self._owner[].ctx, self._raw, other._raw))
        raise Error("z3_mojo: '>=' requires Int, Real, or BitVec sort")

    def __ge__(self, other: Int) raises -> Ast:
        """Greater-than-or-equal formula against an `Int` literal."""
        return self >= self._coerce_int(other)

    def __ge__(self, other: Integer) raises -> Ast:
        """Greater-than-or-equal formula against an `Integer` literal."""
        return self >= self._coerce_integer(other)

    def __ge__(self, other: Rational) raises -> Ast:
        """Greater-than-or-equal formula against a `Rational` literal."""
        return self >= self._coerce_rational(other)

    def eq(self, other: Ast) raises -> Ast:
        """Build a Z3 equality formula `(= self other)` (keeping `==` as Mojo structural equality)."""
        self._check_same_ctx(other)
        return Ast(self._owner, self._owner[].api[].Z3_mk_eq(self._owner[].ctx, self._raw, other._raw))

    def eq(self, other: Int) raises -> Ast:
        """Build a Z3 equality formula `(= self other)` coercing `Int` literal `other`."""
        return self.eq(self._coerce_int(other))

    def eq(self, other: Integer) raises -> Ast:
        """Build a Z3 equality formula `(= self other)` coercing `Integer` literal `other`."""
        return self.eq(self._coerce_integer(other))

    def eq(self, other: Rational) raises -> Ast:
        """Build a Z3 equality formula `(= self other)` coercing `Rational` literal `other`."""
        return self.eq(self._coerce_rational(other))

    def eq(self, other: Bool) raises -> Ast:
        """Build a Z3 equality formula `(= self other)` coercing `Bool` literal `other`."""
        return self.eq(self._coerce_bool(other))

    def eq(self, other: String) raises -> Ast:
        """Build a Z3 equality formula `(= self other)` coercing `String` literal `other`."""
        return self.eq(self._coerce_string(other))

    def ne(self, other: Ast) raises -> Ast:
        """Build a Z3 disequality formula `(distinct self other)`."""
        self._check_same_ctx(other)
        var arr: List[Z3_ast] = [self._raw, other._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_distinct(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def ne(self, other: Int) raises -> Ast:
        """Build a Z3 disequality formula `(distinct self other)` coercing `Int` literal `other`."""
        return self.ne(self._coerce_int(other))

    def ne(self, other: Integer) raises -> Ast:
        """Build a Z3 disequality formula `(distinct self other)` coercing `Integer` literal `other`."""
        return self.ne(self._coerce_integer(other))

    def ne(self, other: Rational) raises -> Ast:
        """Build a Z3 disequality formula `(distinct self other)` coercing `Rational` literal `other`."""
        return self.ne(self._coerce_rational(other))

    def ne(self, other: Bool) raises -> Ast:
        """Build a Z3 disequality formula `(distinct self other)` coercing `Bool` literal `other`."""
        return self.ne(self._coerce_bool(other))

    def ne(self, other: String) raises -> Ast:
        """Build a Z3 disequality formula `(distinct self other)` coercing `String` literal `other`."""
        return self.ne(self._coerce_string(other))

    def implies(self, other: Ast) raises -> Ast:
        """Build a Z3 implication formula `(=> self other)`."""
        self._check_same_ctx(other)
        return Ast(self._owner, self._owner[].api[].Z3_mk_implies(self._owner[].ctx, self._raw, other._raw))

    def substitute(self, from_ast: Ast, to_ast: Ast) raises -> Ast:
        """Substitute `from_ast` with `to_ast` inside this AST."""
        self._check_same_ctx(from_ast)
        self._check_same_ctx(to_ast)
        var f_arr: List[Z3_ast] = [from_ast._raw]
        var t_arr: List[Z3_ast] = [to_ast._raw]
        return Ast(
            self._owner,
            self._owner[].api[].Z3_substitute(
                self._owner[].ctx, self._raw, UInt32(1), f_arr.unsafe_ptr(), t_arr.unsafe_ptr()
            ),
        )

    def substitute(self, from_asts: List[Ast], to_asts: List[Ast]) raises -> Ast:
        """Simultaneously substitute each `from_asts[i]` with `to_asts[i]`."""
        var n = len(from_asts)
        if n != len(to_asts):
            raise Error("z3_mojo: substitute requires equal-length from_asts and to_asts lists")
        var f_arr = List[Z3_ast](capacity=n)
        var t_arr = List[Z3_ast](capacity=n)
        for i in range(n):
            self._check_same_ctx(from_asts[i])
            self._check_same_ctx(to_asts[i])
            f_arr.append(from_asts[i]._raw)
            t_arr.append(to_asts[i]._raw)
        var f_ptr = f_arr.unsafe_ptr() if n > 0 else null[Z3_ast]()
        var t_ptr = t_arr.unsafe_ptr() if n > 0 else null[Z3_ast]()
        return Ast(self._owner, self._owner[].api[].Z3_substitute(self._owner[].ctx, self._raw, to_c_uint32(n), f_ptr, t_ptr))

    def __getitem__(self, index: Ast) raises -> Ast:
        """Array select `Z3_mk_select(self, index)`."""
        self._check_same_ctx(index)
        return Ast(self._owner, self._owner[].api[].Z3_mk_select(self._owner[].ctx, self._raw, index._raw))

    def __getitem__(self, index: Int) raises -> Ast:
        """Array select with `Int` index coerced to the array's domain sort."""
        var dom = self._owner[].api[].Z3_get_array_sort_domain(self._owner[].ctx, self.sort()._raw)
        var dsk = self._owner[].api[].Z3_get_sort_kind(self._owner[].ctx, dom)
        var idx_ast: Ast
        if dsk == SortKind.INT_SORT:
            idx_ast = self.ctx().mk_int(index)
        elif dsk == SortKind.REAL_SORT:
            idx_ast = self.ctx().mk_real(index)
        elif dsk == SortKind.BV_SORT:
            idx_ast = Ast(self._owner, self._owner[].api[].Z3_mk_int64(self._owner[].ctx, Int64(index), dom))
        else:
            raise Error("z3_mojo: cannot coerce Int index to this Array domain sort")
        return Ast(self._owner, self._owner[].api[].Z3_mk_select(self._owner[].ctx, self._raw, idx_ast._raw))


struct Context(Copyable, Movable):
    """Z3 logical context owning sorts, symbols, ASTs, solvers, tactics, and RCF numerals."""

    var _owner: ArcPointer[_ContextOwner]

    def __init__(out self) raises:
        """Create a new Z3 `Context` with default configuration (`Z3_mk_context`)."""
        var api = c_api()
        var cfg = api[].Z3_mk_config()
        var ctx = api[].Z3_mk_context(cfg)
        api[].Z3_del_config(cfg)
        if ctx.is_null():
            raise Error("z3_mojo: Z3_mk_context returned NULL")
        api[].Z3_set_error_handler(ctx, null[NoneType]())
        self._owner = ArcPointer(_ContextOwner(api, ctx))

    def __init__(out self, owner: ArcPointer[_ContextOwner]):
        """Share the lifetime of an existing Z3 context."""
        self._owner = owner

    def __init__(out self, *, copy: Self):
        """Copy-construct a `Context` handle sharing the same underlying Z3 context."""
        self._owner = copy._owner

    @staticmethod
    def from_config(cfg: Config) raises -> Context:
        """Create a Context from an explicit `Config`."""
        var api = c_api()
        var ctx = api[].Z3_mk_context(cfg._raw)
        if ctx.is_null():
            raise Error("z3_mojo: Z3_mk_context returned NULL")
        api[].Z3_set_error_handler(ctx, null[NoneType]())
        return Context(ArcPointer(_ContextOwner(api, ctx)))

    def version(self) raises -> String:
        """Return the full Z3 version string (`Z3_get_full_version`)."""
        return to_string(self._owner[].api[].Z3_get_full_version())

    def update_param(self, key: String, val: String) raises:
        """Update context parameter `key` to `val` (`Z3_update_param_value`)."""
        var kb = c_bytes(key)
        var vb = c_bytes(val)
        self._owner[].api[].Z3_update_param_value(self._owner[].ctx, kb.unsafe_ptr(), vb.unsafe_ptr())

    def _mk_sym(self, name: String) raises -> Z3_symbol:
        var nb = c_bytes(name)
        return self._owner[].api[].Z3_mk_string_symbol(self._owner[].ctx, nb.unsafe_ptr())

    def mk_symbol(self, name: String) raises -> Symbol:
        """Create a string `Symbol` named `name` (`Z3_mk_string_symbol`)."""
        return Symbol(self._owner, self._mk_sym(name))

    def mk_int_symbol(self, i: Int) raises -> Symbol:
        """Create an integer `Symbol` with identifier `i` (`Z3_mk_int_symbol`)."""
        return Symbol(self._owner, self._owner[].api[].Z3_mk_int_symbol(self._owner[].ctx, to_c_int32(i)))

    # ---- Core Sorts & Constants ----

    def bool_sort(self) raises -> Sort:
        """Return the `Bool` sort (`Z3_mk_bool_sort`)."""
        return Sort(self._owner, self._owner[].api[].Z3_mk_bool_sort(self._owner[].ctx))

    def int_sort(self) raises -> Sort:
        """Return the `Int` sort (`Z3_mk_int_sort`)."""
        return Sort(self._owner, self._owner[].api[].Z3_mk_int_sort(self._owner[].ctx))

    def real_sort(self) raises -> Sort:
        """Return the `Real` sort (`Z3_mk_real_sort`)."""
        return Sort(self._owner, self._owner[].api[].Z3_mk_real_sort(self._owner[].ctx))

    def string_sort(self) raises -> Sort:
        """Return the `String` sort (`Z3_mk_string_sort`)."""
        return Sort(self._owner, self._owner[].api[].Z3_mk_string_sort(self._owner[].ctx))

    def bv_sort(self, width: Int) raises -> Sort:
        """Return the `BitVec` sort of bit-width `width` (`Z3_mk_bv_sort`)."""
        return Sort(self._owner, self._owner[].api[].Z3_mk_bv_sort(self._owner[].ctx, to_c_uint32(width)))

    def array_sort(self, domain: Sort, range_: Sort) raises -> Sort:
        """Return the `Array[domain, range_]` sort (`Z3_mk_array_sort`)."""
        return Sort(self._owner, self._owner[].api[].Z3_mk_array_sort(self._owner[].ctx, domain._raw, range_._raw))

    def uninterpreted_sort(self, name: String) raises -> Sort:
        """Create an uninterpreted sort named `name` (`Z3_mk_uninterpreted_sort`)."""
        return Sort(self._owner, self._owner[].api[].Z3_mk_uninterpreted_sort(self._owner[].ctx, self._mk_sym(name)))

    def mk_func_decl(self, name: String, domain: List[Sort], range_: Sort) raises -> FuncDecl:
        """Declare a function `name: domain -> range_` (`Z3_mk_func_decl`)."""
        var dom = List[Z3_sort](capacity=len(domain))
        for i in range(len(domain)):
            dom.append(domain[i]._raw)
        var raw = self._owner[].api[].Z3_mk_func_decl(
            self._owner[].ctx, self._mk_sym(name), to_c_uint32(len(dom)), dom.unsafe_ptr(), range_._raw
        )
        return FuncDecl(self._owner, raw)

    def mk_app(self, decl: FuncDecl, args: List[Ast]) raises -> Ast:
        """Apply function declaration `decl` to `args` (`Z3_mk_app`)."""
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(
            self._owner,
            self._owner[].api[].Z3_mk_app(self._owner[].ctx, decl._raw, to_c_uint32(len(arr)), arr.unsafe_ptr()),
        )

    def mk_true(self) raises -> Ast:
        """Create the Boolean constant `true` (`Z3_mk_true`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_true(self._owner[].ctx))

    def mk_false(self) raises -> Ast:
        """Create the Boolean constant `false` (`Z3_mk_false`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_false(self._owner[].ctx))

    def mk_bool(self, val: Bool) raises -> Ast:
        """Create a Boolean literal (`true` or `false`) from `val`."""
        return self.mk_true() if val else self.mk_false()

    def mk_const(self, name: String, sort: Sort) raises -> Ast:
        """Create a constant (variable) of `sort` named `name` (`Z3_mk_const`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_const(self._owner[].ctx, self._mk_sym(name), sort._raw))

    def mk_bool_const(self, name: String) raises -> Ast:
        """Create a `Bool` constant (variable) named `name`."""
        return self.mk_const(name, self.bool_sort())

    def mk_int_const(self, name: String) raises -> Ast:
        """Create an `Int` constant (variable) named `name`."""
        return self.mk_const(name, self.int_sort())

    def mk_real_const(self, name: String) raises -> Ast:
        """Create a `Real` constant (variable) named `name`."""
        return self.mk_const(name, self.real_sort())

    def mk_bv_const(self, name: String, width: Int) raises -> Ast:
        """Create a `BitVec` constant (variable) of bit-width `width` named `name`."""
        return self.mk_const(name, self.bv_sort(width))

    def mk_int(self, val: Int) raises -> Ast:
        """Create an `Int` numeral from `Int` (`Z3_mk_int64`)."""
        var isort = self._owner[].api[].Z3_mk_int_sort(self._owner[].ctx)
        return Ast(self._owner, self._owner[].api[].Z3_mk_int64(self._owner[].ctx, Int64(val), isort))

    def mk_integer(self, val: Integer) raises -> Ast:
        """Create an arbitrary-precision `Int` numeral from `apn_mojo.Integer`."""
        var isort = self._owner[].api[].Z3_mk_int_sort(self._owner[].ctx)
        var sb = c_bytes(String(val))
        return Ast(self._owner, self._owner[].api[].Z3_mk_numeral(self._owner[].ctx, sb.unsafe_ptr(), isort))

    def mk_numeral(self, numeral: String, sort: Sort) raises -> Ast:
        """Create a numeral of `sort` parsed from string `numeral` (`Z3_mk_numeral`)."""
        var sb = c_bytes(numeral)
        return Ast(self._owner, self._owner[].api[].Z3_mk_numeral(self._owner[].ctx, sb.unsafe_ptr(), sort._raw))

    def mk_real(self, val: Int) raises -> Ast:
        """Create a `Real` numeral from `Int` (`Z3_mk_real_int64`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_real_int64(self._owner[].ctx, Int64(val), Int64(1)))

    def mk_real_frac(self, num: Int, den: Int) raises -> Ast:
        """Create a `Real` rational numeral `num / den` (`Z3_mk_real`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_real(self._owner[].ctx, to_c_int32(num), to_c_int32(den)))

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
        """Create a `BitVec` numeral of bit-width `width` from `Int`."""
        var bvs = self.bv_sort(width)
        return Ast(self._owner, self._owner[].api[].Z3_mk_int64(self._owner[].ctx, Int64(val), bvs._raw))

    # ---- Arithmetic, Relations, Boolean, BV, Arrays, Quantifiers ----

    def mk_neg(self, a: Ast) raises -> Ast:
        """Create arithmetic unary negation `(- a)` (`Z3_mk_unary_minus`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_unary_minus(self._owner[].ctx, a._raw))

    def mk_add(self, a: Ast, b: Ast) raises -> Ast:
        """Create binary arithmetic addition `(+ a b)` (`Z3_mk_add`)."""
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_add(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_add(self, args: List[Ast]) raises -> Ast:
        """Create n-ary arithmetic addition `(+ args...)` (`Z3_mk_add`)."""
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_add(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_sub(self, a: Ast, b: Ast) raises -> Ast:
        """Create binary arithmetic subtraction `(- a b)` (`Z3_mk_sub`)."""
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_sub(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_mul(self, a: Ast, b: Ast) raises -> Ast:
        """Create binary arithmetic multiplication `(* a b)` (`Z3_mk_mul`)."""
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_mul(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_mul(self, args: List[Ast]) raises -> Ast:
        """Create n-ary arithmetic multiplication `(* args...)` (`Z3_mk_mul`)."""
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_mul(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_div(self, a: Ast, b: Ast) raises -> Ast:
        """Create arithmetic division `(/ a b)` or `(div a b)` (`Z3_mk_div`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_div(self._owner[].ctx, a._raw, b._raw))

    def mk_mod(self, a: Ast, b: Ast) raises -> Ast:
        """Create integer modulo `(mod a b)` (`Z3_mk_mod`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_mod(self._owner[].ctx, a._raw, b._raw))

    def mk_rem(self, a: Ast, b: Ast) raises -> Ast:
        """Create integer remainder `(rem a b)` (`Z3_mk_rem`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_rem(self._owner[].ctx, a._raw, b._raw))

    def mk_pow(self, base: Ast, exp: Ast) raises -> Ast:
        """Create exponentiation `(^ base exp)` (`Z3_mk_power`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_power(self._owner[].ctx, base._raw, exp._raw))

    def mk_int2real(self, a: Ast) raises -> Ast:
        """Convert an `Int` AST to `Real` (`Z3_mk_int2real`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_int2real(self._owner[].ctx, a._raw))

    def mk_real2int(self, a: Ast) raises -> Ast:
        """Convert a `Real` AST to `Int` via floor (`Z3_mk_real2int`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_real2int(self._owner[].ctx, a._raw))

    def mk_is_int(self, a: Ast) raises -> Ast:
        """Create predicate asserting `Real` AST `a` is an integer (`Z3_mk_is_int`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_is_int(self._owner[].ctx, a._raw))

    def mk_eq(self, a: Ast, b: Ast) raises -> Ast:
        """Create equality formula `(= a b)` (`Z3_mk_eq`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_eq(self._owner[].ctx, a._raw, b._raw))

    def mk_distinct(self, args: List[Ast]) raises -> Ast:
        """Create pairwise-distinctness formula `(distinct args...)` (`Z3_mk_distinct`)."""
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_distinct(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_lt(self, a: Ast, b: Ast) raises -> Ast:
        """Create arithmetic less-than formula `(< a b)` (`Z3_mk_lt`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_lt(self._owner[].ctx, a._raw, b._raw))

    def mk_le(self, a: Ast, b: Ast) raises -> Ast:
        """Create arithmetic less-than-or-equal formula `(<= a b)` (`Z3_mk_le`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_le(self._owner[].ctx, a._raw, b._raw))

    def mk_gt(self, a: Ast, b: Ast) raises -> Ast:
        """Create arithmetic greater-than formula `(> a b)` (`Z3_mk_gt`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_gt(self._owner[].ctx, a._raw, b._raw))

    def mk_ge(self, a: Ast, b: Ast) raises -> Ast:
        """Create arithmetic greater-than-or-equal formula `(>= a b)` (`Z3_mk_ge`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_ge(self._owner[].ctx, a._raw, b._raw))

    def mk_not(self, a: Ast) raises -> Ast:
        """Create logical negation `(not a)` (`Z3_mk_not`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_not(self._owner[].ctx, a._raw))

    def mk_and(self, a: Ast, b: Ast) raises -> Ast:
        """Create binary logical conjunction `(and a b)` (`Z3_mk_and`)."""
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_and(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_and(self, args: List[Ast]) raises -> Ast:
        """Create n-ary logical conjunction `(and args...)` (`Z3_mk_and`)."""
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_and(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_or(self, a: Ast, b: Ast) raises -> Ast:
        """Create binary logical disjunction `(or a b)` (`Z3_mk_or`)."""
        var arr: List[Z3_ast] = [a._raw, b._raw]
        return Ast(self._owner, self._owner[].api[].Z3_mk_or(self._owner[].ctx, UInt32(2), arr.unsafe_ptr()))

    def mk_or(self, args: List[Ast]) raises -> Ast:
        """Create n-ary logical disjunction `(or args...)` (`Z3_mk_or`)."""
        var arr = List[Z3_ast](capacity=len(args))
        for i in range(len(args)):
            arr.append(args[i]._raw)
        return Ast(self._owner, self._owner[].api[].Z3_mk_or(self._owner[].ctx, to_c_uint32(len(arr)), arr.unsafe_ptr()))

    def mk_xor(self, a: Ast, b: Ast) raises -> Ast:
        """Create logical exclusive-OR `(xor a b)` (`Z3_mk_xor`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_xor(self._owner[].ctx, a._raw, b._raw))

    def mk_implies(self, a: Ast, b: Ast) raises -> Ast:
        """Create logical implication `(=> a b)` (`Z3_mk_implies`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_implies(self._owner[].ctx, a._raw, b._raw))

    def mk_iff(self, a: Ast, b: Ast) raises -> Ast:
        """Create logical equivalence `(<=> a b)` (`Z3_mk_iff`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_iff(self._owner[].ctx, a._raw, b._raw))

    def mk_ite(self, cond: Ast, then_t: Ast, else_t: Ast) raises -> Ast:
        """Create if-then-else expression `(ite cond then_t else_t)` (`Z3_mk_ite`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_ite(self._owner[].ctx, cond._raw, then_t._raw, else_t._raw))

    def mk_bvadd(self, a: Ast, b: Ast) raises -> Ast:
        """Create BitVector addition (`Z3_mk_bvadd`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvadd(self._owner[].ctx, a._raw, b._raw))

    def mk_bvsub(self, a: Ast, b: Ast) raises -> Ast:
        """Create BitVector subtraction (`Z3_mk_bvsub`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvsub(self._owner[].ctx, a._raw, b._raw))

    def mk_bvmul(self, a: Ast, b: Ast) raises -> Ast:
        """Create BitVector multiplication (`Z3_mk_bvmul`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvmul(self._owner[].ctx, a._raw, b._raw))

    def mk_bvand(self, a: Ast, b: Ast) raises -> Ast:
        """Create BitVector bitwise AND (`Z3_mk_bvand`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvand(self._owner[].ctx, a._raw, b._raw))

    def mk_bvor(self, a: Ast, b: Ast) raises -> Ast:
        """Create BitVector bitwise OR (`Z3_mk_bvor`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvor(self._owner[].ctx, a._raw, b._raw))

    def mk_bvxor(self, a: Ast, b: Ast) raises -> Ast:
        """Create BitVector bitwise XOR (`Z3_mk_bvxor`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvxor(self._owner[].ctx, a._raw, b._raw))

    def mk_bvnot(self, a: Ast) raises -> Ast:
        """Create BitVector bitwise NOT (`Z3_mk_bvnot`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvnot(self._owner[].ctx, a._raw))

    def mk_bvneg(self, a: Ast) raises -> Ast:
        """Create BitVector two's-complement negation (`Z3_mk_bvneg`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvneg(self._owner[].ctx, a._raw))

    def mk_bvult(self, a: Ast, b: Ast) raises -> Ast:
        """Create unsigned BitVector less-than (`Z3_mk_bvult`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvult(self._owner[].ctx, a._raw, b._raw))

    def mk_bvule(self, a: Ast, b: Ast) raises -> Ast:
        """Create unsigned BitVector less-than-or-equal (`Z3_mk_bvule`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvule(self._owner[].ctx, a._raw, b._raw))

    def mk_bvslt(self, a: Ast, b: Ast) raises -> Ast:
        """Create signed BitVector less-than (`Z3_mk_bvslt`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvslt(self._owner[].ctx, a._raw, b._raw))

    def mk_bvsle(self, a: Ast, b: Ast) raises -> Ast:
        """Create signed BitVector less-than-or-equal (`Z3_mk_bvsle`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_bvsle(self._owner[].ctx, a._raw, b._raw))

    def mk_concat(self, a: Ast, b: Ast) raises -> Ast:
        """Concatenate two BitVectors (`Z3_mk_concat`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_concat(self._owner[].ctx, a._raw, b._raw))

    def mk_extract(self, high: Int, low: Int, a: Ast) raises -> Ast:
        """Extract bits `[high:low]` (inclusive) from BitVector `a` (`Z3_mk_extract`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_extract(self._owner[].ctx, to_c_uint32(high), to_c_uint32(low), a._raw))

    def mk_select(self, arr: Ast, idx: Ast) raises -> Ast:
        """Create array select `(select arr idx)` (`Z3_mk_select`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_select(self._owner[].ctx, arr._raw, idx._raw))

    def mk_store(self, arr: Ast, idx: Ast, val: Ast) raises -> Ast:
        """Create array store `(store arr idx val)` (`Z3_mk_store`)."""
        return Ast(self._owner, self._owner[].api[].Z3_mk_store(self._owner[].ctx, arr._raw, idx._raw, val._raw))

    def mk_forall(self, bound_consts: List[Ast], body: Ast) raises -> Ast:
        """Create a universally quantified formula over `bound_consts` (`Z3_mk_forall_const`)."""
        var apps = List[Z3_app](capacity=len(bound_consts))
        for i in range(len(bound_consts)):
            apps.append(self._owner[].api[].Z3_to_app(self._owner[].ctx, bound_consts[i]._raw))
        var raw = self._owner[].api[].Z3_mk_forall_const(
            self._owner[].ctx, UInt32(0), to_c_uint32(len(apps)), apps.unsafe_ptr(),
            UInt32(0), null[Z3_pattern](), body._raw,
        )
        return Ast(self._owner, raw)

    def mk_exists(self, bound_consts: List[Ast], body: Ast) raises -> Ast:
        """Create an existentially quantified formula over `bound_consts` (`Z3_mk_exists_const`)."""
        var apps = List[Z3_app](capacity=len(bound_consts))
        for i in range(len(bound_consts)):
            apps.append(self._owner[].api[].Z3_to_app(self._owner[].ctx, bound_consts[i]._raw))
        var raw = self._owner[].api[].Z3_mk_exists_const(
            self._owner[].ctx, UInt32(0), to_c_uint32(len(apps)), apps.unsafe_ptr(),
            UInt32(0), null[Z3_pattern](), body._raw,
        )
        return Ast(self._owner, raw)

    # ---- Multi-out Datatype, Tuple, Enumeration, List, and String Helpers ----

    def mk_list_sort(self, name: Symbol, elem_sort: Sort) raises -> Tuple[Sort, FuncDecl, FuncDecl, FuncDecl, FuncDecl, FuncDecl, FuncDecl]:
        """Create a list sort returning `(sort, nil, is_nil, cons, is_cons, head, tail)`."""
        var nil_d = Z3_func_decl(null[NoneType]())
        var is_nil_d = Z3_func_decl(null[NoneType]())
        var cons_d = Z3_func_decl(null[NoneType]())
        var is_cons_d = Z3_func_decl(null[NoneType]())
        var head_d = Z3_func_decl(null[NoneType]())
        var tail_d = Z3_func_decl(null[NoneType]())
        var s = self._owner[].api[].Z3_mk_list_sort(
            self._owner[].ctx, name._raw, elem_sort._raw,
            Pointer(to=nil_d), Pointer(to=is_nil_d), Pointer(to=cons_d),
            Pointer(to=is_cons_d), Pointer(to=head_d), Pointer(to=tail_d),
        )
        return (
            Sort(self._owner, s),
            FuncDecl(self._owner, nil_d), FuncDecl(self._owner, is_nil_d),
            FuncDecl(self._owner, cons_d), FuncDecl(self._owner, is_cons_d),
            FuncDecl(self._owner, head_d), FuncDecl(self._owner, tail_d),
        )

    def mk_tuple_sort(self, name: Symbol, field_names: List[Symbol], field_sorts: List[Sort]) raises -> Tuple[Sort, FuncDecl, List[FuncDecl]]:
        """Create a tuple sort returning `(sort, constructor_decl, projection_decls)`."""
        if len(field_names) != len(field_sorts):
            raise Error("z3_mojo: mismatched field_names and field_sorts lengths")
        var n = len(field_names)
        var fn_arr = List[Z3_symbol](capacity=n)
        var fs_arr = List[Z3_sort](capacity=n)
        var proj_arr = List[Z3_func_decl](capacity=n)
        for i in range(n):
            fn_arr.append(field_names[i]._raw)
            fs_arr.append(field_sorts[i]._raw)
            proj_arr.append(Z3_func_decl(null[NoneType]()))
        var ctor = Z3_func_decl(null[NoneType]())
        var s = self._owner[].api[].Z3_mk_tuple_sort(
            self._owner[].ctx, name._raw, to_c_uint32(n),
            fn_arr.unsafe_ptr(), fs_arr.unsafe_ptr(), Pointer(to=ctor), proj_arr.unsafe_ptr(),
        )
        var projs = List[FuncDecl](capacity=n)
        for i in range(n):
            projs.append(FuncDecl(self._owner, proj_arr[i]))
        return (Sort(self._owner, s), FuncDecl(self._owner, ctor), projs^)

    def mk_enumeration_sort(self, name: Symbol, enum_names: List[Symbol]) raises -> Tuple[Sort, List[FuncDecl], List[FuncDecl]]:
        """Create an enumeration sort returning `(sort, const_decls, tester_decls)`."""
        var n = len(enum_names)
        var en_arr = List[Z3_symbol](capacity=n)
        var const_arr = List[Z3_func_decl](capacity=n)
        var test_arr = List[Z3_func_decl](capacity=n)
        for i in range(n):
            en_arr.append(enum_names[i]._raw)
            const_arr.append(Z3_func_decl(null[NoneType]()))
            test_arr.append(Z3_func_decl(null[NoneType]()))
        var s = self._owner[].api[].Z3_mk_enumeration_sort(
            self._owner[].ctx, name._raw, to_c_uint32(n),
            en_arr.unsafe_ptr(), const_arr.unsafe_ptr(), test_arr.unsafe_ptr(),
        )
        var consts = List[FuncDecl](capacity=n)
        var testers = List[FuncDecl](capacity=n)
        for i in range(n):
            consts.append(FuncDecl(self._owner, const_arr[i]))
            testers.append(FuncDecl(self._owner, test_arr[i]))
        return (Sort(self._owner, s), consts^, testers^)

    def mk_datatype(self, name: Symbol, constructors: List[Constructor]) raises -> Sort:
        """Create an algebraic datatype sort from a list of `Constructor`s."""
        var n = len(constructors)
        var arr = List[Z3_constructor](capacity=n)
        for i in range(n):
            arr.append(constructors[i]._raw)
        return Sort(self._owner, self._owner[].api[].Z3_mk_datatype(self._owner[].ctx, name._raw, to_c_uint32(n), arr.unsafe_ptr()))

    def mk_polymorphic_datatype(self, name: Symbol, parameters: List[Sort], constructors: List[Constructor]) raises -> Sort:
        """Create a polymorphic algebraic datatype sort."""
        var np = len(parameters)
        var nc = len(constructors)
        var parr = List[Z3_sort](capacity=np)
        for i in range(np):
            parr.append(parameters[i]._raw)
        var carr = List[Z3_constructor](capacity=nc)
        for i in range(nc):
            carr.append(constructors[i]._raw)
        return Sort(
            self._owner,
            self._owner[].api[].Z3_mk_polymorphic_datatype(
                self._owner[].ctx, name._raw, to_c_uint32(np), parr.unsafe_ptr(), to_c_uint32(nc), carr.unsafe_ptr()
            ),
        )

    def mk_datatypes(self, sort_names: List[Symbol], constructor_lists: List[ConstructorList]) raises -> List[Sort]:
        """Create mutually recursive algebraic datatype sorts."""
        if len(sort_names) != len(constructor_lists):
            raise Error("z3_mojo: mismatched sort_names and constructor_lists lengths")
        var n = len(sort_names)
        var sn_arr = List[Z3_symbol](capacity=n)
        var s_arr = List[Z3_sort](capacity=n)
        var cl_arr = List[Z3_constructor_list](capacity=n)
        for i in range(n):
            sn_arr.append(sort_names[i]._raw)
            s_arr.append(Z3_sort(null[NoneType]()))
            cl_arr.append(constructor_lists[i]._raw)
        self._owner[].api[].Z3_mk_datatypes(
            self._owner[].ctx, to_c_uint32(n), sn_arr.unsafe_ptr(), s_arr.unsafe_ptr(), cl_arr.unsafe_ptr()
        )
        var out = List[Sort](capacity=n)
        for i in range(n):
            out.append(Sort(self._owner, s_arr[i]))
        return out^

    def query_constructor(self, constr: Constructor, num_fields: Int) raises -> Tuple[FuncDecl, FuncDecl, List[FuncDecl]]:
        """Query a datatype `Constructor` returning `(constructor_decl, tester_decl, accessor_decls)`."""
        var c_decl = Z3_func_decl(null[NoneType]())
        var t_decl = Z3_func_decl(null[NoneType]())
        var acc_arr = List[Z3_func_decl](capacity=num_fields)
        for _ in range(num_fields):
            acc_arr.append(Z3_func_decl(null[NoneType]()))
        self._owner[].api[].Z3_query_constructor(
            self._owner[].ctx, constr._raw, to_c_uint32(num_fields),
            Pointer(to=c_decl), Pointer(to=t_decl), acc_arr.unsafe_ptr(),
        )
        var accs = List[FuncDecl](capacity=num_fields)
        for i in range(num_fields):
            accs.append(FuncDecl(self._owner, acc_arr[i]))
        return (FuncDecl(self._owner, c_decl), FuncDecl(self._owner, t_decl), accs^)

    def get_lstring(self, s: Ast) raises -> List[UInt8]:
        """Extract raw byte contents (preserving embedded NULs) of a Z3 string numeral."""
        var length: UInt32 = 0
        var ptr = self._owner[].api[].Z3_get_lstring(self._owner[].ctx, s._raw, Pointer(to=length))
        var out = List[UInt8](capacity=Int(length))
        if not is_null(ptr):
            for i in range(Int(length)):
                out.append(UInt8(ptr[unsafe_offset=i]))
        return out^

    def get_string_contents(self, s: Ast) raises -> List[UInt32]:
        """Extract Unicode code points of a Z3 string numeral."""
        var length = Int(self._owner[].api[].Z3_get_string_length(self._owner[].ctx, s._raw))
        var out = List[UInt32](capacity=length)
        for _ in range(length):
            out.append(UInt32(0))
        if length > 0:
            self._owner[].api[].Z3_get_string_contents(self._owner[].ctx, s._raw, to_c_uint32(length), out.unsafe_ptr())
        return out^

    # ---- RCF Numerals ----

    def mk_rcf_rational(self, val: Rational) raises -> RcfNum:
        """Create an exact Real Closed Field number from `apn_mojo.Rational` (`Z3_rcf_mk_rational`)."""
        var sb = c_bytes(String(val.numerator(), "/", val.denominator()))
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_rational(self._owner[].ctx, sb.unsafe_ptr()))

    def mk_rcf_int(self, val: Int) raises -> RcfNum:
        """Create a Real Closed Field number from a small integer (`Z3_rcf_mk_small_int`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_small_int(self._owner[].ctx, to_c_int32(val)))

    def mk_rcf_pi(self) raises -> RcfNum:
        """Create the transcendental RCF constant `pi` (`Z3_rcf_mk_pi`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_pi(self._owner[].ctx))

    def mk_rcf_e(self) raises -> RcfNum:
        """Create the transcendental RCF constant `e` (`Z3_rcf_mk_e`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_e(self._owner[].ctx))

    def mk_rcf_infinitesimal(self) raises -> RcfNum:
        """Create a fresh positive RCF infinitesimal (`Z3_rcf_mk_infinitesimal`)."""
        return RcfNum(self._owner, self._owner[].api[].Z3_rcf_mk_infinitesimal(self._owner[].ctx))

    # ---- Auto-generated Context API (FPA, BV, Strings/Regex, Sets, Algebraic, Polynomials, AST inspection, QE) ----

{auto_block("Context")}

{params_struct}

{goal_struct}

{apply_result_struct}

{tactic_struct}

{model_struct}


# ---- Safe Callback Runtime (User Propagator, OnClause, Optimize Model) ----


def _destroy_callback[T: Movable & Deinitable](state: Ptr):
    _ = OwnedPointer[T](unsafe_from_opaque_pointer=state)


struct _CallbackRegistration(Movable):
    var state: Ptr
    var destroy: def(Ptr) thin -> NoneType

    def __init__[T: Movable & Deinitable](out self, var value: T):
        var owned = OwnedPointer(value^)
        self.state = rebind[Ptr](owned^.unsafe_take_allocation().unsafe_leak())
        self.destroy = _destroy_callback[T]

    def __deinit__(deinit self):
        self.destroy(self.state)


struct _CallbackRegistry(Movable):
    var registrations: List[_CallbackRegistration]
    var error: String

    def __init__(out self):
        self.registrations = List[_CallbackRegistration]()
        self.error = String()

    def _fail(mut self, msg: String, source: StaticString = "callback"):
        if self.error.byte_length() == 0:
            self.error = "z3_mojo " + String(source) + ": " + msg

    def _check(mut self) raises:
        if self.error.byte_length() > 0:
            var msg = self.error
            self.error = String()
            raise Error(msg)


def _fn_to_ptr[T: AnyType](f: T) -> Ptr:
    comptime assert size_of[T]() == size_of[Ptr](), "callback pointer size mismatch"
    return Pointer(to=f).unsafe_bitcast[Ptr]()[]


def _cb_ast(owner: ArcPointer[_ContextOwner], raw: Ptr) raises -> Ast:
    var h = Z3_ast(raw)
    if not h.is_null():
        owner[].api[].Z3_inc_ref(owner[].ctx, h)
    return Ast(owner, h)


trait UserPropagator(Movable, Deinitable):
    """Trait for Z3 custom theory propagators (`Solver.set_propagator`).

    Override only the callbacks you enable when attaching the propagator.
    Errors raised inside any callback are captured safely and re-raised
    when `Solver.check()` returns.
    """

    def push(mut self) raises:
        """Called when Z3 pushes a new search scope."""
        pass

    def pop(mut self, num_scopes: Int) raises:
        """Called when Z3 pops `num_scopes` search scopes."""
        pass

    def on_fresh(mut self, new_ctx: Context) raises:
        """Called if Z3 spawns an internal sub-solver with a fresh `Context`."""
        pass

    def fixed(mut self, cb: SolverCallback, term: Ast, value: Ast) raises:
        """Called when a registered Boolean or BitVector `term` is fixed to `value`."""
        pass

    def final(mut self, cb: SolverCallback) raises:
        """Called on final check when all decision variables are assigned."""
        pass

    def eq(mut self, cb: SolverCallback, lhs: Ast, rhs: Ast) raises:
        """Called when two registered terms become equal in the current state."""
        pass

    def diseq(mut self, cb: SolverCallback, lhs: Ast, rhs: Ast) raises:
        """Called when two registered terms become disequal in the current state."""
        pass

    def created(mut self, cb: SolverCallback, term: Ast) raises:
        """Called when Z3 creates a term headed by a `PropagateFunction`."""
        pass

    def decide(mut self, cb: SolverCallback, term: Ast, bit_index: Int, phase: Bool) raises:
        """Called before Z3 splits on `term` (override via `cb.next_split(...)`)."""
        pass

    def on_binding(mut self, cb: SolverCallback, quantifier: Ast, instance: Ast) raises -> Bool:
        """Called when Z3 instantiates `quantifier` with `instance`; return `False` to block."""
        return True


trait ClauseHandler(Movable, Deinitable):
    """Trait for Z3 CDCL(T) clause callbacks (`Solver.register_on_clause` / `OnClause`)."""

    def on_clause(mut self, proof_hint: Optional[Ast], deps: List[Int], literals: List[Ast]) raises:
        """Called when Z3 asserts, derives, or deletes a clause."""
        ...


trait ModelHandler(Movable, Deinitable):
    """Trait for Z3 `Optimize` improving-model callbacks (`Optimize.set_on_model`)."""

    def on_model(mut self, model: Model) raises:
        """Called whenever `Optimize` discovers an improved model (borrowed for callback duration)."""
        ...


struct _PropagatorState[P: UserPropagator](Movable):
    var propagator: ArcPointer[Self.P]
    var owner: ArcPointer[_ContextOwner]
    var registry: Pointer[_CallbackRegistry, MutUntrackedOrigin]

    def __init__(
        out self,
        propagator: ArcPointer[Self.P],
        owner: ArcPointer[_ContextOwner],
        registry: Pointer[_CallbackRegistry, MutUntrackedOrigin],
    ):
        self.propagator = propagator
        self.owner = owner
        self.registry = registry


struct _OnClauseState[H: ClauseHandler](Movable):
    var handler: ArcPointer[Self.H]
    var owner: ArcPointer[_ContextOwner]
    var registry: Pointer[_CallbackRegistry, MutUntrackedOrigin]

    def __init__(
        out self,
        handler: ArcPointer[Self.H],
        owner: ArcPointer[_ContextOwner],
        registry: ArcPointer[_CallbackRegistry],
    ):
        self.handler = handler
        self.owner = owner
        self.registry = Pointer(to=registry[]).unsafe_origin_cast[MutUntrackedOrigin]()


struct _ModelHandlerState[H: ModelHandler](Movable):
    var handler: ArcPointer[Self.H]
    var model: Model
    var registry: Pointer[_CallbackRegistry, MutUntrackedOrigin]

    def __init__(
        out self,
        handler: ArcPointer[Self.H],
        var model: Model,
        registry: ArcPointer[_CallbackRegistry],
    ):
        self.handler = handler
        self.model = model^
        self.registry = Pointer(to=registry[]).unsafe_origin_cast[MutUntrackedOrigin]()


def _prop_push[P: UserPropagator](ctx: Ptr, cb: Ptr) abi("C"):
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        state[].propagator[].push()
    except e:
        state[].registry[]._fail(String(e), "propagator.push")


def _prop_pop[P: UserPropagator](ctx: Ptr, cb: Ptr, num_scopes: UInt32) abi("C"):
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        state[].propagator[].pop(Int(num_scopes))
    except e:
        state[].registry[]._fail(String(e), "propagator.pop")


def _prop_fresh[P: UserPropagator](ctx: Ptr, new_ctx: Ptr) abi("C") -> Ptr:
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    try:
        var foreign_owner = ArcPointer(_ContextOwner(state[].owner[].api, Z3_context(new_ctx), owns_ctx=False))
        var child = _CallbackRegistration(
            _PropagatorState[P](state[].propagator, foreign_owner, state[].registry)
        )
        var child_ptr = child.state
        state[].registry[].registrations.append(child^)
        if state[].registry[].error.byte_length() == 0:
            state[].propagator[].on_fresh(Context(foreign_owner))
        return child_ptr
    except e:
        state[].registry[]._fail(String(e), "propagator.fresh")
        return ctx


def _prop_fixed[P: UserPropagator](ctx: Ptr, cb: Ptr, t: Ptr, value: Ptr) abi("C"):
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        var scb = SolverCallback(state[].owner, Z3_solver_callback(cb))
        state[].propagator[].fixed(scb, _cb_ast(state[].owner, t), _cb_ast(state[].owner, value))
    except e:
        state[].registry[]._fail(String(e), "propagator.fixed")


def _prop_final[P: UserPropagator](ctx: Ptr, cb: Ptr) abi("C"):
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        var scb = SolverCallback(state[].owner, Z3_solver_callback(cb))
        state[].propagator[].final(scb)
    except e:
        state[].registry[]._fail(String(e), "propagator.final")


def _prop_eq[P: UserPropagator](ctx: Ptr, cb: Ptr, s: Ptr, t: Ptr) abi("C"):
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        var scb = SolverCallback(state[].owner, Z3_solver_callback(cb))
        state[].propagator[].eq(scb, _cb_ast(state[].owner, s), _cb_ast(state[].owner, t))
    except e:
        state[].registry[]._fail(String(e), "propagator.eq")


def _prop_diseq[P: UserPropagator](ctx: Ptr, cb: Ptr, s: Ptr, t: Ptr) abi("C"):
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        var scb = SolverCallback(state[].owner, Z3_solver_callback(cb))
        state[].propagator[].diseq(scb, _cb_ast(state[].owner, s), _cb_ast(state[].owner, t))
    except e:
        state[].registry[]._fail(String(e), "propagator.diseq")


def _prop_created[P: UserPropagator](ctx: Ptr, cb: Ptr, t: Ptr) abi("C"):
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        var scb = SolverCallback(state[].owner, Z3_solver_callback(cb))
        state[].propagator[].created(scb, _cb_ast(state[].owner, t))
    except e:
        state[].registry[]._fail(String(e), "propagator.created")


def _prop_decide[P: UserPropagator](ctx: Ptr, cb: Ptr, t: Ptr, idx: UInt32, phase: UInt8) abi("C"):
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        var scb = SolverCallback(state[].owner, Z3_solver_callback(cb))
        state[].propagator[].decide(scb, _cb_ast(state[].owner, t), Int(idx), phase != 0)
    except e:
        state[].registry[]._fail(String(e), "propagator.decide")


def _prop_on_binding[P: UserPropagator](ctx: Ptr, cb: Ptr, q: Ptr, inst: Ptr) abi("C") -> UInt8:
    var state = ctx.unsafe_bitcast[_PropagatorState[P]]()
    if state[].registry[].error.byte_length() > 0:
        return UInt8(1)
    try:
        var scb = SolverCallback(state[].owner, Z3_solver_callback(cb))
        var allow = state[].propagator[].on_binding(scb, _cb_ast(state[].owner, q), _cb_ast(state[].owner, inst))
        return UInt8(1) if allow else UInt8(0)
    except e:
        state[].registry[]._fail(String(e), "propagator.on_binding")
        return UInt8(1)


def _on_clause_trampoline[H: ClauseHandler](
    ctx: Ptr,
    proof_hint: Ptr,
    n: UInt32,
    deps: Pointer[UInt32, MutUntrackedOrigin],
    literals: Ptr,
) abi("C"):
    var state = ctx.unsafe_bitcast[_OnClauseState[H]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        var hint: Optional[Ast] = None
        if not is_null(proof_hint):
            hint = _cb_ast(state[].owner, proof_hint)
        var nd = Int(n)
        var dep_list = List[Int](capacity=nd)
        if not is_null(deps):
            for i in range(nd):
                dep_list.append(Int(deps[unsafe_offset=i]))
        var lit_list = List[Ast]()
        if not is_null(literals):
            var vec = AstVector(state[].owner, Z3_ast_vector(literals))
            lit_list = vec.to_list()
        state[].handler[].on_clause(hint, dep_list, lit_list)
    except e:
        state[].registry[]._fail(String(e), "on_clause")


def _on_model_trampoline[H: ModelHandler](ctx: Ptr) abi("C"):
    var state = ctx.unsafe_bitcast[_ModelHandlerState[H]]()
    if state[].registry[].error.byte_length() > 0:
        return
    try:
        state[].handler[].on_model(state[].model)
    except e:
        state[].registry[]._fail(String(e), "optimize.on_model")


struct Solver(Movable):
    """RAII Z3 SMT solver (`QF_NRA` / `qfnra-nlsat`, quantified `NRA`, incremental `push`/`pop`, unsat cores)."""

    var _owner: ArcPointer[_ContextOwner]
    var _raw: Z3_solver
    var _is_tactic: Bool
    var _callbacks: ArcPointer[_CallbackRegistry]

    def __init__(out self, ctx: Context) raises:
        """Create a new general-purpose Z3 `Solver` in `ctx` (`Z3_mk_solver`)."""
        self._owner = ctx._owner
        self._raw = self._owner[].api[].Z3_mk_solver(self._owner[].ctx)
        self._is_tactic = False
        self._callbacks = ArcPointer(_CallbackRegistry())
        if not self._raw.is_null():
            self._owner[].api[].{snap["handles"]["Z3_solver"]["inc_ref"]}(self._owner[].ctx, self._raw)

    def __init__(out self, owner: ArcPointer[_ContextOwner], raw: Z3_solver, is_tactic: Bool = False) raises:
        """Wrap a raw `Z3_solver` handle owned by `owner` and increment its reference count."""
        self._owner = owner
        self._raw = raw
        self._is_tactic = is_tactic
        self._callbacks = ArcPointer(_CallbackRegistry())
        if not self._raw.is_null():
            self._owner[].api[].{snap["handles"]["Z3_solver"]["inc_ref"]}(self._owner[].ctx, self._raw)

    def __deinit__(deinit self):
        """Decrement the Z3 reference count and release this `Solver` handle."""
        if not self._raw.is_null():
            self._owner[].api[].{snap["handles"]["Z3_solver"]["dec_ref"]}(self._owner[].ctx, self._raw)

    def is_null(self) -> Bool:
        """Return `True` if this `Solver` wraps a null Z3 pointer."""
        return self._raw.is_null()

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
        """Apply `params` to this solver (`Z3_solver_set_params`)."""
        self._owner[].api[].Z3_solver_set_params(self._owner[].ctx, self._raw, params._raw)

    def set_param_uint(self, key: String, val: Int) raises:
        """Set an unsigned-integer solver parameter `key` to `val`."""
        var p = Params(self._owner, self._owner[].api[].Z3_mk_params(self._owner[].ctx))
        p.set_uint(key, val)
        self.set_params(p)

    def set_param_bool(self, key: String, val: Bool) raises:
        """Set a Boolean solver parameter `key` to `val`."""
        var p = Params(self._owner, self._owner[].api[].Z3_mk_params(self._owner[].ctx))
        p.set_bool(key, val)
        self.set_params(p)

    def set_timeout_ms(self, ms: Int) raises:
        """Set the solver timeout in milliseconds."""
        self.set_param_uint("timeout", ms)

    def set_rlimit(self, limit: Int) raises:
        """Set the deterministic solver resource limit (`rlimit`)."""
        self.set_param_uint("rlimit", limit)

    def set_seed(self, seed: Int) raises:
        """Set the solver random seed (`seed` for tactic solvers, `random_seed` otherwise)."""
        if self._is_tactic:
            self.set_param_uint("seed", seed)
        else:
            self.set_param_uint("random_seed", seed)

    def set_unsat_core(self, enable: Bool = True) raises:
        """Enable or disable unsatisfiable-core generation on this solver."""
        self.set_param_bool("unsat_core", enable)

    def push(self) raises:
        """Create a backtracking scope on this solver (`Z3_solver_push`)."""
        self._owner[].api[].Z3_solver_push(self._owner[].ctx, self._raw)

    def pop(self, n: Int = 1) raises:
        """Pop `n` backtracking scopes on this solver (`Z3_solver_pop`)."""
        self._owner[].api[].Z3_solver_pop(self._owner[].ctx, self._raw, to_c_uint32(n))

    def reset(self) raises:
        """Remove all assertions and backtracking scopes from this solver (`Z3_solver_reset`)."""
        self._owner[].api[].Z3_solver_reset(self._owner[].ctx, self._raw)

    def assert_formula(self, formula: Ast) raises:
        """Assert a Boolean `formula` into this solver (`Z3_solver_assert`)."""
        self._owner[].api[].Z3_solver_assert(self._owner[].ctx, self._raw, formula._raw)

    def add(self, *formulas: Ast) raises:
        """Assert one or more formulas into this solver."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def add(self, formulas: List[Ast]) raises:
        """Assert a list of formulas into this solver."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def assert_and_track(self, formula: Ast, tracker: Ast) raises:
        """Assert `formula` tracked by Boolean constant `tracker` for unsat-core extraction (`Z3_solver_assert_and_track`)."""
        self._owner[].api[].Z3_solver_assert_and_track(self._owner[].ctx, self._raw, formula._raw, tracker._raw)

    def from_string(self, smt2: String) raises:
        """Parse and assert SMT-LIB2 commands from `smt2` into this solver (`Z3_solver_from_string`)."""
        var sb = c_bytes(smt2)
        self._owner[].api[].Z3_solver_from_string(self._owner[].ctx, self._raw, sb.unsafe_ptr())

    def to_string(self) raises -> String:
        """Format this solver's assertions as an SMT-LIB2 string (`Z3_solver_to_string`)."""
        return to_string(self._owner[].api[].Z3_solver_to_string(self._owner[].ctx, self._raw))

    def assertions(self) raises -> List[Ast]:
        """Return all formulas currently asserted in this solver (`Z3_solver_get_assertions`)."""
        var vec = self._owner[].api[].Z3_solver_get_assertions(self._owner[].ctx, self._raw)
        if vec.is_null():
            return List[Ast]()
        self._owner[].api[].{snap["handles"]["Z3_ast_vector"]["inc_ref"]}(self._owner[].ctx, vec)
        var n = Int(self._owner[].api[].Z3_ast_vector_size(self._owner[].ctx, vec))
        var out = List[Ast](capacity=n)
        for i in range(n):
            var raw = self._owner[].api[].Z3_ast_vector_get(self._owner[].ctx, vec, to_c_uint32(i))
            if not raw.is_null():
                self._owner[].api[].Z3_inc_ref(self._owner[].ctx, raw)
            out.append(Ast(self._owner, raw))
        self._owner[].api[].{snap["handles"]["Z3_ast_vector"]["dec_ref"]}(self._owner[].ctx, vec)
        return out^

    def check(self) raises -> CheckResult:
        """Check satisfiability of the asserted formulas and return `sat`, `unsat`, or `unknown` (`Z3_solver_check`)."""
        var res = self._owner[].api[].Z3_solver_check(self._owner[].ctx, self._raw)
        self._callbacks[]._check()
        return _lbool_to_check(res)

    def check_assumptions(self, assumptions: List[Ast]) raises -> CheckResult:
        """Check satisfiability under temporary Boolean `assumptions` (`Z3_solver_check_assumptions`)."""
        var arr = List[Z3_ast](capacity=len(assumptions))
        for i in range(len(assumptions)):
            arr.append(assumptions[i]._raw)
        var res = self._owner[].api[].Z3_solver_check_assumptions(
            self._owner[].ctx, self._raw, to_c_uint32(len(arr)), arr.unsafe_ptr()
        )
        self._callbacks[]._check()
        return _lbool_to_check(res)

    def set_propagator[P: UserPropagator](
        self,
        propagator: ArcPointer[P],
        *,
        fixed: Bool = False,
        final: Bool = False,
        eq: Bool = False,
        diseq: Bool = False,
        created: Bool = False,
        decide: Bool = False,
        on_binding: Bool = False,
    ) raises:
        """Attach a `UserPropagator` to this solver and register the selected Z3 callbacks."""
        var reg_ptr = Pointer(to=self._callbacks[]).unsafe_origin_cast[MutUntrackedOrigin]()
        var reg = _CallbackRegistration(_PropagatorState[P](propagator, self._owner, reg_ptr))
        var state_ptr = reg.state
        self._callbacks[].registrations.append(reg^)
        var api = self._owner[].api
        var ctx = self._owner[].ctx
        api[].Z3_solver_propagate_init(
            ctx,
            self._raw,
            state_ptr,
            _fn_to_ptr(_prop_push[P]),
            _fn_to_ptr(_prop_pop[P]),
            _fn_to_ptr(_prop_fresh[P]),
        )
        if fixed:
            api[].Z3_solver_propagate_fixed(ctx, self._raw, _fn_to_ptr(_prop_fixed[P]))
        if final:
            api[].Z3_solver_propagate_final(ctx, self._raw, _fn_to_ptr(_prop_final[P]))
        if eq:
            api[].Z3_solver_propagate_eq(ctx, self._raw, _fn_to_ptr(_prop_eq[P]))
        if diseq:
            api[].Z3_solver_propagate_diseq(ctx, self._raw, _fn_to_ptr(_prop_diseq[P]))
        if created:
            api[].Z3_solver_propagate_created(ctx, self._raw, _fn_to_ptr(_prop_created[P]))
        if decide:
            api[].Z3_solver_propagate_decide(ctx, self._raw, _fn_to_ptr(_prop_decide[P]))
        if on_binding:
            api[].Z3_solver_propagate_on_binding(ctx, self._raw, _fn_to_ptr(_prop_on_binding[P]))

    def register_on_clause[H: ClauseHandler](self, handler: ArcPointer[H]) raises:
        """Register a `ClauseHandler` called on asserted, inferred, and deleted CDCL(T) clauses (`Z3_solver_register_on_clause`)."""
        var reg = _CallbackRegistration(_OnClauseState[H](handler, self._owner, self._callbacks))
        var state_ptr = reg.state
        self._callbacks[].registrations.append(reg^)
        self._owner[].api[].Z3_solver_register_on_clause(
            self._owner[].ctx, self._raw, state_ptr, _fn_to_ptr(_on_clause_trampoline[H])
        )

    def on_clause[H: ClauseHandler](self, handler: ArcPointer[H]) raises:
        """Alias for `register_on_clause(handler)`."""
        self.register_on_clause(handler)

    def get_model(self) raises -> Optional[Model]:
        """Return the satisfying `Model` if the last `check()` returned `sat`, or `None` (`Z3_solver_get_model`)."""
        var m = self._owner[].api[].Z3_solver_get_model(self._owner[].ctx, self._raw)
        if m.is_null():
            return None
        return Model(self._owner, m)

    def model(self) raises -> Model:
        """Return the current satisfying `Model`, raising if none is available."""
        var m = self._owner[].api[].Z3_solver_get_model(self._owner[].ctx, self._raw)
        if m.is_null():
            raise Error("z3_mojo: solver has no model (check() did not return sat)")
        return Model(self._owner, m)

    def get_unsat_core(self) raises -> List[Ast]:
        """Return the unsatisfiable core of tracked assertions or assumptions (`Z3_solver_get_unsat_core`)."""
        var vec = self._owner[].api[].Z3_solver_get_unsat_core(self._owner[].ctx, self._raw)
        if vec.is_null():
            return List[Ast]()
        self._owner[].api[].{snap["handles"]["Z3_ast_vector"]["inc_ref"]}(self._owner[].ctx, vec)
        var n = Int(self._owner[].api[].Z3_ast_vector_size(self._owner[].ctx, vec))
        var out = List[Ast](capacity=n)
        for i in range(n):
            var raw = self._owner[].api[].Z3_ast_vector_get(self._owner[].ctx, vec, to_c_uint32(i))
            if not raw.is_null():
                self._owner[].api[].Z3_inc_ref(self._owner[].ctx, raw)
            out.append(Ast(self._owner, raw))
        self._owner[].api[].{snap["handles"]["Z3_ast_vector"]["dec_ref"]}(self._owner[].ctx, vec)
        return out^

    def reason_unknown(self) raises -> String:
        """Return the reason the last `check()` returned `unknown` (`Z3_solver_get_reason_unknown`)."""
        return to_string(self._owner[].api[].Z3_solver_get_reason_unknown(self._owner[].ctx, self._raw))

    def unsat_core(self) raises -> List[Ast]:
        """Python Z3 alias for `get_unsat_core()`."""
        return self.get_unsat_core()

    def to_smt2(self) raises -> String:
        """Python Z3 alias for `to_string()` (SMT-LIB2 format)."""
        return self.to_string()

    def sexpr(self) raises -> String:
        """Python Z3 alias for `to_string()`."""
        return self.to_string()

    def dimacs(self, include_names: Bool = True) raises -> String:
        """Return DIMACS CNF representation of the solver's assertions."""
        return self.to_dimacs_string(include_names)

    def help(self) raises -> String:
        """Return Z3 parameter help text for `Solver`."""
        return self.get_help()

    def param_descrs(self) raises -> ParamDescrs:
        """Return parameter descriptions (`ParamDescrs`) for `Solver`."""
        return self.get_param_descrs()

    def num_scopes(self) raises -> Int:
        """Return the number of active `push()` scopes."""
        return Int(self.get_num_scopes())

    def units(self) raises -> List[Ast]:
        """Return unit literals derived by the solver."""
        return self.get_units().to_list()

    def non_units(self) raises -> List[Ast]:
        """Return non-unit clauses in the solver."""
        return self.get_non_units().to_list()

    def trail(self) raises -> List[Ast]:
        """Return the current decision/propagation trail."""
        return self.get_trail().to_list()

    def trail_levels(self) raises -> List[UInt32]:
        """Return decision levels corresponding to `trail()`."""
        var t = self.get_trail()
        return self.get_levels(t)

    def assert_exprs(self, *formulas: Ast) raises:
        """Python Z3 alias for `add(*formulas)`."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def assert_exprs(self, formulas: List[Ast]) raises:
        """Python Z3 alias for `add(formulas)`."""
        self.add(formulas)

    def append(self, *formulas: Ast) raises:
        """Alias for `add(*formulas)` asserting formulas into this solver."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def insert(self, *formulas: Ast) raises:
        """Alias for `add(*formulas)` asserting formulas into this solver."""
        for i in range(len(formulas)):
            self.assert_formula(formulas[i])

    def solutions(self, term: Ast, max_solutions: Int = 1000) raises -> List[Ast]:
        """Enumerate up to `max_solutions` distinct satisfying values of `term`."""
        var c = Context(self._owner)
        var sub = Solver(c)
        sub.add(self.assertions())
        var out = List[Ast]()
        while len(out) < max_solutions and sub.check().is_sat():
            var m = sub.model()
            var ev = m.eval(term, model_completion=True)
            if not ev:
                break
            var val = ev.value()
            out.append(val)
            sub.assert_formula(term.ne(val))
        return out^

    def solutions(self, terms: List[Ast], max_solutions: Int = 1000) raises -> List[List[Ast]]:
        """Enumerate up to `max_solutions` distinct satisfying tuples for `terms`."""
        var c = Context(self._owner)
        var sub = Solver(c)
        sub.add(self.assertions())
        var out = List[List[Ast]]()
        var n = len(terms)
        if n == 0:
            return out^
        while len(out) < max_solutions and sub.check().is_sat():
            var m = sub.model()
            var row = List[Ast](capacity=n)
            var block = List[Ast](capacity=n)
            var ok = True
            for i in range(n):
                var ev = m.eval(terms[i], model_completion=True)
                if not ev:
                    ok = False
                    break
                var val = ev.value()
                row.append(val)
                block.append(terms[i].ne(val))
            if not ok:
                break
            out.append(row^)
            sub.assert_formula(c.mk_or(block))
        return out^

    def set(self, key: String, val: Bool) raises:
        """Set a Boolean solver parameter (Python Z3 `s.set(key, val)`)."""
        self.set_param_bool(key, val)

    def set(self, key: String, val: Int) raises:
        """Set an unsigned-integer solver parameter (Python Z3 `s.set(key, val)`)."""
        self.set_param_uint(key, val)

    def set(self, key: String, val: Float64) raises:
        """Set a floating-point solver parameter (Python Z3 `s.set(key, val)`)."""
        var p = Params.create(Context(self._owner))
        p.set_double(key, val)
        self.set_params(p)

    def set(self, key: String, val: String) raises:
        """Set a symbol solver parameter (Python Z3 `s.set(key, val)`)."""
        var p = Params.create(Context(self._owner))
        p.set_symbol(key, val)
        self.set_params(p)

    def proof(self) raises -> Optional[Ast]:
        """Return the unsatisfiability proof AST if proof generation was enabled via `Config`."""
        var p = self._owner[].api[].Z3_solver_get_proof(self._owner[].ctx, self._raw)
        if p.is_null():
            return None
        return Ast(self._owner, p)

    def statistics(self) raises -> Stats:
        """Return solver statistics for this solver."""
        return self.get_statistics()

    def consequences(self, assumptions: List[Ast], variables: List[Ast]) raises -> Tuple[CheckResult, List[Ast]]:
        """Compute implied equations/values for `variables` under `assumptions`."""
        var c = Context(self._owner)
        var a_vec = c.mk_ast_vector()
        for i in range(len(assumptions)):
            a_vec.push(assumptions[i])
        var v_vec = c.mk_ast_vector()
        for i in range(len(variables)):
            v_vec.push(variables[i])
        var out_vec = c.mk_ast_vector()
        var res = self.get_consequences(a_vec, v_vec, out_vec)
        return (_lbool_to_check(res), out_vec.to_list())

    def cube_vars(self, vars: List[Ast], backtrack_level: Int = 0) raises -> List[Ast]:
        """Generate a cube for cube-and-conquer partitioning over `vars`."""
        var c = Context(self._owner)
        var v_vec = c.mk_ast_vector()
        for i in range(len(vars)):
            v_vec.push(vars[i])
        var out_vec = self.cube(v_vec, to_c_uint32(backtrack_level))
        return out_vec.to_list()

    def get_levels(self, literals: AstVector) raises -> List[UInt32]:
        """Return decision levels for each literal in `literals`."""
        var n = Int(self._owner[].api[].Z3_ast_vector_size(self._owner[].ctx, literals._raw))
        var out = List[UInt32](capacity=n)
        for _ in range(n):
            out.append(UInt32(0))
        if n > 0:
            self._owner[].api[].Z3_solver_get_levels(self._owner[].ctx, self._raw, literals._raw, to_c_uint32(n), out.unsafe_ptr())
        return out^

    def get_implied_equalities(self, terms: List[Ast]) raises -> Tuple[CheckResult, List[UInt32]]:
        """Partition `terms` into implied equality classes under the current solver assertions."""
        var n = len(terms)
        var t_arr = List[Z3_ast](capacity=n)
        var c_arr = List[UInt32](capacity=n)
        for i in range(n):
            t_arr.append(terms[i]._raw)
            c_arr.append(UInt32(0))
        var res = self._owner[].api[].Z3_get_implied_equalities(
            self._owner[].ctx, self._raw, to_c_uint32(n), t_arr.unsafe_ptr(), c_arr.unsafe_ptr()
        )
        return (_lbool_to_check(res), c_arr^)

{auto_block("Solver")}

{optimize_struct}

{rcf_struct}

{"".join(extra_structs)}
'''
    return code, bindings


def emit_c_module(snap):
    """Emit public low-level C API module `src/z3_mojo/c.mojo` (1-to-1 `libz3` FFI layer)."""
    version = snap["z3"]["version"]
    raw_handles = ", ".join(sorted(HANDLE_STRUCTS.keys()))
    enum_names = ", ".join(sorted(info["mojo_name"] for info in snap["enums"].values()))
    return f'''# Generated by bindgen.gen_api from the Z3 {version} API snapshot. Do not edit.
# Regenerate with `pixi run generate`.
"""Low-level 1-to-1 Z3 {version} C API layer (`libz3` FFI, raw handles, and enums).

Use this module when you need direct access to raw `Z3_*` C functions (including
callbacks, user propagators, or manual `Z3_mk_context_rc` AST refcounting):

```mojo
from z3_mojo.c import c_api, Z3_context

var api = c_api()
var cfg = api[].Z3_mk_config()
var ctx = api[].Z3_mk_context(cfg)
api[].Z3_del_config(cfg)
api[].Z3_del_context(ctx)
```
"""

from ._c.raw import (
    c_api,
    CApi,
    CApiPtr,
    {raw_handles},
)
from ._c.ffi import c_bytes, to_string, null, to_c_uint32, to_c_int32
from .enums import {enum_names}
'''


def emit_init(snap, ov):
    version = snap["z3"]["version"]
    _, plans = classify_public(snap, ov)
    enum_names = ", ".join(sorted(info["mojo_name"] for info in snap["enums"].values()))
    struct_names = ", ".join(sorted(HANDLE_STRUCTS.values()))
    global_names = ["get_full_version", "get_version", "global_param_get"] + sorted(
        p["method"] for p in plans.values() if p["owner"] == "__global__"
    )
    globals_str = ", ".join(global_names)
    return f'''# Generated by bindgen.gen_api from the Z3 {version} API snapshot. Do not edit.
# Regenerate with `pixi run generate`.
"""In-process Mojo 1.3 bindings to Z3 {version} (`libz3`) with Pythonic and C APIs."""

from .api import (
    {struct_names},
    CheckResult, CHECK_SAT, CHECK_UNSAT, CHECK_UNKNOWN, sat, unsat, unknown,
    UserPropagator, ClauseHandler, ModelHandler,
    {globals_str},
)
from .callbacks import PropagateFunction, OnClause
from .enums import {enum_names}
from .pythonic import (
    BoolVar, Bools, BoolVector, IntVar, Ints, IntVector, Real, RealVar, Reals, RealVector, RealVarVector,
    BitVec, BitVecs, BitVecVector, StringVar, Strings, Array, ArrayVar, Const, Consts, Function,
    FreshBool, FreshInt, FreshReal, FreshConst, FreshFunction, Var, get_var_index,
    BoolVal, IntVal, RealVal, RatVal, Q, BitVecVal, StringVal,
    BoolSort, IntSort, RealSort, BitVecSort, StringSort, ArraySort, SeqSort, SetSort, DeclareSort,
    And, Or, Not, mk_not, Implies, Xor, If, Eq, Ne, eq, Distinct,
    Sum, Product, Abs, Sqrt, Cbrt, IsInt, AtMost, AtLeast, PbEq, PbLe, PbGe,
    ForAll, Exists, MultiPattern, prove, solve, solve_using,
    Select, Store, Update, AsArray, Map, Ext, ToReal, ToInt,
    ULT, ULE, UGT, UGE, UDiv, URem, LShR, Concat, Extract, ZeroExt, SignExt,
    Simplify, simplify, Substitute, substitute, substitute_vars, substitute_funs,
    Then, AndThen, OrElse, TryFor, With, WithParams, FailIf, When, Cond, Repeat, ParOr, ParThen, ParAndThen,
    SolverFor, SimpleSolver, parse_smt2_string, parse_smt2_file,
    set_param, set_option, get_param, reset_params, get_version_string,
    tactics, probes, tactic_description, probe_description, describe_tactics, describe_probes,
    num_simplifiers, simplifier_name, simplifier_description, help_simplify, simplify_param_descrs,
    is_app, is_app_of, is_const, is_var, is_quantifier,
    is_bool, is_true, is_false, is_int, is_real, is_arith, is_bv, is_string, is_seq, is_re, is_array, is_fp,
    is_finite_field, is_finite_set, is_complex, is_finite_domain, is_fprm,
    is_int_value, is_rational_value, is_algebraic_value, is_bv_value, is_string_value,
    is_finite_domain_value, is_fp_value, is_fprm_value,
    is_arith_sort, is_array_sort, is_bv_sort, is_complex_sort, is_finite_domain_sort, is_finite_set_sort,
    is_fp_sort, is_fprm_sort,
    is_K, is_const_array, is_as_array, is_default, is_map, get_as_array_func, get_map_func,
    is_and, is_or, is_not, is_eq, is_distinct, is_implies,
    is_add, is_sub, is_mul, is_div, is_idiv, is_mod, is_lt, is_le, is_gt, is_ge,
    is_select, is_store, is_to_real, is_to_int, is_is_int,
)
from .theories import (
    Length, Contains, PrefixOf, SuffixOf, IndexOf, LastIndexOf, SubString, SubSeq, Replace, StrToInt, IntToStr,
    StrToCode, StrFromCode, Unit, Empty, Full, AllChar, Diff, ReSort,
    SeqMap, SeqMapI, SeqFoldLeft, SeqFoldLeftI, SeqPower,
    CharSort, CharVal, CharToInt, CharToBv, CharFromBv, CharIsDigit,
    Re, InRe, Union, Intersect, Star, Plus, Option, Complement, Range, Loop,
    K, Default, Lambda, EmptySet, FullSet, SetAdd, SetDel, SetUnion, SetIntersect, SetDifference, SetComplement, IsMember, IsSubset,
    BV2Int, Int2BV, RotateLeft, RotateRight, RepeatBitVec, SRem, BVRedAnd, BVRedOr, BvNand, BvNor, BvXnor,
    BVAddNoOverflow, BVAddNoUnderflow, BVSubNoOverflow, BVSubNoUnderflow, BVMulNoOverflow, BVMulNoUnderflow, BVSDivNoOverflow, BVSNegNoOverflow,
    Float16Sort, Float32Sort, Float64Sort, Float128Sort, FloatHalf, FloatSingle, FloatDouble, FloatQuadruple, FPSort,
    RNE, RNA, RTP, RTN, RTZ, RoundNearestTiesToEven, RoundNearestTiesToAway, RoundTowardPositive, RoundTowardNegative, RoundTowardZero,
    FP, FPs, FPVal, fpFP, fpInfinity, fpZero,
    fpNaN, fpPlusInfinity, fpMinusInfinity, fpPlusZero, fpMinusZero,
    fpAdd, fpSub, fpMul, fpDiv, fpSqrt, fpFMA, fpRem, fpAbs, fpNeg, fpMin, fpMax, fpRoundToIntegral,
    fpEQ, fpNEQ, fpLT, fpLEQ, fpGT, fpGEQ,
    fpIsNaN, fpIsInf, fpIsZero, fpIsNormal, fpIsSubnormal, fpIsPositive, fpIsNegative,
    fpToReal, fpToFP, fpFPToFP, fpRealToFP, fpSignedToFP, fpUnsignedToFP, fpToFPUnsigned, fpBVToFP, fpToIEEEBV, fpToSBV, fpToUBV,
    Datatype, DatatypeField, DatatypeResult, CreateDatatypes, DeclareTypeVar, DatatypeSort, CreatePolymorphicDatatype,
    EnumSort, TupleSort, RecFunction, RecAddDefinition,
    FiniteFieldSort, FiniteFieldElem, FiniteFieldElems, FiniteFieldVal, FiniteFieldBitsum,
    FiniteDomainSort, FiniteDomainVal,
    FiniteSetSort, FiniteSetEmpty, FiniteSetSingleton, Singleton, FiniteSetUnion, FiniteSetIntersect, FiniteSetDifference,
    FiniteSetMember, FiniteSetSubset, FiniteSetSize, FiniteSetRange, FiniteSetMap, FiniteSetFilter,
    ComplexSort, Complex, Complexes, ComplexVal, RealPart, ImagPart,
    LinearOrder, PartialOrder, TreeOrder, PiecewiseLinearOrder, TransitiveClosure,
)
from ._c.raw import c_api, CApiPtr
'''


def main():
    snap = json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
    ov = config.overrides()
    api_text, bindings = emit_api(snap, ov)
    init_text = emit_init(snap, ov)
    c_text = emit_c_module(snap)
    api_path = config.PACKAGE_DIR / "api.mojo"
    init_path = config.PACKAGE_DIR / "__init__.mojo"
    c_path = config.PACKAGE_DIR / "c.mojo"
    api_path.write_text(api_text, encoding="utf-8")
    init_path.write_text(init_text, encoding="utf-8")
    c_path.write_text(c_text, encoding="utf-8")
    counts = {}
    for b in bindings.values():
        counts[b["status"]] = counts.get(b["status"], 0) + 1
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    print(f"Wrote {api_path.relative_to(config.ROOT)} and {init_path.relative_to(config.ROOT)} ({len(bindings)} C API functions: {summary})")


if __name__ == "__main__":
    main()
