"""Generate Markdown API reference pages from `api/z3-api.json` and the Mojo sources.

Produces:
  - `docs/content/reference/python-api.md` — Ported Python Z3 API (operators, traits, helpers, class methods)
  - `docs/content/reference/c-api.md`      — Low-level 1-to-1 C API (`z3_mojo.c`, all 817 `Z3_*` functions)
  - `docs/content/reference/api.md`        — Safe handle & `Context` API (29 handles, 769 C-API methods)
  - `docs/content/reference/enums.md`      — All 10 Z3 C enums and 370 C-compiler-dumped values
  - `docs/content/reference/coverage.md`   — Complete 817/817 C API accounting by header, ownership, and exclusions

Usage: python -m bindgen.gen_docs
"""

from collections import Counter, defaultdict
import json
import re

from . import config, gen_api

REF_DIR = config.ROOT / "docs" / "content" / "reference"


def _md_escape(text):
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _parse_defs_with_docs(source_text):
    """Parse top-level and member `def`/`struct`/`trait` signatures and first-line docstrings.

    Returns:
      - `members`: `{owner: [(name, signature, doc), ...]}` where top-level defs use `"__global__"`
      - `type_docs`: `{type_name: (kind, signature, doc)}` for structs and traits
      - `sections`: list of `(section_title, [(name, signature, doc), ...])` for top-level items
    """
    lines = source_text.splitlines()
    n = len(lines)
    members = defaultdict(list)
    type_docs = {}
    sections = []
    current_section = "General"
    current_owner = "__global__"
    section_items = defaultdict(list)
    section_order = ["General"]

    def _collect_sig(start_idx):
        parts = [lines[start_idx].strip()]
        idx = start_idx
        while not parts[-1].endswith(":") and idx + 1 < n:
            idx += 1
            parts.append(lines[idx].strip())
        sig = " ".join(parts)
        sig = re.sub(r"\s+", " ", sig).replace("( ", "(").replace(" )", ")").rstrip(":")
        return sig, idx

    def _collect_doc(after_idx):
        j = after_idx + 1
        while j < n and lines[j].strip() == "":
            j += 1
        if j >= n:
            return ""
        stripped = lines[j].strip()
        if not stripped.startswith('"""'):
            return ""
        if stripped.count('"""') >= 2 and len(stripped) > 3:
            return stripped[3 : stripped.index('"""', 3)].strip()
        # Multi-line docstring: return first non-empty sentence/line.
        first = stripped[3:].strip()
        if first:
            return first
        k = j + 1
        while k < n:
            s = lines[k].strip()
            if s.endswith('"""'):
                return s[:-3].strip()
            if s:
                return s
            k += 1
        return ""

    i = 0
    while i < n:
        line = lines[i]
        # Track `# ---` section banners in pythonic/theories modules.
        if (
            line.startswith("# ---")
            and i + 2 < n
            and lines[i + 1].startswith("# ")
            and lines[i + 2].startswith("# ---")
        ):
            title = lines[i + 1][2:].strip()
            current_section = title
            if title not in section_order:
                section_order.append(title)
            i += 3
            continue

        tm = re.match(r"^(struct|trait)\s+([A-Za-z]\w*)(?:\[|\()", line)
        if tm:
            kind, name = tm.group(1), tm.group(2)
            sig, end_i = _collect_sig(i)
            doc = _collect_doc(end_i)
            current_owner = name
            type_docs[name] = (kind, sig, doc)
            if not name.startswith("_"):
                section_items[current_section].append((name, sig, doc))
            i = end_i + 1
            continue

        dm = re.match(r"^def\s+([A-Za-z_]\w*)\s*(?:\[|\()", line)
        if dm:
            name = dm.group(1)
            sig, end_i = _collect_sig(i)
            doc = _collect_doc(end_i)
            current_owner = "__global__"
            if not name.startswith("_"):
                members["__global__"].append((name, sig, doc))
                section_items[current_section].append((name, sig, doc))
            i = end_i + 1
            continue

        mm = re.match(r"^    def\s+([A-Za-z_]\w*)\s*(?:\[|\()", line)
        if mm:
            name = mm.group(1)
            sig, end_i = _collect_sig(i)
            doc = _collect_doc(end_i)
            if not name.startswith("_") or (name.startswith("__") and name.endswith("__")):
                members[current_owner].append((name, sig, doc))
            i = end_i + 1
            continue

        i += 1

    for title in section_order:
        if section_items[title]:
            sections.append((title, section_items[title]))
    return members, type_docs, sections


