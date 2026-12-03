"""Generate src/z3_mojo/_c/raw.mojo, the 1-to-1 raw Z3 C API layer, from api/z3-api.json.

Design (matching cvc5_mojo):
  * One typed Mojo struct per Z3 opaque handle (`Z3_context`, `Z3_ast`, `Z3_sort`,
    `Z3_solver`, `Z3_model`, `Z3_rcf_num`, ...), so mixing handle kinds is a
    compile-time error.
  * One process-wide singleton `CApi` (stored via `std.ffi._get_global`) that
    loads `libz3` once and resolves every Z3 C API symbol once into a compact
    `_DLCallable` table.
  * One typed method per Z3 C API function, with C-compiler-verified ABI types:
    - C `bool` crosses as `UInt8` (0/1) for C ABI zero-extension safety.
    - Functions taking `Z3_context` as param 0 automatically check
      `Z3_get_error_code(c)` afterwards and raise `Error("z3: ...")` on error
      (except the explicit `[raw_error_skip]` destructors/error functions).

Usage: python -m bindgen.gen_raw
"""

import json
import sys

from . import c_headers, config

ORIGIN = "MutUntrackedOrigin"

SCALARS = {
    "char": ("Int8", 1, None),
    "int": ("Int32", 4, True),
    "signed": ("Int32", 4, True),
    "unsigned": ("UInt32", 4, False),
    "int64_t": ("Int64", 8, True),
    "uint64_t": ("UInt64", 8, False),
    "float": ("Float32", 4, None),
    "double": ("Float64", 8, None),
}

RESERVED = {
    "and", "as", "assert", "async", "await", "break", "case", "class", "comptime",
    "continue", "def", "del", "deinit", "elif", "else", "except", "finally", "fn",
    "for", "from", "global", "if", "import", "in", "inout", "is", "lambda", "match",
    "mut", "nonlocal", "not", "or", "out", "owned", "pass", "raise", "raises", "read",
    "ref", "return", "self", "struct", "trait", "try", "type", "var", "while", "with",
    "yield",
}

CALLABLE_RESULT = {"handle": "Ptr", "enum": "Int32", "bool": "UInt8", "void": "NoneType"}


def _split(ctype, aliases):
    """Expand Z3 string aliases and parse `(base, ptr_depth, outermost_pointee_const)`."""
    s = ctype.strip()
    for alias, target in aliases.items():
        if s == alias:
            s = target
            break
        if s.startswith(alias + " "):
            s = target + s[len(alias) :]
            break
        if s.startswith(alias + "*"):
            s = target + s[len(alias) :]
            break
    tokens = s.replace("*", " * ").split()
    depth = tokens.count("*")
    before_last = tokens[: len(tokens) - 1 - tokens[::-1].index("*")] if depth else []
    pointee_const = bool(before_last) and (
        before_last[-1] == "const" or (depth == 1 and "const" in before_last)
    )
    base = " ".join(t for t in tokens if t not in ("*", "const"))
    return base, depth, pointee_const


def _pointer(mojo, depth, param, pointee_const):
    for level in range(depth):
        if param and level == depth - 1:
            return f"Pointer[{'' if pointee_const else 'mut=True, '}{mojo}, _]"
        mojo = f"Pointer[{mojo}, {ORIGIN}]"
    return mojo


def mojo_type(ctype, c_types, enum_mojo_names, aliases, param=False):
    """Return `(mojo_type, crossing)` for a Z3 C type spelling."""
    base, depth, pointee_const = _split(ctype, aliases)
    info = c_types.get(base)
    if info is not None:
        kind = info["kind"]
        if kind == "handle":
            if depth == 0:
                return base, "handle"
            return _pointer(base, depth, param, pointee_const), "plain"
        if kind == "enum":
            mname = enum_mojo_names[base]
            if depth == 0:
                return mname, "enum"
            return _pointer("Int32", depth, param, pointee_const), "plain"
        if kind == "closure":
            return ("Ptr", "plain") if depth == 0 else (_pointer("Ptr", depth, param, pointee_const), "plain")
    if base == "bool":
        if depth == 0:
            return "Bool", "bool"
        return _pointer("UInt8", depth, param, pointee_const), "plain"
    if base == "void":
        if depth == 0:
            return "NoneType", "void"
        return _pointer("NoneType", depth, param, pointee_const), "plain"
    if base in SCALARS:
        m = SCALARS[base][0]
        if depth == 0:
            return m, "plain"
        return _pointer(m, depth, param, pointee_const), "plain"
    raise ValueError(f"unmapped Z3 C type `{ctype}` (base=`{base}`, depth={depth})")


def _identifier(name, index):
    if not name:
        return f"arg{index}"
    return name + "_" if name in RESERVED else name


