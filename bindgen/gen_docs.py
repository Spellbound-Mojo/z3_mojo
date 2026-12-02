"""Generate Markdown API reference pages from `api/z3-api.json` and the Mojo sources.

Produces:
  - `docs/content/reference/python-api.md` — Pythonic API (operators, traits, helpers, class methods)
  - `docs/content/reference/c-api.md`      — Low-level 1-to-1 C API (`z3_mojo.c`, all 817 `Z3_*` functions)
  - `docs/content/reference/api.md`        — Safe handle & `Context` API (29 handles, 769 C-API methods)
  - `docs/content/reference/enums.md`      — All 10 Z3 C enums and 370 C-compiler-dumped values
  - `docs/content/reference/coverage.md`   — Complete 817/817 C API accounting by header, ownership, and exclusions

Usage: python -m bindgen.gen_docs
"""

from collections import Counter, defaultdict
import json
import re
import textwrap

from . import config, gen_api

REF_DIR = config.ROOT / "docs" / "content" / "reference"

# HTML IDs present in docs/theme/main.html and search.md; never reuse them for headings.
THEME_RESERVED_IDS = {
    "main",
    "site-nav",
    "nav-toggle",
    "theme-toggle",
    "search-query",
    "search-results",
}

# Canonical Z3 header `@name` topic order so grouped sections read logically.
Z3_GROUP_ORDER = [
    "Types",
    "Global Parameters",
    "Create configuration",
    "Context and AST Reference Counting",
    "Parameters",
    "Parameter Descriptions",
    "Symbols",
    "Sorts",
    "Constants and Applications",
    "Propositional Logic and Equality",
    "Integers and Reals",
    "Bit-vectors",
    "Arrays",
    "Sets",
    "Finite Sets",
    "Numerals",
    "Sequences and regular expressions",
    "Special relations",
    "Quantifiers",
    "Accessors",
    "Modifiers",
    "Models",
    "Interaction logging",
    "String conversion",
    "Parser interface",
    "Error Handling",
    "Miscellaneous",
    "Goals",
    "Tactics, Simplifiers and Probes",
    "Solvers",
    "Statistics",
    "AST vectors",
    "AST maps",
    "Floating-Point Arithmetic",
    "Z3-specific floating-point extensions",
    "Algebraic Numbers",
    "Polynomials",
    "Real Closed Fields",
    "Optimization facilities",
    "Fixedpoint facilities",
    "Spacer facilities",
    "General",
]
_Z3_GROUP_RANK = {g.lower(): idx for idx, g in enumerate(Z3_GROUP_ORDER)}

ORDERED_OWNERS = [
    "Context", "Config", "Solver", "Model", "Optimize", "Fixedpoint",
    "Tactic", "Goal", "ApplyResult", "Probe", "Simplifier",
    "Params", "ParamDescrs", "Stats", "Ast", "Sort", "Symbol", "FuncDecl",
    "App", "Pattern", "AstVector", "AstMap", "FuncInterp", "FuncEntry",
    "ParserContext", "Constructor", "ConstructorList", "RcfNum", "SolverCallback",
]

PYTHONIC_CLASSES = [
    "Solver", "Optimize", "Model", "FuncInterp", "Stats",
    "Goal", "Tactic", "Probe", "Fixedpoint", "Ast", "FuncDecl", "Sort", "AstVector", "RcfNum",
]

OPERATOR_DUNDER_CLASSES = {"Ast", "Probe", "RcfNum", "Goal"}
OPERATOR_DUNDERS = {
    "__neg__", "__pos__", "__invert__",
    "__add__", "__radd__", "__sub__", "__rsub__",
    "__mul__", "__rmul__", "__truediv__", "__rtruediv__",
    "__floordiv__", "__rfloordiv__", "__mod__", "__rmod__",
    "__pow__", "__rpow__",
    "__and__", "__rand__", "__or__", "__ror__", "__xor__", "__rxor__",
    "__lshift__", "__rlshift__", "__rshift__", "__rrshift__",
    "__lt__", "__le__", "__gt__", "__ge__",
    "__eq__", "__ne__", "__len__", "__getitem__",
}

# Concise, verified Mojo 1.2 usage snippets for python-api.md sections.
PYTHON_SECTION_SNIPPETS = {
    "Variables, constants, and function declarations": """\
var ctx = Context()
var x = IntVar("x", ctx)
var y = Real("y", ctx)
var f = Function("f", IntSort(ctx), IntSort(ctx))""",
    "Logical combinators, equality, and arithmetic aggregates": """\
var s = Solver(ctx)
s.add(And(x > 0, y > 0), Or(Eq(x + y, 10), Ne(x, y)))
var cond = If(x > 5, x - 5, IntVal(0, ctx))""",
    "Quantifiers, patterns, weights, and one-shot prove / solve": """\
var f = Function("f", IntSort(ctx), IntSort(ctx))
var x = IntVar("x", ctx)
var ax = ForAll([x], f(x) >= x, patterns=[MultiPattern([f(x)])], weight=1)
var res = prove(Implies(ax, f(IntVal(10, ctx)) >= 10))""",
    "Arrays, numeric conversions, and unsigned / structural BitVector operations": """\
var a = BitVec("a", 8, ctx)
var arr = Store(K(IntSort(ctx), IntVal(0, ctx)), 3, 42)
var ok = And(ULE(a, BitVecVal(100, 8, ctx)), Eq(Select(arr, 3), 42))""",
    "Tactic & Probe combinators and solver / SMT-LIB2 shortcuts": """\
var is_qfnra = Probe("is-qfnra", ctx)
var pipe = Then(Tactic("simplify", ctx), When(is_qfnra > 0, Tactic("qfnra-nlsat", ctx)))
var s = pipe.solver()""",
    "Strings and regular expressions": """\
var code = StringVar("code", ctx)
var pat = Concat(Re("INV-", ctx), Loop(Range("0", "9", ctx), 4, 4))
var s = Solver(ctx)
s.add(InRe(code, pat), Eq(Length(code), 8))""",
    "Arrays and Sets": """\
var idx = IntVar("idx", ctx)
var base = Store(K(IntSort(ctx), IntVal(0, ctx)), 7, 99)
var shifted = Lambda(idx, base[idx] + 1)
var u = SetUnion(SetAdd(EmptySet(IntSort(ctx)), IntVal(1, ctx)), EmptySet(IntSort(ctx)))""",
    "BitVector extras and overflow / underflow predicates": """\
var a = BitVec("a", 8, ctx)
var b = BitVec("b", 8, ctx)
var s = Solver(ctx)
s.add(ULE(a, BitVecVal(100, 8, ctx)), ULE(b, BitVecVal(100, 8, ctx)), Not(BVAddNoOverflow(a, b, False)))""",
    "IEEE-754 Floating-Point Arithmetic (FPA)": """\
var f32 = Float32Sort(ctx)
var rm = RNE(ctx)
var a = FP("a", f32)
var b = FP("b", f32)
var sum_ab = fpAdd(rm, a, b)""",
    "Algebraic Datatypes, EnumSort, TupleSort, and Recursive Functions": """\
var pair_dt = Datatype("IntPair", ctx)
pair_dt.declare("mk_pair", [DatatypeField.of("fst", IntSort(ctx)), DatatypeField.of("snd", IntSort(ctx))])
var res = CreateDatatypes([pair_dt])[0]
var mk_pair = res.constructor("mk_pair")""",
    "Finite Fields (GF(p))": """\
var gf17 = FiniteFieldSort(17, ctx)
var fx = FiniteFieldElem("fx", gf17)
var s = SolverFor("QF_FF", ctx)
s.add(Eq(fx * fx, FiniteFieldVal(2, gf17)))""",
    "Finite Sets (with exact cardinality)": """\
var u = FiniteSetUnion(Singleton(IntVal(1, ctx)), Singleton(IntVal(2, ctx)))
var s = Solver(ctx)
s.add(FiniteSetMember(IntVal(2, ctx), u), Eq(FiniteSetSize(u), 2))""",
    "General": """\
var s = SimpleSolver(ctx)
var counter = ArcPointer(MyClauseHandler())
OnClause(s, counter)""",
}