def _parse_raw_capi_methods(raw_text):
    """Extract `{Z3_fn_name: mojo_signature}` from `struct CApi` in `src/z3_mojo/_c/raw.mojo`."""
    sigs = {}
    lines = raw_text.splitlines()
    n = len(lines)
    i = 0
    while i < n:
        m = re.match(r"^    def\s+(Z3_\w+)\s*\(", lines[i])
        if m:
            name = m.group(1)
            parts = [lines[i].strip()]
            while not parts[-1].endswith(":") and i + 1 < n:
                i += 1
                parts.append(lines[i].strip())
            sig = re.sub(r"\s+", " ", " ".join(parts)).rstrip(":")
            sigs[name] = sig
        i += 1
    return sigs


def render_python_api_md(snap, api_members, api_types, py_sections, th_sections, cb_sections):
    version = snap["z3"]["version"]
    by_owner_c = defaultdict(set)
    for fn in snap["c_functions"].values():
        pb = fn["public_binding"]
        if pb["status"] in ("auto", "manual"):
            target = pb["target"]
            if "." in target:
                owner, method = target.split(".", 1)
                by_owner_c[owner].add(method)

    # Count distinct exported helper names across pythonic, theories, callbacks.
    all_helper_names = set()
    for sec_list in (py_sections, th_sections, cb_sections):
        for _, items in sec_list:
            for name, _, _ in items:
                all_helper_names.add(name)

    lines = [
        f"<!-- Generated by bindgen.gen_docs from Z3 {version} sources. Do not edit. -->",
        "",
        f"# Ported Python Z3 API Reference (Z3 {version})",
        "",
        f"Everything in this page is re-exported at the package root (`from z3_mojo import ...`). "
        f"It mirrors official `z3-solver` {version} (`z3.z3`) with **{len(all_helper_names)}** free functions, "
        "builders, and callback helpers, operator overloading on `Ast`, `Probe`, and `RcfNum`, and Pythonic "
        "methods on every core class. For direct 1-to-1 `Context.mk_*` and handle methods, see "
        "[Safe Handle & Context API](api.md); for the raw C bindings, see [Low-Level C API](c-api.md).",
        "",
        "## Result Constants & Operators",
        "",
        "- **Check results:** `sat`, `unsat`, `unknown` (`CheckResult` values, matching `z3.sat` / `z3.unsat` / `z3.unknown`, plus `.is_sat()`, `.is_unsat()`, `.is_unknown()`).",
        "- **`Ast` operators:** `+`, `-`, `*`, `/`, `//`, `%`, `**`, unary `-`, `&`, `|`, `^`, `~`, `<<`, `>>`, `<`, `<=`, `>`, `>=`, and array indexing `arr[i]` (with automatic coercion of `Int`, `apn_mojo.Integer`, `apn_mojo.Rational`, `Bool`, and `String` literals). Structural equality stays `==` (`Equatable`); build Z3 formulas with `Eq(a, b)` / `a.eq(b)` and `Ne(a, b)` / `a.ne(b)`.",
        "- **`Probe` operators:** `<`, `<=`, `>`, `>=`, `&`, `|`, `~` (with `Float64` / `Int` thresholds).",
        "- **`RcfNum` operators:** `+`, `-`, `*`, `/`, `**`, unary `-`, `<`, `<=`, `>`, `>=`.",
        "- **Callable & indexable handles:** `f(x, y)` (`FuncDecl.__call__`), `m[x]` (`Model.__getitem__`), `len(g)` / `g[i]` (`Goal.__len__` / `__getitem__`).",
        "",
        "## Safe Callback Traits (`UserPropagator`, `ClauseHandler`, `ModelHandler`)",
        "",
        "Attach callbacks with `Solver.set_propagator`, `Solver.register_on_clause` / `OnClause`, and `Optimize.set_on_model`. "
        "Callback state is heap-pinned for the lifetime of the `Solver` or `Optimize` handle, and any Mojo `Error` raised inside "
        "a callback is captured safely and re-raised when `check()` returns. See the [Callbacks guide](../guides/callbacks.md).",
        "",
    ]

    for trait_name in ("UserPropagator", "ClauseHandler", "ModelHandler", "SolverCallback"):
        kind, sig, doc = api_types.get(trait_name, ("trait", trait_name, ""))
        lines += [
            f"### `{trait_name}`",
            "",
        ]
        if doc:
            lines += [doc, ""]
        lines += [
            "| Method | Signature | Description |",
            "|---|---|---|",
        ]
        for mname, msig, mdoc in api_members.get(trait_name, []):
            if mname.startswith("__"):
                continue
            lines.append(f"| `{mname}` | `{_md_escape(msig)}` | {_md_escape(mdoc)} |")
        lines.append("")

    lines += [
        "## Pythonic Methods on Core Classes",
        "",
        "In addition to the 1-to-1 Z3 C-API methods listed in [Safe Handle & Context API](api.md), "
        "each core handle struct provides Python Z3 constructors, aliases, and inspection methods:",
        "",
    ]

    pythonic_classes = [
        "Solver", "Optimize", "Model", "FuncInterp", "Stats",
        "Goal", "Tactic", "Probe", "Fixedpoint", "Ast", "FuncDecl", "Sort", "AstVector",
    ]
    for cls in pythonic_classes:
        c_names = by_owner_c.get(cls, set())
        rows = []
        seen_sigs = set()
        for mname, msig, mdoc in api_members.get(cls, []):
            if mname in ("__deinit__", "is_null"):
                continue
            # Include Pythonic constructors (`__init__` taking Context or name), operators,
            # and ergonomic methods not auto-generated 1-to-1 from C.
            if mname == "__init__" and "owner: ArcPointer" in msig:
                continue
            if mname == "__init__" and "copy: Self" in msig:
                continue
            if mname in c_names and mname not in (
                "check", "check_assumptions", "set_propagator", "register_on_clause", "set_on_model"
            ):
                continue
            if msig in seen_sigs:
                continue
            seen_sigs.add(msig)
            rows.append((mname, msig, mdoc))
        if not rows:
            continue
        lines += [
            f"### `{cls}` (Pythonic methods)",
            "",
            "| Method | Signature | Description |",
            "|---|---|---|",
        ]
        for mname, msig, mdoc in rows:
            lines.append(f"| `{mname}` | `{_md_escape(msig)}` | {_md_escape(mdoc)} |")
        lines.append("")

    # Free functions grouped by module & section banners.
    module_groups = [
        ("Core Constructors, Operators & Combinators (`z3_mojo.pythonic`)", py_sections),
        ("Theories: Strings, Regex, Sets, BitVectors, FPA, Datatypes, Z3 5.x (`z3_mojo.theories`)", th_sections),
        ("Callback Helpers (`z3_mojo.callbacks`)", cb_sections),
    ]
    seen_headings = set()
    for mod_title, secs in module_groups:
        lines += [f"## {mod_title}", ""]
        for sec_title, items in secs:
            heading = sec_title
            if heading.lower() in seen_headings:
                heading = f"{sec_title} ({mod_title.split(':')[0]})"
            seen_headings.add(heading.lower())
            lines += [
                f"### {heading}",
                "",
                "| Name | Signature | Description |",
                "|---|---|---|",
            ]
            for name, sig, doc in items:
                lines.append(f"| `{name}` | `{_md_escape(sig)}` | {_md_escape(doc)} |")
            lines.append("")

    return "\n".join(lines) + "\n"