def abi_check(snap):
    """Verify every scalar, bool, enum, and handle size/signedness against z3.h via cc -Werror."""
    lines = ["#include <stddef.h>", "#include <stdint.h>"]
    lines.append('_Static_assert(sizeof(bool) == 1, "bool size");')
    for ctype, (_, size, signed) in SCALARS.items():
        lines.append(f'_Static_assert(sizeof({ctype}) == {size}, "{ctype} size");')
        if signed is True:
            lines.append(f'_Static_assert((({ctype})-1) < 0, "{ctype} signed");')
        elif signed is False:
            lines.append(f'_Static_assert((({ctype})-1) > 0, "{ctype} unsigned");')
    for ename in sorted(snap["enums"]):
        lines.append(f'_Static_assert(sizeof({ename}) == 4, "{ename} size");')
    for hname in sorted(snap["handles"]):
        lines.append(f'_Static_assert(sizeof({hname}) == sizeof(void*), "{hname} pointer size");')
    c_headers.compile_check(lines, "Z3 raw ABI static_assert check")


def emit(snap, ov):
    c_types = snap["c_types"]
    enum_mojo_names = {c_enum: info["mojo_name"] for c_enum, info in snap["enums"].items()}
    aliases = {t: info["target"] for t, info in c_types.items() if info["kind"] == "alias"}
    error_skip = set(ov.get("raw_error_skip", {}).get("functions", []))
    excluded = set(ov.get("raw_exclude", {}).get("functions", {}))
    version = snap["z3"]["version"]

    enum_imports = ", ".join(sorted(enum_mojo_names.values()))
    handles = sorted(snap["handles"])

    bound = []
    for name, fn in snap["c_functions"].items():
        if name in excluded:
            continue
        ret_t, ret_cross = mojo_type(fn["returns"], c_types, enum_mojo_names, aliases, param=False)
        params = []
        used_names = set()
        for i, p in enumerate(fn["params"]):
            pt, pcross = mojo_type(p["type"], c_types, enum_mojo_names, aliases, param=True)
            pname = _identifier(p["name"], i)
            while pname in used_names:
                pname = pname + "_"
            used_names.add(pname)
            params.append((pname, pt, pcross))
        # Check error code automatically whenever param 0 is Z3_context and not in error_skip.
        check_ctx = (
            len(params) >= 1
            and params[0][1] == "Z3_context"
            and name not in error_skip
        )
        bound.append((name, ret_t, ret_cross, params, check_ctx, fn.get("deprecated", False)))

    out = [
        f"# Generated by bindgen.gen_raw from the Z3 {version} API snapshot. Do not edit.",
        "# Regenerate with `pixi run generate`.",
        f'"""The Z3 {version} C API, bound one to one ({len(bound)} functions); see bindgen/gen_raw.py.',
        "",
        "Every function is resolved once per process when `c_api()` first loads `libz3`.",
        "Methods taking a `Z3_context` automatically check `Z3_get_error_code` and raise",
        '`Error("z3: ...")` on API misuse.',
        '"""',
        "",
        "from std.ffi import OwnedDLHandle, _DLCallable, _get_global",
        "from std.memory import OwnedPointer",
        "",
        "from .ffi import Ptr, CChars, library_path, to_string, trace, is_null",
        f"from ..enums import {enum_imports}",
        "",
    ]

    for h in handles:
        out += [
            "",
            "@fieldwise_init",
            f"struct {h}(ImplicitlyCopyable, Movable, Equatable):",
            f'    """Typed opaque handle `{h}` of the Z3 C API."""',
            "",
            "    var ptr: Ptr",
            "",
            "    def __eq__(self, other: Self) -> Bool:",
            "        return self.ptr == other.ptr",
            "",
            "    def is_null(self) -> Bool:",
            "        return is_null(self.ptr)",
        ]

    out += [
        "",
        "",
        f"comptime _RawFn = _DLCallable[NoneType, {ORIGIN}]",
        f"comptime _FN_COUNT: Int = {len(bound)}",
        f'comptime _FN_NAMES: StaticString = "' + "\\n".join(name for name, *_ in bound) + '"',
        "",
        "",
        "struct CApi(Movable):",
        f'    """The loaded Z3 {version} shared library with all {len(bound)} C API functions resolved once.',
        "",
        "    Call `c_api()` to obtain the process-wide singleton pointer.",
        '    """',
        "",
        "    var _libz3: OwnedDLHandle",
        "    var _fns: List[_RawFn]",
        "",
        "    def __init__(out self) raises:",
        "        self._libz3 = OwnedDLHandle(library_path())",
        "        self._fns = List[_RawFn](capacity=_FN_COUNT)",
        '        for part in _FN_NAMES.split("\\n"):',
        "            var name = String(part)",
        "            var fn_ptr = self._libz3.get_function[NoneType](name)",
        "            self._fns.append(rebind[_RawFn](fn_ptr))",
        "",
        "    @always_inline",
        f"    def _fn[Ret: RegisterPassable](self, idx: Int) -> _DLCallable[Ret, {ORIGIN}]:",
        f"        return rebind[_DLCallable[Ret, {ORIGIN}]](self._fns.unsafe_ptr()[unsafe_offset=idx])",
    ]

    name_to_idx_ret = {
        name: (idx, CALLABLE_RESULT.get(ret_cross, ret_t))
        for idx, (name, ret_t, ret_cross, _, _, _) in enumerate(bound)
    }
    err_code_idx, err_code_ret = name_to_idx_ret["Z3_get_error_code"]
    err_msg_idx, err_msg_ret = name_to_idx_ret["Z3_get_error_msg"]

    out += [
        "",
        "    def _check(self, c: Z3_context) raises:",
        f"        var code = self._fn[{err_code_ret}]({err_code_idx})(c.ptr)",
        "        if code != ErrorCode.OK.value:",
        f"            var msg = self._fn[{err_msg_ret}]({err_msg_idx})(c.ptr, code)",
        '            raise Error("z3: " + to_string(msg))',
    ]

    for idx, (name, ret_t, ret_cross, params, check_ctx, _) in enumerate(bound):
        call_ret = CALLABLE_RESULT.get(ret_cross, ret_t)
        sig_params = ", ".join(["self"] + [f"{pn}: {pt}" for pn, pt, _ in params])
        ret_ann = "" if ret_cross == "void" else f" -> {ret_t}"
        raises_kw = " raises" if check_ctx else ""
        out += [
            "",
            f"    def {name}({sig_params}){raises_kw}{ret_ann}:",
            f'        trace("{name}")',
        ]
        call_args = []
        for pn, pt, pcross in params:
            if pcross == "handle":
                call_args.append(f"{pn}.ptr")
            elif pcross == "enum":
                call_args.append(f"{pn}.value")
            elif pcross == "bool":
                call_args.append(f"UInt8(1) if {pn} else UInt8(0)")
            else:
                call_args.append(pn)
        call_expr = f"self._fn[{call_ret}]({idx})({', '.join(call_args)})"
        if ret_cross == "void":
            out.append(f"        {call_expr}")
            if check_ctx:
                out.append(f"        self._check({params[0][0]})")
        else:
            out.append(f"        var result = {call_expr}")
            if check_ctx:
                out.append(f"        self._check({params[0][0]})")
            if ret_cross == "handle":
                out.append(f"        return {ret_t}(result)")
            elif ret_cross == "enum":
                out.append(f"        return {ret_t}(result)")
            elif ret_cross == "bool":
                out.append("        return result != 0")
            else:
                out.append("        return result")

    out += [
        "",
        "",
        "comptime CApiPtr = Pointer[CApi, MutUntrackedOrigin]",
        '"""Pointer to the process-wide `CApi` singleton."""',
        "",
        "",
        "struct _Loaded(Movable):",
        '    """The process-wide Z3 C API, or the error explaining why loading failed."""',
        "",
        "    var api: Optional[CApi]",
        "    var error: String",
        "",
        "    def __init__(out self):",
        "        try:",
        "            self.api = CApi()",
        "            self.error = String()",
        "        except e:",
        "            self.api = None",
        "            self.error = String(e)",
        "",
        "",
        "def _load() -> Optional[Ptr]:",
        "    return rebind[Ptr](OwnedPointer(_Loaded()).unsafe_take_allocation().unsafe_leak())",
        "",
        "",
        "def _unload(loaded: Optional[Ptr]):",
        "    if loaded:",
        "        _ = OwnedPointer[_Loaded](unsafe_from_opaque_pointer=loaded.value())",
        "",
        "",
        "def c_api() raises -> CApiPtr:",
        '    """Return the process-wide Z3 C API, loaded and resolved once on first use."""',
        f'    var loaded = rebind[Pointer[_Loaded, {ORIGIN}]](_get_global["z3_mojo.CApi.{version}", _load, _unload]().value())',
        "    if not loaded[].api:",
        "        raise Error(loaded[].error)",
        f"    return Pointer(to=loaded[].api.value()).unsafe_origin_cast[{ORIGIN}]()",
        "",
    ]
    return "\n".join(out), len(bound)


def main():
    snap = json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
    ov = config.overrides()
    abi_check(snap)
    text, count = emit(snap, ov)
    config.RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.RAW_FILE.write_text(text, encoding="utf-8")
    print(f"Wrote {config.RAW_FILE.relative_to(config.ROOT)} ({count}/{len(snap['c_functions'])} C functions, ABI verified)")


if __name__ == "__main__":
    main()