PYTHON_CLASS_SNIPPETS = {
    "Solver": """\
var ctx = Context()
var s = Solver(ctx)
var x = IntVar("x", ctx)
s.add(x > 0, x < 10)
if s.check() == sat:
    print(s.model()[x].value())""",
    "Optimize": """\
var opt = Optimize(ctx)
var x = IntVar("x", ctx)
opt.add(x >= 0, x <= 10)
var obj = opt.maximize(x)
if opt.check() == sat:
    print("max =", opt.upper(obj))""",
}

# Concise, verified Mojo 1.2 usage snippets for key handles in api.md.
API_HANDLE_SNIPPETS = {
    "Context": """\
var ctx = Context()
var x = ctx.mk_int_const("x")
var f = ctx.mk_eq(ctx.mk_add(x, ctx.mk_int(1)), ctx.mk_int(5))""",
    "Solver": """\
var s = Solver.for_logic(ctx, "QF_LIA")
s.assert_formula(ctx.mk_gt(x, ctx.mk_int(0)))
if s.check().is_sat():
    var m = s.get_model().value()""",
    "Model": """\
var m = s.get_model().value()
var val = m.eval(x, model_completion=True).value()
print("x =", val)""",
    "Optimize": """\
var opt = Optimize.create(ctx)
opt.assert_formula(ctx.mk_le(x, ctx.mk_int(10)))
var obj = opt.maximize(x)
if opt.check().is_sat():
    print("upper =", opt.get_upper(obj))""",
    "Goal": """\
var g = Goal(ctx)
g.assert_formula(ctx.mk_lt(ctx.mk_mul(x, x), ctx.mk_int(0)))
var res = Tactic.create(ctx, "simplify").apply(g)""",
    "Tactic": """\
var tac = Tactic.create(ctx, "simplify").and_then(Tactic.create(ctx, "qfnra-nlsat"))
var s = tac.to_solver()""",
    "Fixedpoint": """\
var fp = Fixedpoint(ctx)
fp.register_relation(reach)
fp.add_rule(rule, "step")
var ans = fp.query(goal)""",
    "RcfNum": """\
var coeffs: List[RcfNum] = [ctx.mk_rcf_int(-2), ctx.mk_rcf_int(0), ctx.mk_rcf_int(1)]
var roots = RcfNum.mk_roots(ctx, coeffs)
print("sqrt(2) ~=", roots[1].to_decimal(10))""",
}

# Everyday quick-jump lists for api.md handles (only entries that exist are rendered).
API_COMMON_METHODS = {
    "Context": [
        ("int_sort", "Create the integer sort `Int`"),
        ("real_sort", "Create the real sort `Real`"),
        ("bool_sort", "Create the Boolean sort `Bool`"),
        ("bv_sort", "Create a fixed-width bit-vector sort"),
        ("string_sort", "Create the Unicode string sort"),
        ("mk_int_const", "Create a named integer constant (ergonomic helper)"),
        ("mk_real_const", "Create a named real constant (ergonomic helper)"),
        ("mk_const", "Create a named constant of any `Sort`"),
        ("mk_add", "Build an arithmetic sum"),
        ("mk_and", "Build a Boolean conjunction"),
        ("mk_eq", "Build an equality formula"),
        ("mk_ite", "Build an if-then-else expression"),
        ("mk_forall", "Build a universally quantified formula"),
        ("mk_bvadd", "Build bit-vector addition"),
        ("mk_select", "Read an element from an array"),
        ("mk_store", "Return an updated array with one index overwritten"),
        ("mk_seq_concat", "Concatenate strings or sequences"),
    ],
    "Solver": [
        ("for_logic", "Create a solver specialized for an SMT-LIB2 logic (e.g. `QF_LIA`)"),
        ("assert_formula", "Assert a Boolean constraint into the solver"),
        ("assert_and_track", "Assert a constraint tracked by an indicator literal for unsat cores"),
        ("check", "Check satisfiability of the asserted constraints"),
        ("check_assumptions", "Check satisfiability under temporary assumption literals"),
        ("get_model", "Retrieve the satisfying `Model` after `check()` returns `sat`"),
        ("get_unsat_core", "Retrieve the minimal failing subset of assumptions/tracked literals"),
        ("push", "Create a backtracking scope"),
        ("pop", "Backtrack one or more scopes"),
        ("reset", "Remove all assertions from the solver"),
        ("set_params", "Configure solver options via `Params`"),
        ("set_propagator", "Attach a safe `UserPropagator` callback"),
    ],
    "Optimize": [
        ("create", "Create a new optimization context"),
        ("assert_formula", "Assert a hard constraint"),
        ("assert_soft", "Assert a weighted soft constraint (MaxSMT)"),
        ("maximize", "Register an objective to maximize"),
        ("minimize", "Register an objective to minimize"),
        ("check", "Solve hard constraints and optimize all registered objectives"),
        ("get_model", "Retrieve the optimal `Model`"),
        ("get_lower", "Get the proven lower bound for an objective handle"),
        ("get_upper", "Get the proven upper bound for an objective handle"),
        ("push", "Create a backtracking scope"),
        ("pop", "Backtrack one scope"),
        ("set_on_model", "Register a `ModelHandler` callback invoked on improving models"),
    ],
    "Model": [
        ("eval", "Evaluate an AST expression in the model (with optional completion)"),
        ("get_const_interp", "Look up the interpretation of a constant `FuncDecl`"),
        ("get_func_interp", "Look up the `FuncInterp` table of an uninterpreted function"),
        ("const_decl", "Get the `i`-th constant declaration interpreted in the model"),
        ("num_consts", "Number of constant declarations in the model"),
        ("has_interp", "Check whether the model assigns an interpretation to a declaration"),
        ("to_string", "Format the model as a human-readable string"),
        ("translate", "Translate the model into another `Context`"),
    ],
}

# High-traffic C API topic groups surfaced at the top of c-api.md.
C_API_COMMON_GROUPS = [
    "Sorts",
    "Constants and Applications",
    "Propositional Logic and Equality",
    "Integers and Reals",
    "Bit-vectors",
    "Arrays",
    "Sequences and regular expressions",
    "Quantifiers",
    "Solvers",
    "Models",
    "Goals",
    "Tactics, Simplifiers and Probes",
    "Optimization facilities",
    "Floating-Point Arithmetic",
    "Fixedpoint facilities",
    "Real Closed Fields",
    "Algebraic Numbers",
]