def render_c_api_md(snap, raw_sigs):
    version = snap["z3"]["version"]
    funcs = snap["c_functions"]
    by_header = defaultdict(list)
    for fn_name, fn in sorted(funcs.items()):
        by_header[fn["header"]].append((fn_name, fn))

    lines = [
        f"<!-- Generated by bindgen.gen_docs from Z3 {version} (api/z3-api.json and _c/raw.mojo). Do not edit. -->",
        "",
        f"# Low-Level C API Reference (`z3_mojo.c`, Z3 {version})",
        "",
        f"`z3_mojo.c` exposes a verified 1-to-1 binding of all **{len(funcs)}** functions across Z3 {version}'s "
        "nine C headers, all **29** raw `Z3_*` handle types, all **10** enums, and low-level FFI helpers. "
        "See the [Low-level C API guide](../guides/c-api.md) for usage examples including `Z3_mk_context_rc` "
        "manual refcounting and raw callbacks.",
        "",
        "```mojo",
        "from z3_mojo.c import c_api, Z3_config, Z3_context, c_bytes, to_string, null",
        "```",
        "",
        "## Entry Point & FFI Helpers",
        "",
        "| Symbol | Role |",
        "|---|---|",
        "| `c_api() raises -> CApiPtr` | Loads `libz3` once per process and returns the cached pointer to `CApi`. |",
        "| `CApi` / `CApiPtr` | Struct holding resolved function pointers for all 817 `Z3_*` C functions; checks `Z3_get_error_code(ctx)` after context calls and raises Mojo `Error`. |",
        "| `c_bytes(s: String) raises -> List[Int8]` | Copies a Mojo `String` into a NUL-terminated C byte buffer (rejects embedded NULs). |",
        "| `to_string(p: CChars) raises -> String` | Copies a `const char*` returned by Z3 into an owned Mojo `String` (`\"\"` on NULL). |",
        "| `null[T]() -> Pointer[T, MutUntrackedOrigin]` | Constructs a typed NULL pointer for optional C parameters (such as `Z3_set_error_handler(ctx, null[NoneType]())`). |",
        "| `to_c_uint32(v: Int) raises -> UInt32` | Checked conversion to C `unsigned`. |",
        "| `to_c_int32(v: Int) raises -> Int32` | Checked conversion to C `int`. |",
        "",
        "## Raw Handle Structs (29)",
        "",
        "Every raw handle is a thin `ImplicitlyCopyable` wrapper around an opaque `Ptr` with `.is_null()` and `==` comparison:",
        "",
        "| Raw C Handle | Safe Mojo Counterpart | Ownership Policy |",
        "|---|---|---|",
    ]
    for c_h, info in sorted(snap["handles"].items()):
        sname = gen_api.HANDLE_STRUCTS[c_h]
        lines.append(f"| `{c_h}` | [`{sname}`](api.md#{sname.lower()}) | `{info['ownership']}` |")

    lines += [
        "",
        "## All 817 `Z3_*` Functions by Header",
        "",
        "Every function below is called as `api[].Z3_*(...)` after `var api = c_api()`.",
        "",
    ]

    for hdr in sorted(by_header):
        items = by_header[hdr]
        lines += [
            f"### `{hdr}` ({len(items)} functions)",
            "",
            "| C Function | Mojo `CApi` Signature | Safe Wrapper |",
            "|---|---|---|",
        ]
        for fn_name, fn in items:
            pb = fn["public_binding"]
            status = pb["status"]
            if status in ("auto", "manual"):
                safe = f"`{pb['target']}`"
            elif status == "lifecycle":
                safe = "automatic RAII"
            else:
                safe = "raw-only (`z3_mojo.c`)"
            msig = raw_sigs.get(fn_name, f"def {fn_name}(...)")
            lines.append(f"| `{fn_name}` | `{_md_escape(msig)}` | {safe} |")
        lines.append("")

    return "\n".join(lines) + "\n"


def render_api_md(snap, api_members):
    version = snap["z3"]["version"]
    by_owner = defaultdict(list)
    for fn_name, fn in sorted(snap["c_functions"].items()):
        pb = fn["public_binding"]
        if pb["status"] not in ("auto", "manual"):
            continue
        target = pb["target"]
        if "." in target:
            owner, method = target.split(".", 1)
        else:
            owner, method = "__global__", target
        by_owner[owner].append((method, fn_name, fn["header"], pb["status"]))

    sigs_by_owner = defaultdict(lambda: defaultdict(list))
    for owner, items in api_members.items():
        for mname, msig, _ in items:
            sigs_by_owner[owner][mname].append(msig)

    total_safe = sum(len(v) for v in by_owner.values())
    lines = [
        f"<!-- Generated by bindgen.gen_docs from Z3 {version} (api/z3-api.json). Do not edit. -->",
        "",
        f"# Safe Handle & Context API Reference (Z3 {version})",
        "",
        f"This reference covers all **29** safe RAII handle structs and **{total_safe}** C-API bindings "
        f"generated directly from `api/z3-api.json` for **Z3 {version}**. "
        "For Pythonic free functions, operators, and callback traits, see [Ported Python Z3 API](python-api.md). "
        "For direct 1-to-1 `Z3_*` C functions, see [Low-Level C API](c-api.md).",
        "",
        "## Handle Types & Ownership",
        "",
        "| Mojo Struct | Z3 C Handle | Ownership | Destructor / Refcount |",
        "|---|---|---|---|",
    ]
    for c_h, info in sorted(snap["handles"].items()):
        sname = gen_api.HANDLE_STRUCTS[c_h]
        own = info["ownership"]
        if own == "refcounted":
            mech = f"`{info['inc_ref']}` / `{info['dec_ref']}`"
        elif own == "explicit_del":
            mech = f"`{info['del_fn']}`"
        elif own == "context_managed":
            mech = "Owned by `Context` (`Z3_del_context`)"
        else:
            mech = "Borrowed inside Z3 callback"
        lines.append(f"| [`{sname}`](#{sname.lower()}) | `{c_h}` | `{own}` | {mech} |")

    lines += [
        "",
        "## Global Functions",
        "",
        "Re-exported at the package root (`from z3_mojo import ...`).",
        "",
        "| Function | C API | Header | Binding |",
        "|---|---|---|---|",
    ]
    for method, fn_name, hdr, status in sorted(by_owner["__global__"]):
        lines.append(f"| `{method}` | `{fn_name}` | `{hdr}` | `{status}` |")

    ordered_owners = [
        "Context", "Config", "Solver", "Model", "Optimize", "Fixedpoint",
        "Tactic", "Goal", "ApplyResult", "Probe", "Simplifier",
        "Params", "ParamDescrs", "Stats", "Ast", "Sort", "Symbol", "FuncDecl",
        "App", "Pattern", "AstVector", "AstMap", "FuncInterp", "FuncEntry",
        "ParserContext", "Constructor", "ConstructorList", "RcfNum", "SolverCallback",
    ]
    for owner in ordered_owners:
        methods = sorted(by_owner.get(owner, []))
        lines += [
            "",
            f"## `{owner}`",
            "",
        ]
        owner_sigs = sigs_by_owner.get(owner, {})
        listed_names = {m for m, _, _, _ in methods}
        extras = sorted(
            n for n in owner_sigs
            if n not in listed_names and not n.startswith("_")
        )
        if extras:
            lines.append("Pythonic & ergonomic methods: " + ", ".join(f"`{e}`" for e in extras) + " (see [Python API Reference](python-api.md)).")
            lines.append("")
        if not methods:
            lines.append("Value/handle wrapper managed by `Context`; see `Context` methods.")
            continue
        lines += [
            f"Exposes **{len(methods)}** Z3 C API bindings.",
            "",
            "| Method | C API | Header | Binding |",
            "|---|---|---|---|",
        ]
        for method, fn_name, hdr, status in methods:
            lines.append(f"| `{method}` | `{fn_name}` | `{hdr}` | `{status}` |")

    return "\n".join(lines) + "\n"