def _md_escape(text):
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _slugify(text):
    slug = re.sub(r"[^a-z0-9_-]+", "-", text.lower())
    # Avoid double underscores (`__init__`) or `-_` / `_-` boundaries, which
    # Python-Markdown's emphasis parser would interpret inside `{ #id }` attr_lists.
    slug = re.sub(r"_+", "_", slug)
    slug = re.sub(r"-_+|_+-", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-_")
    return slug or "section"


class AnchorRegistry:
    """Guarantees every heading/symbol anchor on a Markdown page is unique."""

    def __init__(self, reserved=None):
        self._used = set(THEME_RESERVED_IDS)
        if reserved:
            self._used.update(reserved)

    def claim(self, preferred):
        base = _slugify(preferred)
        if base not in self._used:
            self._used.add(base)
            return base
        idx = 2
        while f"{base}-{idx}" in self._used:
            idx += 1
        chosen = f"{base}-{idx}"
        self._used.add(chosen)
        return chosen


def _sort_groups(group_names):
    def key(name):
        norm = (name or "General").strip()
        low = norm.lower()
        if low in _Z3_GROUP_RANK:
            return (0, _Z3_GROUP_RANK[low], low)
        return (1, 0, low)

    return sorted(group_names, key=key)


def _header_sort_key(hdr):
    # Put core `z3_api.h` first, followed by specialized headers alphabetically.
    return (0 if hdr == "z3_api.h" else 1, hdr)


def _build_c_anchors(snap):
    """Deterministic `Z3_fn_name -> #anchor` map for `c-api.md`."""
    reg = AnchorRegistry()
    anchors = {}
    for fn_name in sorted(snap["c_functions"]):
        anchors[fn_name] = reg.claim(fn_name.lower())
    return anchors


def _build_api_anchors(snap):
    """Deterministic anchor maps for `api.md` handles and C-bound methods."""
    reg = AnchorRegistry()
    # Reserve top-level section and all 29 handle anchors first so handles always keep `#<owner>`.
    reg.claim("handle-types-and-ownership")
    reg.claim("global-functions")
    handle_anchors = {}
    for owner in ORDERED_OWNERS:
        handle_anchors[owner] = reg.claim(owner.lower())

    target_to_anchor = {}
    fn_to_target = {}
    # Deterministic order: globals, then handles in ORDERED_OWNERS, then methods sorted.
    by_owner_methods = defaultdict(set)
    for fn_name, fn in sorted(snap["c_functions"].items()):
        pb = fn["public_binding"]
        if pb["status"] not in ("auto", "manual"):
            continue
        target = pb["target"]
        fn_to_target[fn_name] = target
        if "." in target:
            owner, method = target.split(".", 1)
            by_owner_methods[owner].add((method, target))
        else:
            by_owner_methods["__global__"].add((target, target))

    for method, target in sorted(by_owner_methods["__global__"]):
        target_to_anchor[target] = reg.claim(f"global-{method.lower()}")

    for owner in ORDERED_OWNERS:
        for method, target in sorted(by_owner_methods[owner]):
            target_to_anchor[target] = reg.claim(f"{owner.lower()}-{method.lower()}")

    # Any unexpected owner not in ORDERED_OWNERS
    for owner in sorted(by_owner_methods):
        if owner == "__global__" or owner in handle_anchors:
            continue
        handle_anchors[owner] = reg.claim(owner.lower())
        for method, target in sorted(by_owner_methods[owner]):
            target_to_anchor[target] = reg.claim(f"{owner.lower()}-{method.lower()}")

    return reg, handle_anchors, target_to_anchor, fn_to_target


def _parse_defs_with_docs(source_text):
    """Parse top-level and member `def`/`struct`/`trait` signatures and full docstrings.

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
        # Multi-line docstring: preserve full cleaned text & paragraph breaks.
        doc_lines = []
        first = stripped[3:]
        has_first = bool(first.strip())
        if has_first:
            doc_lines.append(first.strip())
        k = j + 1
        while k < n:
            raw = lines[k]
            if '"""' in raw:
                before = raw[: raw.index('"""')]
                if before.strip():
                    doc_lines.append(before)
                break
            doc_lines.append(raw)
            k += 1
        if not doc_lines:
            return ""
        if has_first and len(doc_lines) > 1:
            sep = "\n\n" if doc_lines[1].strip() == "" else "\n"
            rest = textwrap.dedent("\n".join(doc_lines[1:])).strip()
            return (doc_lines[0] + (sep + rest if rest else "")).strip()
        return textwrap.dedent("\n".join(doc_lines)).strip()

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


def _sanitize_markdown_text(text):
    """Demote accidental ATX headings outside fenced code blocks so docs never emit stray IDs."""
    if not text:
        return ""
    out = []
    in_fence = False
    for raw in text.strip().splitlines():
        s = raw.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            out.append(raw)
            continue
        if not in_fence:
            hm = re.match(r"^\s*#{1,6}\s+(.+?)\s*#*$", raw)
            if hm:
                out.append(f"**{hm.group(1)}**")
                continue
        out.append(raw)
    return "\n".join(out).strip()


def _is_boilerplate_mojo_doc(doc):
    if not doc or not doc.strip():
        return True
    return bool(re.match(r"^Auto-generated wrapper for `Z3_\w+`\.?$", doc.strip()))


def _first_sentence(text):
    """Extract a crisp one-line summary for quick-jump tables."""
    if not text:
        return ""
    first_para = text.strip().split("\n\n", 1)[0]
    flat = re.sub(r"\s+", " ", first_para).strip()
    if len(flat) <= 130:
        return flat
    m = re.match(r"^(.{20,130}?\.)(?:\s|$)", flat)
    if m:
        return m.group(1)
    return flat[:127].rstrip() + "..."


def _group_overloads(items):
    """Group `(name, sig, doc)` entries by `name`, preserving first-appearance order."""
    order = []
    sigs_by_name = defaultdict(list)
    docs_by_name = defaultdict(list)
    for name, sig, doc in items:
        if name not in sigs_by_name:
            order.append(name)
        if sig and sig not in sigs_by_name[name]:
            sigs_by_name[name].append(sig)
        if doc and doc.strip():
            docs_by_name[name].append(doc.strip())

    grouped = []
    for name in order:
        docs = docs_by_name[name]
        # Prefer the richest non-boilerplate docstring across all overloads.
        non_boiler = [d for d in docs if not _is_boilerplate_mojo_doc(d)]
        pool = non_boiler or docs
        best_doc = max(pool, key=len) if pool else ""
        grouped.append((name, sigs_by_name[name], best_doc))
    return grouped


def _render_signature_block(sigs, *, collapse_threshold=4, primary_count=2):
    """Render `.api-signature` block, collapsing 4+ overloads into `<details class="api-overloads">`."""
    deduped = []
    for s in sigs:
        if s and s not in deduped:
            deduped.append(s)
    if not deduped:
        return []

    lines = []
    if len(deduped) < collapse_threshold:
        lines += [
            '<div class="api-signature" markdown="1">',
            "",
            "```mojo",
            *deduped,
            "```",
            "",
            "</div>",
            "",
        ]
    else:
        primary = deduped[:primary_count]
        lines += [
            '<div class="api-signature" markdown="1">',
            "",
            "```mojo",
            *primary,
            "```",
            "",
            "</div>",
            "",
            '<details class="api-overloads" markdown="1">',
            f"<summary>All {len(deduped)} overloads</summary>",
            "",
            "```mojo",
            *deduped,
            "```",
            "",
            "</details>",
            "",
        ]
    return lines


def _render_snippet(code):
    if not code or not code.strip():
        return []
    return [
        "```mojo",
        code.strip(),
        "```",
        "",
    ]


def _render_topic_pills(links):
    """Render a wrapped pill bar of `[(label, href), ...]` links."""
    if not links:
        return []
    pills = " ".join(f"[{label}]({href})" for label, href in links)
    return [
        '<div class="topic-pills" markdown="1">',
        "",
        pills,
        "",
        "</div>",
        "",
    ]


def _clean_see_also_token(raw_ref):
    tok = (raw_ref or "").strip().strip("`")
    tok = re.sub(r"\(\)\s*$", "", tok)
    tok = tok.strip(" ,.;:")
    return tok


def _format_see_also_item(raw_ref, *, c_anchors, target_to_anchor, fn_to_target, page):
    tok = _clean_see_also_token(raw_ref)
    if not tok:
        return ""
    if tok in c_anchors:
        if page == "c-api":
            return f"[`{tok}`](#{c_anchors[tok]})"
        if page == "api":
            tgt = fn_to_target.get(tok)
            if tgt and tgt in target_to_anchor:
                return f"[`{tgt}`](#{target_to_anchor[tgt]})"
            return f"[`{tok}`](c-api.md#{c_anchors[tok]})"
    return f"`{tok}`"


def _render_doxygen_and_meta(
    doc,
    *,
    c_anchors,
    target_to_anchor,
    fn_to_target,
    page,
    extra_meta_lines=None,
    fallback_mojo_doc="",
):
    """Render structured Doxygen `doc` dict + compact `.api-meta` block."""
    doc = doc if isinstance(doc, dict) else {}
    lines = []

    summary = _sanitize_markdown_text(doc.get("summary") or "")
    details = _sanitize_markdown_text(doc.get("details") or "")
    mojo_doc = "" if _is_boilerplate_mojo_doc(fallback_mojo_doc) else _sanitize_markdown_text(fallback_mojo_doc)

    if summary:
        lines += [summary, ""]
        if (
            mojo_doc
            and mojo_doc.lower() not in summary.lower()
            and summary.lower() not in mojo_doc.lower()
            and any(
                tok in mojo_doc
                for tok in (
                    "apn_mojo", "Optional", "CheckResult", "Tuple", "List[",
                    "UserPropagator", "ClauseHandler", "ModelHandler", "ArcPointer", "Mojo",
                )
            )
        ):
            lines += [mojo_doc, ""]
    elif mojo_doc:
        lines += [mojo_doc, ""]

    if details and details != summary:
        lines += [details, ""]

    meta_blocks = []

    # Parameters (only if at least one parameter has a non-empty description).
    params = [
        (p.get("name", "").strip(), _sanitize_markdown_text(p.get("desc", "")))
        for p in (doc.get("params") or [])
        if isinstance(p, dict) and (p.get("desc") or "").strip()
    ]
    if params:
        p_lines = ["**Parameters:**", ""]
        for pname, pdesc in params:
            flat_desc = re.sub(r"\s+", " ", pdesc).strip()
            if pname:
                p_lines.append(f"- `{pname}` — {flat_desc}")
            else:
                p_lines.append(f"- {flat_desc}")
        meta_blocks.append("\n".join(p_lines))

    returns = _sanitize_markdown_text(doc.get("returns") or "")
    if returns:
        meta_blocks.append(f"**Returns:** {re.sub(r'\\s+', ' ', returns)}")

    def _add_list_meta(label_singular, label_plural, items):
        cleaned = [re.sub(r"\s+", " ", _sanitize_markdown_text(x)).strip() for x in (items or []) if x and x.strip()]
        if not cleaned:
            return
        if len(cleaned) == 1:
            meta_blocks.append(f"**{label_singular}:** {cleaned[0]}")
        else:
            bullets = [f"**{label_plural}:**", ""] + [f"- {c}" for c in cleaned]
            meta_blocks.append("\n".join(bullets))

    _add_list_meta("Precondition", "Preconditions", doc.get("pre"))
    _add_list_meta("Postcondition", "Postconditions", doc.get("post"))
    _add_list_meta("Note", "Notes", doc.get("remarks"))
    _add_list_meta("Warning", "Warnings", doc.get("warnings"))

    see_also_raw = doc.get("see_also") or []
    seen_sa = set()
    see_also_rendered = []
    for raw_ref in see_also_raw:
        tok = _clean_see_also_token(raw_ref)
        if not tok or tok in seen_sa:
            continue
        seen_sa.add(tok)
        rendered = _format_see_also_item(
            tok,
            c_anchors=c_anchors,
            target_to_anchor=target_to_anchor,
            fn_to_target=fn_to_target,
            page=page,
        )
        if rendered:
            see_also_rendered.append(rendered)
    if see_also_rendered:
        meta_blocks.append("**See also:** " + ", ".join(see_also_rendered))

    if extra_meta_lines:
        for ml in extra_meta_lines:
            if ml and ml.strip():
                meta_blocks.append(ml.strip())

    if meta_blocks:
        lines += ['<div class="api-meta" markdown="1">', ""]
        for mb in meta_blocks:
            lines += [mb, ""]
        lines += ["</div>", ""]

    return lines


def _clean_python_section_title(title):
    return re.sub(r"^Bucket\s+\d+:\s*", "", title).strip()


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

    reg = AnchorRegistry(reserved={_slugify(f"Pythonic API Reference (Z3 {version})")})

    # Pre-claim top-level section anchors and build deterministic symbol anchors so
    # the Quick Start table at the top links cleanly with zero broken fragments.
    h2_quick = reg.claim("quick-start")
    h2_results = reg.claim("result-constants-and-operators")
    h2_callbacks = reg.claim("safe-callback-traits")
    h2_classes = reg.claim("pythonic-methods-on-core-classes")

    # Pre-build callback trait entries & anchors.
    callback_traits = ("UserPropagator", "ClauseHandler", "ModelHandler", "SolverCallback")
    trait_blocks = []
    symbol_anchors = {}
    for trait_name in callback_traits:
        t_anchor = reg.claim(f"trait-{trait_name.lower()}")
        symbol_anchors.setdefault(trait_name, t_anchor)
        kind, sig, doc = api_types.get(trait_name, ("trait", trait_name, ""))
        raw_methods = [
            (mname, msig, mdoc)
            for mname, msig, mdoc in api_members.get(trait_name, [])
            if not mname.startswith("__")
        ]
        grouped_methods = []
        for mname, msigs, mdoc in _group_overloads(raw_methods):
            m_anchor = reg.claim(f"{trait_name.lower()}-{mname.lower()}")
            grouped_methods.append((mname, m_anchor, msigs, mdoc))
        trait_blocks.append((trait_name, t_anchor, kind, sig, doc, grouped_methods))

    # Pre-build Pythonic class method entries & anchors.
    class_blocks = []
    for cls in PYTHONIC_CLASSES:
        c_names = by_owner_c.get(cls, set())
        regular_raw = []
        dunder_raw = []
        seen_sigs = set()
        for mname, msig, mdoc in api_members.get(cls, []):
            if mname in ("__deinit__", "is_null"):
                continue
            if mname == "__init__" and ("owner: ArcPointer" in msig or "copy: Self" in msig):
                continue
            if mname in c_names and mname not in (
                "check", "check_assumptions", "set_propagator", "register_on_clause", "set_on_model"
            ):
                continue
            if msig in seen_sigs:
                continue
            seen_sigs.add(msig)
            if cls in OPERATOR_DUNDER_CLASSES and mname in OPERATOR_DUNDERS:
                dunder_raw.append((mname, msig, mdoc))
            else:
                regular_raw.append((mname, msig, mdoc))
        if not regular_raw and not dunder_raw:
            continue
        cls_anchor = reg.claim(f"class-{cls.lower()}")
        symbol_anchors.setdefault(cls, cls_anchor)
        grouped_regular = []
        for mname, msigs, mdoc in _group_overloads(regular_raw):
            m_anchor = reg.claim(f"{cls.lower()}-{mname.lower()}")
            grouped_regular.append((mname, m_anchor, msigs, mdoc))
        class_blocks.append((cls, cls_anchor, grouped_regular, dunder_raw))

    # Pre-build free-function module sections & anchors.
    module_groups = [
        ("Core Constructors, Operators & Combinators (`z3_mojo.pythonic`)", "pythonic", py_sections),
        ("Theories: Strings, Regex, Sets, BitVectors, FPA, Datatypes, Z3 5.x (`z3_mojo.theories`)", "theories", th_sections),
        ("Callback Helpers (`z3_mojo.callbacks`)", "callbacks", cb_sections),
    ]
    rendered_module_groups = []
    seen_headings = set()
    for mod_title, mod_slug, secs in module_groups:
        mod_anchor = reg.claim(f"module-{mod_slug}")
        sec_blocks = []
        for raw_title, items in secs:
            display_title = _clean_python_section_title(raw_title)
            heading = display_title
            if heading.lower() in seen_headings:
                heading = f"{display_title} ({mod_title.split(':')[0]})"
            seen_headings.add(heading.lower())
            sec_anchor = reg.claim(f"{mod_slug}-{_slugify(display_title)}")
            grouped_items = []
            for name, sigs, doc in _group_overloads(items):
                sym_anchor = reg.claim(name.lower())
                symbol_anchors.setdefault(name, sym_anchor)
                grouped_items.append((name, sym_anchor, sigs, doc))
            sec_blocks.append((raw_title, heading, sec_anchor, grouped_items))
        rendered_module_groups.append((mod_title, mod_anchor, sec_blocks))

    # Build verified Quick Start table rows.
    def _sym_links(names):
        parts = []
        for nm in names:
            if nm in symbol_anchors:
                parts.append(f"[`{nm}`](#{symbol_anchors[nm]})")
            else:
                parts.append(f"`{nm}`")
        return ", ".join(parts)

    quick_rows = [
        ("Variables & functions", _sym_links(["IntVar", "Real", "BoolVar", "BitVec", "StringVar", "Function"])),
        ("Formulas & logic", _sym_links(["Eq", "Ne", "And", "Or", "Not", "Implies", "If", "ForAll", "Exists"])),
        ("Solving & proving", f"{_sym_links(['Solver', 'Model', 'prove', 'solve'])} · [`sat` / `unsat` / `unknown`](#{h2_results})"),
        ("Optimization", _sym_links(["Optimize"])),
        ("Arrays & sets", _sym_links(["Select", "Store", "K", "Lambda", "EmptySet", "SetUnion"])),
        ("Strings & regex", _sym_links(["Length", "Concat", "Re", "Range", "InRe"])),
        ("BitVectors & FPA", _sym_links(["BitVecVal", "ULE", "BVAddNoOverflow", "Float32Sort", "FP", "fpAdd"])),
        ("Datatypes & callbacks", _sym_links(["Datatype", "EnumSort", "UserPropagator", "OnClause"])),
    ]

    lines = [
        f"<!-- Generated by bindgen.gen_docs from Z3 {version} sources. Do not edit. -->",
        "",
        f"# Pythonic API Reference (Z3 {version})",
        "",
        f"Everything in this page is re-exported at the package root (`from z3_mojo import ...`). "
        f"It mirrors official `z3-solver` {version} (`z3.z3`) with **{len(all_helper_names)}** free functions, "
        "builders, and callback helpers, operator overloading on `Ast`, `Probe`, and `RcfNum`, and Pythonic "
        "methods on every core class. For direct 1-to-1 `Context.mk_*` and handle methods, see "
        "[Safe Handle & Context API](api.md); for the raw C bindings, see [Low-Level C API](c-api.md).",
        "",
        f"## Quick Start: Most-Used Symbols {{ #{h2_quick} }}",
        "",
        "| Task | Everyday symbols |",
        "|---|---|",
    ]
    for task, links_md in quick_rows:
        lines.append(f"| **{task}** | {links_md} |")
    lines += [
        "",
        f"## Result Constants & Operators {{ #{h2_results} }}",
        "",
        "- **Check results:** `sat`, `unsat`, `unknown` (`CheckResult` values, matching `z3.sat` / `z3.unsat` / `z3.unknown`, plus `.is_sat()`, `.is_unsat()`, `.is_unknown()`).",
        "- **`Ast` operators:** `+`, `-`, `*`, `/`, `//`, `%`, `**`, unary `-`, `&`, `|`, `^`, `~`, `<<`, `>>`, `<`, `<=`, `>`, `>=`, and array indexing `arr[i]` (with automatic coercion of `Int`, `apn_mojo.Integer`, `apn_mojo.Rational`, `Bool`, and `String` literals). Structural equality stays `==` (`Equatable`); build Z3 formulas with `Eq(a, b)` / `a.eq(b)` and `Ne(a, b)` / `a.ne(b)`.",
        "- **`Probe` operators:** `<`, `<=`, `>`, `>=`, `&`, `|`, `~` (with `Float64` / `Int` thresholds).",
        "- **`RcfNum` operators:** `+`, `-`, `*`, `/`, `**`, unary `-`, `<`, `<=`, `>`, `>=`.",
        "- **Callable & indexable handles:** `f(x, y)` (`FuncDecl.__call__`), `m[x]` (`Model.__getitem__`), `len(g)` / `g[i]` (`Goal.__len__` / `__getitem__`).",
        "",
        "```mojo",
        "from z3_mojo import Context, IntVar, Eq, Solver, sat",
        "var ctx = Context()",
        "var x = IntVar(\"x\", ctx)",
        "var s = Solver(ctx)",
        "s.add(x > 0, Eq(x * x, 49))",
        "if s.check() == sat:",
        "    print(\"x =\", s.model()[x].value())",
        "```",
        "",
        f"## Safe Callback Traits (`UserPropagator`, `ClauseHandler`, `ModelHandler`) {{ #{h2_callbacks} }}",
        "",
        "Attach callbacks with `Solver.set_propagator`, `Solver.register_on_clause` / `OnClause`, and `Optimize.set_on_model`. "
        "Callback state is heap-pinned for the lifetime of the `Solver` or `Optimize` handle, and any Mojo `Error` raised inside "
        "a callback is captured safely and re-raised when `check()` returns. See the [Callbacks guide](../guides/callbacks.md).",
        "",
        "```mojo",
        "var s = SimpleSolver(ctx)",
        "var prop = ArcPointer(MyPropagator())",
        "s.set_propagator(prop, fixed=True)",
        "s.propagate_register(p)",
        "```",
        "",
    ]

    for trait_name, t_anchor, _kind, _sig, doc, grouped_methods in trait_blocks:
        lines += [f"### `{trait_name}` {{ #{t_anchor} }}", ""]
        if doc:
            lines += [_sanitize_markdown_text(doc), ""]
        for mname, m_anchor, msigs, mdoc in grouped_methods:
            lines += [f"#### `{trait_name}.{mname}` {{ #{m_anchor} .api-name }}", ""]
            lines += _render_signature_block(msigs)
            if mdoc:
                lines += [_sanitize_markdown_text(mdoc), ""]

    lines += [
        f"## Pythonic Methods on Core Classes {{ #{h2_classes} }}",
        "",
        "In addition to the 1-to-1 Z3 C-API methods listed in [Safe Handle & Context API](api.md), "
        "each core handle struct provides Python Z3 constructors, aliases, operators, and inspection methods.",
        "",
    ]

    for cls, cls_anchor, grouped_regular, dunder_raw in class_blocks:
        lines += [
            f"### `{cls}` {{ #{cls_anchor} }}",
            "",
            f"See also the full 1-to-1 handle reference in [`{cls}` (Safe Handle API)](api.md#{cls.lower()}).",
            "",
        ]
        if cls in PYTHON_CLASS_SNIPPETS:
            lines += _render_snippet(PYTHON_CLASS_SNIPPETS[cls])

        for mname, m_anchor, msigs, mdoc in grouped_regular:
            lines += [f"#### `{cls}.{mname}` {{ #{m_anchor} .api-name }}", ""]
            lines += _render_signature_block(msigs)
            if mdoc:
                lines += [_sanitize_markdown_text(mdoc), ""]

        if dunder_raw:
            dunder_sigs = [sig for _, sig, _ in dunder_raw]
            lines += [
                '<details class="api-overloads" markdown="1">',
                f"<summary>Operator overloads ({len(dunder_sigs)} methods)</summary>",
                "",
                "```mojo",
                *dunder_sigs,
                "```",
                "",
                "</details>",
                "",
            ]

    for mod_title, mod_anchor, sec_blocks in rendered_module_groups:
        lines += [f"## {mod_title} {{ #{mod_anchor} }}", ""]
        for raw_title, heading, sec_anchor, grouped_items in sec_blocks:
            lines += [f"### {heading} {{ #{sec_anchor} }}", ""]
            snippet = PYTHON_SECTION_SNIPPETS.get(raw_title)
            if snippet:
                lines += _render_snippet(snippet)
            for name, sym_anchor, sigs, doc in grouped_items:
                lines += [f"#### `{name}` {{ #{sym_anchor} .api-name }}", ""]
                lines += _render_signature_block(sigs)
                if doc:
                    lines += [_sanitize_markdown_text(doc), ""]

    return "\n".join(lines) + "\n"


def render_c_api_md(snap, raw_sigs):
    version = snap["z3"]["version"]
    funcs = snap["c_functions"]
    c_anchors = _build_c_anchors(snap)
    _, _, target_to_anchor, fn_to_target = _build_api_anchors(snap)

    # Use a page-local AnchorRegistry pre-seeded with all C function anchors so no
    # header or topic heading can ever collide with a `z3_*` function anchor.
    reg = AnchorRegistry(
        reserved=set(c_anchors.values())
        | {_slugify(f"Low-Level C API Reference (`z3_mojo.c`, Z3 {version})")}
    )

    h2_common = reg.claim("commonly-used-c-api-groups")
    h2_helpers = reg.claim("entry-point-and-ffi-helpers")
    h2_handles = reg.claim("raw-handle-structs")

    by_header = defaultdict(list)
    for fn_name, fn in sorted(funcs.items()):
        by_header[fn["header"]].append((fn_name, fn))

    ordered_headers = sorted(by_header, key=_header_sort_key)

    # Pre-plan header & topic group anchors so the top "Commonly used C API groups" bar links directly.
    header_plans = []
    group_to_anchor = {}
    for hdr in ordered_headers:
        items = by_header[hdr]
        regular = [(fn_name, fn) for fn_name, fn in items if fn["public_binding"]["status"] != "lifecycle"]
        lifecycle = [(fn_name, fn) for fn_name, fn in items if fn["public_binding"]["status"] == "lifecycle"]

        hdr_slug = _slugify(hdr)
        hdr_anchor = reg.claim(f"hdr-{hdr_slug}")

        by_group = defaultdict(list)
        for fn_name, fn in regular:
            grp = (fn.get("group") or "General").strip() or "General"
            by_group[grp].append((fn_name, fn))

        ordered_groups = _sort_groups(by_group.keys())
        # Emit explicit `###` topic subheadings whenever a header has multiple groups or a named group != "General".
        use_group_headings = len(ordered_groups) > 1 or (
            len(ordered_groups) == 1 and ordered_groups[0].lower() != "general"
        )
        group_plans = []
        for grp in ordered_groups:
            g_anchor = reg.claim(f"c-{hdr_slug}-{_slugify(grp)}") if use_group_headings else hdr_anchor
            group_to_anchor.setdefault(grp, g_anchor)
            group_plans.append((grp, g_anchor, by_group[grp]))

        header_plans.append((hdr, hdr_anchor, len(items), use_group_headings, group_plans, lifecycle))

    # Build top jump links: prefer commonly used topic groups if present, else fall back to headers.
    common_group_links = []
    for grp in C_API_COMMON_GROUPS:
        if grp in group_to_anchor:
            common_group_links.append((grp, f"#{group_to_anchor[grp]}"))
    if not common_group_links:
        common_group_links = [(hdr, f"#{hdr_anchor}") for hdr, hdr_anchor, *_ in header_plans]

    lines = [
        f"<!-- Generated by bindgen.gen_docs from Z3 {version} (api/z3-api.json and _c/raw.mojo). Do not edit. -->",
        "",
        f"# Low-Level C API Reference (`z3_mojo.c`, Z3 {version})",
        "",
        f"`z3_mojo.c` exposes a verified 1-to-1 binding of all **{len(funcs)}** functions across Z3 {version}'s "
        "nine C headers, all **29** raw `Z3_*` handle types, all **10** enums, and low-level FFI helpers. "
        "Every function is called as `api[].Z3_*(...)` after `var api = c_api()`. "
        "See the [Low-level C API guide](../guides/c-api.md) for manual refcounting (`Z3_mk_context_rc`) and raw callbacks.",
        "",
        "```mojo",
        "from z3_mojo.c import c_api, null",
        "var api = c_api()",
        "var cfg = api[].Z3_mk_config()",
        "var ctx = api[].Z3_mk_context_rc(cfg)",
        "api[].Z3_del_config(cfg)",
        "api[].Z3_set_error_handler(ctx, null[NoneType]())",
        "```",
        "",
        f"## Commonly Used C API Groups {{ #{h2_common} }}",
        "",
    ]
    lines += _render_topic_pills(common_group_links)

    lines += [
        f"## Entry Point & FFI Helpers {{ #{h2_helpers} }}",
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
        f"## Raw Handle Structs (29) {{ #{h2_handles} }}",
        "",
        "Every raw handle is a thin `ImplicitlyCopyable` wrapper around an opaque `Ptr` with `.is_null()` and `==` comparison:",
        "",
        "| Raw C Handle | Safe Mojo Counterpart | Ownership Policy |",
        "|---|---|---|",
    ]
    for c_h, info in sorted(snap["handles"].items()):
        sname = gen_api.HANDLE_STRUCTS[c_h]
        lines.append(f"| `{c_h}` | [`{sname}`](api.md#{sname.lower()}) | `{info['ownership']}` |")
    lines.append("")

    for hdr, hdr_anchor, total_count, use_group_headings, group_plans, lifecycle in header_plans:
        lines += [f"## `{hdr}` ({total_count} functions) {{ #{hdr_anchor} }}", ""]

        if use_group_headings and len(group_plans) > 1:
            lines += _render_topic_pills(
                [(f"{grp} ({len(gitems)})", f"#{g_anchor}") for grp, g_anchor, gitems in group_plans]
            )

        for grp, g_anchor, gitems in group_plans:
            if use_group_headings:
                lines += [f"### {grp} ({len(gitems)}) {{ #{g_anchor} }}", ""]

            for fn_name, fn in gitems:
                pb = fn["public_binding"]
                status = pb["status"]
                if status in ("auto", "manual"):
                    tgt = pb["target"]
                    api_href = target_to_anchor.get(tgt)
                    if api_href:
                        safe_md = f"[`{tgt}`](api.md#{api_href}) (`{status}`)"
                    else:
                        safe_md = f"`{tgt}` (`{status}`)"
                else:
                    reason = pb.get("reason", "")
                    safe_md = f"raw-only (`z3_mojo.c`)" + (f" — {reason}" if reason else "")

                extra_meta = [f"**Safe wrapper:** {safe_md}"]
                if fn.get("deprecated"):
                    extra_meta.append("**Deprecated:** Yes")

                msig = raw_sigs.get(fn_name, f"def {fn_name}(...)")
                lines += [f"#### `{fn_name}` {{ #{c_anchors[fn_name]} .api-name }}", ""]
                lines += _render_signature_block([msig])
                lines += _render_doxygen_and_meta(
                    fn.get("doc"),
                    c_anchors=c_anchors,
                    target_to_anchor=target_to_anchor,
                    fn_to_target=fn_to_target,
                    page="c-api",
                    extra_meta_lines=extra_meta,
                )

        if lifecycle:
            lines += [
                '<details class="api-overloads" markdown="1">',
                f"<summary>Lifecycle &amp; refcounting ({len(lifecycle)} functions — handled automatically by RAII)</summary>",
                "",
                "| C Function | Mojo `CApi` Signature |",
                "|---|---|",
            ]
            for fn_name, _fn in lifecycle:
                msig = raw_sigs.get(fn_name, f"def {fn_name}(...)")
                lines.append(
                    f'| <span id="{c_anchors[fn_name]}"></span>`{fn_name}` | `{_md_escape(msig)}` |'
                )
            lines += ["", "</details>", ""]

    return "\n".join(lines) + "\n"


def render_api_md(snap, api_members):
    version = snap["z3"]["version"]
    c_anchors = _build_c_anchors(snap)
    reg, handle_anchors, target_to_anchor, fn_to_target = _build_api_anchors(snap)

    # Group C-API bindings by `(owner, method)` so multi-C-function wrappers like
    # `Solver.set_propagator` collapse into ONE clean entry with all C links.
    by_owner_grouped = defaultdict(lambda: defaultdict(list))
    total_safe = 0
    for fn_name, fn in sorted(snap["c_functions"].items()):
        pb = fn["public_binding"]
        if pb["status"] not in ("auto", "manual"):
            continue
        total_safe += 1
        target = pb["target"]
        if "." in target:
            owner, method = target.split(".", 1)
        else:
            owner, method = "__global__", target
        by_owner_grouped[owner][method].append((fn_name, fn))

    # Index Mojo signatures & docstrings from `api.mojo`.
    sigs_by_owner = defaultdict(lambda: defaultdict(list))
    docs_by_owner = defaultdict(lambda: defaultdict(list))
    for owner, items in api_members.items():
        for mname, msig, mdoc in items:
            if mname == "__init__" and ("owner: ArcPointer" in msig or "copy: Self" in msig):
                continue
            if msig not in sigs_by_owner[owner][mname]:
                sigs_by_owner[owner][mname].append(msig)
            if mdoc and mdoc.strip():
                docs_by_owner[owner][mname].append(mdoc.strip())

    def _best_mojo_doc(owner, method):
        docs = docs_by_owner.get(owner, {}).get(method, [])
        non_boiler = [d for d in docs if not _is_boilerplate_mojo_doc(d)]
        pool = non_boiler or docs
        return max(pool, key=len) if pool else ""

    def _method_short_desc(owner, method, fn_entries):
        for _fn_name, fn in fn_entries:
            d = fn.get("doc")
            if isinstance(d, dict) and (d.get("summary") or "").strip():
                return _first_sentence(d["summary"])
        md = _best_mojo_doc(owner, method)
        return "" if _is_boilerplate_mojo_doc(md) else _first_sentence(md)

    # Identify Context's ergonomic non-C helper methods (e.g. `mk_int_const`, `mk_real_const`)
    # and assign them deterministic `#context-<method>` anchors so they are documented and jumpable.
    ctx_c_methods = set(by_owner_grouped["Context"].keys())
    ctx_helper_methods = sorted(
        m for m in sigs_by_owner.get("Context", {})
        if not m.startswith("_") and m not in ctx_c_methods
    )
    ctx_helper_anchors = {}
    for m in ctx_helper_methods:
        ctx_helper_anchors[m] = reg.claim(f"context-{m.lower()}")

    def _render_method_entry(owner, method, anchor, fn_entries):
        entry_lines = [f"#### `{method}` {{ #{anchor} .api-name }}", ""]
        msigs = sigs_by_owner.get(owner, {}).get(method, [])
        entry_lines += _render_signature_block(msigs)

        # Build C API links.
        c_links = []
        headers_used = []
        statuses_used = []
        for fn_name, fn in fn_entries:
            c_links.append(f"[`{fn_name}`](c-api.md#{c_anchors[fn_name]})")
            hdr = fn["header"]
            if hdr not in headers_used:
                headers_used.append(hdr)
            st = fn["public_binding"]["status"]
            if st not in statuses_used:
                statuses_used.append(st)

        extra_meta = []
        if c_links:
            hdr_note = ", ".join(f"`{h}`" for h in headers_used)
            st_note = "/".join(statuses_used)
            extra_meta.append(f"**C API:** {', '.join(c_links)} ({hdr_note}, `{st_note}`)")

        # If a single Mojo method wraps multiple C functions (e.g., `Solver.set_propagator`),
        # prefer the Mojo docstring and avoid picking an arbitrary sub-callback's Doxygen text.
        primary_doc = fn_entries[0][1].get("doc") if len(fn_entries) == 1 else {}
        mojo_doc = _best_mojo_doc(owner, method)

        entry_lines += _render_doxygen_and_meta(
            primary_doc,
            c_anchors=c_anchors,
            target_to_anchor=target_to_anchor,
            fn_to_target=fn_to_target,
            page="api",
            extra_meta_lines=extra_meta,
            fallback_mojo_doc=mojo_doc,
        )
        return entry_lines

    lines = [
        f"<!-- Generated by bindgen.gen_docs from Z3 {version} (api/z3-api.json). Do not edit. -->",
        "",
        f"# Safe Handle & Context API Reference (Z3 {version})",
        "",
        f"This reference covers all **29** safe RAII handle structs and **{total_safe}** C-API bindings "
        f"generated directly from `api/z3-api.json` for **Z3 {version}**. "
        "For Pythonic free functions, operators, and callback traits, see [Pythonic API](python-api.md). "
        "For direct 1-to-1 `Z3_*` C functions, see [Low-Level C API](c-api.md).",
        "",
        "## Handle Types & Ownership { #handle-types-and-ownership }",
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
        lines.append(f"| [`{sname}`](#{handle_anchors[sname]}) | `{c_h}` | `{own}` | {mech} |")

    lines += [
        "",
        "## Global Functions { #global-functions }",
        "",
        "Re-exported at the package root (`from z3_mojo import ...`).",
        "",
    ]
    for method in sorted(by_owner_grouped["__global__"]):
        fn_entries = by_owner_grouped["__global__"][method]
        anchor = target_to_anchor[method]
        lines += _render_method_entry("__global__", method, anchor, fn_entries)

    for owner in ORDERED_OWNERS:
        method_map = by_owner_grouped.get(owner, {})
        c_count = sum(len(v) for v in method_map.values())
        lines += [f"## `{owner}` {{ #{handle_anchors[owner]} }}", ""]

        if owner in API_HANDLE_SNIPPETS:
            lines += _render_snippet(API_HANDLE_SNIPPETS[owner])

        # Note Pythonic & ergonomic methods for handles other than Context (Context documents its own helpers inline).
        if owner != "Context":
            owner_sigs = sigs_by_owner.get(owner, {})
            extras = sorted(
                n for n in owner_sigs
                if n not in method_map and not n.startswith("_") and n != "is_null"
            )
            if extras:
                lines.append(
                    "Pythonic & ergonomic methods: "
                    + ", ".join(f"`{e}`" for e in extras)
                    + " (see [Pythonic API Reference](python-api.md))."
                )
                lines.append("")

        if not method_map and owner != "Context":
            lines += [
                "Value/handle wrapper managed by `Context`; see [`Context`](#context) methods "
                "and [Pythonic API](python-api.md).",
                "",
            ]
            continue

        # Render "Commonly used" quick-jump table for high-traffic handles.
        if owner in API_COMMON_METHODS:
            quick_rows = []
            for mname, fallback_desc in API_COMMON_METHODS[owner]:
                tgt = f"{owner}.{mname}"
                if tgt in target_to_anchor:
                    m_anchor = target_to_anchor[tgt]
                    desc = _method_short_desc(owner, mname, method_map.get(mname, [])) or fallback_desc
                    quick_rows.append((mname, m_anchor, desc))
                elif owner == "Context" and mname in ctx_helper_anchors:
                    m_anchor = ctx_helper_anchors[mname]
                    md = _best_mojo_doc(owner, mname)
                    desc = (_first_sentence(md) if md and not _is_boilerplate_mojo_doc(md) else "") or fallback_desc
                    quick_rows.append((mname, m_anchor, desc))
            if quick_rows:
                lines += [
                    f"**Commonly used `{owner}` methods:**",
                    "",
                    "| Method | Purpose |",
                    "|---|---|",
                ]
                for mname, m_anchor, desc in quick_rows:
                    lines.append(f"| [`{mname}`](#{m_anchor}) | {_md_escape(desc)} |")
                lines.append("")

        if owner == "Context":
            # Group Context methods by Z3 `@name` topic group in canonical Z3 header order.
            by_topic = defaultdict(list)
            for method in sorted(method_map):
                fn_entries = method_map[method]
                grp = (fn_entries[0][1].get("group") or "General").strip() or "General"
                by_topic[grp].append((method, fn_entries))

            ordered_topics = _sort_groups(by_topic.keys())
            topic_plans = []
            if ctx_helper_methods:
                helper_anchor = reg.claim("context-convenience-helpers")
                topic_plans.append(("Convenience Constructors & Helpers", helper_anchor, "helpers", ctx_helper_methods))
            for grp in ordered_topics:
                t_anchor = reg.claim(f"context-{_slugify(grp)}")
                topic_plans.append((grp, t_anchor, "c", by_topic[grp]))

            lines += [
                f"Exposes **{c_count}** Z3 C API bindings"
                + (f" plus **{len(ctx_helper_methods)}** ergonomic Mojo helpers" if ctx_helper_methods else "")
                + ", organized by Z3 topic group:",
                "",
            ]
            lines += _render_topic_pills(
                [(f"{label} ({len(items)})", f"#{t_anchor}") for label, t_anchor, _kind, items in topic_plans]
            )

            for label, t_anchor, kind, items in topic_plans:
                lines += [f"### {label} ({len(items)}) {{ #{t_anchor} }}", ""]
                if kind == "helpers":
                    for mname in items:
                        lines += _render_method_entry("Context", mname, ctx_helper_anchors[mname], [])
                else:
                    for method, fn_entries in items:
                        anchor = target_to_anchor[f"Context.{method}"]
                        lines += _render_method_entry("Context", method, anchor, fn_entries)
        else:
            lines += [
                f"Exposes **{len(method_map)}** methods ({c_count} Z3 C API bindings)."
                if len(method_map) != c_count
                else f"Exposes **{c_count}** Z3 C API bindings.",
                "",
            ]
            for method in sorted(method_map):
                fn_entries = method_map[method]
                anchor = target_to_anchor[f"{owner}.{method}"]
                lines += _render_method_entry(owner, method, anchor, fn_entries)

    return "\n".join(lines) + "\n"


def render_enums_md(snap):
    version = snap["z3"]["version"]
    total = sum(len(info["values"]) for info in snap["enums"].values())
    reg = AnchorRegistry(reserved={_slugify(f"Enums Reference (Z3 {version})")})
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
        enum_anchor = reg.claim(c_enum.lower())
        lines += [f"## `{mname}` (`{c_enum}`) {{ #{enum_anchor} }}", ""]
        enum_doc = _sanitize_markdown_text(info.get("doc") or "")
        if enum_doc:
            lines += [enum_doc, ""]
        lines += [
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
    c_anchors = _build_c_anchors(snap)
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
            lines.append(f"| [`{name}`](c-api.md#{c_anchors[name]}) | {f['public_binding']['reason']} |")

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