def render_enums_md(snap):
    version = snap["z3"]["version"]
    total = sum(len(info["values"]) for info in snap["enums"].values())
    lines = [
        f"<!-- Generated by bindgen.gen_docs from Z3 {version} (api/z3-api.json). Do not edit. -->",
        "",
        f"# Enums Reference (Z3 {version})",
        "",
        f"All **{len(snap['enums'])}** Z3 C enumerations (**{total}** entries) are extracted by compiling "
        "and running a probe against `z3.h`. Every enum implements `ImplicitlyCopyable`, `Equatable`, "
        "`Hashable`, and `Writable`, and is exported from both `z3_mojo` and `z3_mojo.c`.",
        "",
    ]
    for c_enum, info in sorted(snap["enums"].items()):
        mname = info["mojo_name"]
        vals = info["values"]
        lines += [
            f"## `{mname}` (`{c_enum}`)",
            "",
            f"**{len(vals)}** members.",
            "",
            "| Member | Value |",
            "|---|---:|",
        ]
        for k, v in vals.items():
            lines.append(f"| `{mname}.{k}` | `{v}` |")
        lines.append("")
    return "\n".join(lines) + "\n"


def render_coverage_md(snap):
    version = snap["z3"]["version"]
    funcs = snap["c_functions"]
    counts = Counter(f["public_binding"]["status"] for f in funcs.values())
    by_header = defaultdict(Counter)
    for f in funcs.values():
        by_header[f["header"]][f["public_binding"]["status"]] += 1

    lines = [
        f"<!-- Generated by bindgen.gen_docs from Z3 {version} (api/z3-api.json). Do not edit. -->",
        "",
        f"# C API Coverage Report (Z3 {version})",
        "",
        f"Every exported function across Z3's nine C headers is checked against `z3.h` with `cc -Werror` "
        f"and confirmed exported by `libz3` on `linux-64`, `linux-aarch64`, and `osx-arm64`.",
        "",
        "## Summary",
        "",
        "| Status | Count | Meaning |",
        "|---|---:|---|",
        f"| `auto` | **{counts['auto']}** | Generated public Mojo method or global function |",
        f"| `manual` | **{counts['manual']}** | Hand-written public wrapper (`apn_mojo`, overloads, multi-output calls, safe callbacks) |",
        f"| `lifecycle` | **{counts['lifecycle']}** | Automatic RAII `inc_ref`, `dec_ref`, `del`, or error-handler setup |",
        f"| `excluded` | **{counts['excluded']}** | Kept raw-only (callable via `from z3_mojo.c import c_api`) |",
        f"| **Total** | **{len(funcs)}** | **All {len(funcs)} bound in `z3_mojo.c`, 0 unresolved** |",
        "",
        "## Breakdown by Header",
        "",
        "| Header | Total | `auto` | `manual` | `lifecycle` | `excluded` |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for hdr in sorted(by_header):
        c = by_header[hdr]
        tot = sum(c.values())
        lines.append(f"| `{hdr}` | {tot} | {c['auto']} | {c['manual']} | {c['lifecycle']} | {c['excluded']} |")

    lines += [
        "",
        "## Explicit Raw-Only Exclusions (`bindgen/overrides.toml`)",
        "",
        "These functions are fully bound in [Low-Level C API](c-api.md) (`from z3_mojo.c import c_api`) and intentionally "
        "omitted from the safe high-level wrappers:",
        "",
        "| Z3 C Function | Reason |",
        "|---|---|",
    ]
    for name, f in sorted(funcs.items()):
        if f["public_binding"]["status"] == "excluded":
            lines.append(f"| `{name}` | {f['public_binding']['reason']} |")

    return "\n".join(lines) + "\n"


def main():
    snap = json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
    api_text = (config.PACKAGE_DIR / "api.mojo").read_text(encoding="utf-8")
    raw_text = (config.PACKAGE_DIR / "_c" / "raw.mojo").read_text(encoding="utf-8")
    py_text = (config.PACKAGE_DIR / "pythonic.mojo").read_text(encoding="utf-8")
    th_text = (config.PACKAGE_DIR / "theories.mojo").read_text(encoding="utf-8")
    cb_text = (config.PACKAGE_DIR / "callbacks.mojo").read_text(encoding="utf-8")

    api_members, api_types, _ = _parse_defs_with_docs(api_text)
    _, _, py_sections = _parse_defs_with_docs(py_text)
    _, _, th_sections = _parse_defs_with_docs(th_text)
    _, _, cb_sections = _parse_defs_with_docs(cb_text)
    raw_sigs = _parse_raw_capi_methods(raw_text)

    REF_DIR.mkdir(parents=True, exist_ok=True)
    (REF_DIR / "python-api.md").write_text(
        render_python_api_md(snap, api_members, api_types, py_sections, th_sections, cb_sections),
        encoding="utf-8",
    )
    (REF_DIR / "c-api.md").write_text(render_c_api_md(snap, raw_sigs), encoding="utf-8")
    (REF_DIR / "api.md").write_text(render_api_md(snap, api_members), encoding="utf-8")
    (REF_DIR / "enums.md").write_text(render_enums_md(snap), encoding="utf-8")
    (REF_DIR / "coverage.md").write_text(render_coverage_md(snap), encoding="utf-8")
    print(f"Wrote generated reference docs in {REF_DIR.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
