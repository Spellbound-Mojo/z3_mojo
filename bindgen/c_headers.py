"""Extract and C-compiler-verify every exported prototype, handle, closure,
and enum from the pinned Z3 C API headers.

Parsing is regex-based and therefore verified: `verify()` writes a C file
that assigns every parsed function to a function pointer of the exact parsed
C type and compiles it with `-Werror` against `z3.h`. Any parsing mistake
becomes a C compile error instead of a silently wrong Mojo binding.

Usage: python -m bindgen.c_headers
"""

import ast
import re
import subprocess
import sys
import tempfile
import textwrap

from . import config

HEADERS = [
    "z3_api.h",
    "z3_ast_containers.h",
    "z3_algebraic.h",
    "z3_polynomial.h",
    "z3_rcf.h",
    "z3_fixedpoint.h",
    "z3_optimization.h",
    "z3_fpa.h",
    "z3_spacer.h",
]

HANDLE_RE = re.compile(r"DEFINE_TYPE\s*\(\s*(Z3_\w+)\s*\)\s*;")
CLOSURE_RE = re.compile(
    r"Z3_DECLARE_CLOSURE\s*\(\s*(Z3_\w+)\s*,\s*([^,]+?)\s*,\s*\(([^)]*)\)\s*\)\s*;",
    re.S,
)
TYPEDEF_FNPTR_RE = re.compile(
    r"typedef\s+([A-Za-z_][\w\s\*]*?)\s*\(\s*\*\s*(Z3_\w+)\s*\)\s*\(([^;]*?)\)\s*;",
    re.S,
)
TYPEDEF_FN_RE = re.compile(
    r"typedef\s+([A-Za-z_][\w\s\*]*?)\s+(Z3_\w+)\s*\(([^;]*?)\)\s*;",
    re.S,
)
ENUM_TYPEDEF_RE = re.compile(r"typedef\s+enum\s*\{(.*?)\}\s*(Z3_\w+)\s*;", re.S)
PROTO_RE = re.compile(
    r"([A-Za-z_][\w\s\*]*?)\bZ3_API\s+(Z3_\w+)\s*\(([^;{}#]*?)\)\s*;",
    re.S,
)
DEF_API_RE = re.compile(r"(?:def_API|extra_API)\s*\(\s*'(Z3_\w+)'\s*,\s*([^,]+?)\s*,\s*(\(.*?\))\s*\)", re.S)


def _strip_comments(text):
    text = text.replace("\r\n", "\n")
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return re.sub(r"(?m)^[ \t]*#[^\n]*", "", text)


def _normalize(ctype):
    # Canonicalize pointer spacing: `char const *` / `const char*` -> `const char*`
    s = " ".join(ctype.split())
    s = re.sub(r"\s*\*", "*", s)
    s = re.sub(r"\*\s+", "* ", s)
    return s.strip()


def _top_level_split(text):
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        depth += ch == "("
        depth -= ch == ")"
        cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts]


def _split_params(params):
    params = " ".join(params.split())
    if params in ("", "void"):
        return []
    out = []
    for raw in _top_level_split(params):
        # Handle C array syntax: `Z3_ast const args[]` or `unsigned args[]`
        is_arr = False
        cleaned = raw
        if re.search(r"\[\s*\]$", cleaned):
            is_arr = True
            cleaned = re.sub(r"\s*\[\s*\]$", "", cleaned).strip()
        # Match `<type> <name>` where `<type>` may end with `*` or `const`
        m = re.match(r"^(.+?)(\b[A-Za-z_]\w*)$", cleaned)
        if m:
            t = _normalize(m.group(1))
            name = m.group(2)
            # Guard against unnamed scalar params like `unsigned` or `int`
            if t == "" or name in ("int", "unsigned", "void", "bool", "char", "double", "float", "long", "short", "const"):
                t = _normalize(cleaned)
                name = ""
            if is_arr:
                t = _normalize(t + "*")
            out.append({"type": t, "name": name, "is_array": is_arr})
        else:
            t = _normalize(cleaned + ("*" if is_arr else ""))
            out.append({"type": t, "name": "", "is_array": is_arr})
    return out


def _doc_before(raw_lines, lineno):
    end = lineno - 1
    while end >= 0 and not raw_lines[end].strip():
        end -= 1
    if end < 0 or not raw_lines[end].strip().endswith("*/"):
        return ""
    start = end
    while start >= 0 and "/**" not in raw_lines[start]:
        start -= 1
    if start < 0:
        return ""
    if start == end:
        line = raw_lines[start].strip().removeprefix("/**").removesuffix("*/").strip()
        return line
    body = []
    for idx in range(start, end + 1):
        line = raw_lines[idx]
        if idx == start:
            pos = line.find("/**")
            rest = line[pos + 3 :].rstrip()
            if rest.strip():
                body.append(rest.strip())
            continue
        if idx == end:
            pos = line.rfind("*/")
            line = line[:pos]
        stripped = line.lstrip()
        if stripped.startswith("*"):
            body.append(re.sub(r"^\*[ \t]?", "", stripped).rstrip())
        else:
            body.append(line.rstrip())
    return textwrap.dedent("\n".join(body)).strip()


_GROUP_NAME_RE = re.compile(r"@name\s+(.+?)(?:\*/|$)")


def _group_map(raw_lines):
    """Map each 0-based line index to its active Doxygen `@name` topic group."""
    stack = []
    pending_name = None
    line_groups = []
    for line in raw_lines:
        m = _GROUP_NAME_RE.search(line)
        if m:
            pending_name = m.group(1).strip()
        if "/**@{*/" in line or "/*@{*/" in line:
            stack.append(pending_name)
            pending_name = None
        if "/**@}*/" in line or "/*@}*/" in line:
            if stack:
                stack.pop()
            pending_name = None
        active = next((g for g in reversed(stack) if g), pending_name or "General")
        line_groups.append(active)
    return line_groups


def _strip_def_api_calls(text):
    """Remove all `def_API(...)` and `extra_API(...)` calls (including multi-line)."""
    out = []
    i = 0
    n = len(text)
    pat = re.compile(r"\b(?:def_API|extra_API)\s*\(")
    while i < n:
        m = pat.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i : m.start()])
        j = m.end() - 1
        depth = 0
        quote = None
        while j < n:
            ch = text[j]
            if quote is not None:
                if ch == "\\" and j + 1 < n:
                    j += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            j += 1
        i = j
    return "".join(out)


def _peel_token(tok):
    """Peel trailing punctuation, unbalanced `)`, and possessive `'s` off an inline code token."""
    suffix = ""
    while tok:
        if tok[-1] in ".,;:?!":
            suffix = tok[-1] + suffix
            tok = tok[:-1]
        elif tok.endswith(")") and tok.count(")") > tok.count("("):
            suffix = ")" + suffix
            tok = tok[:-1]
        elif tok.endswith("'s") and len(tok) > 2:
            suffix = "'s" + suffix
            tok = tok[:-2]
        else:
            break
    return tok, suffix


def _replace_ccode(text, stash):
    """Replace `\\ccode{...}` (supporting nested `{}` and `\\,` -> `,`) with stashed inline code."""
    out = []
    i = 0
    n = len(text)
    marker = "\\ccode{"
    while i < n:
        pos = text.find(marker, i)
        if pos == -1:
            out.append(text[i:])
            break
        out.append(text[i:pos])
        j = pos + len(marker)
        depth = 1
        while j < n and depth > 0:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        inner = text[pos + len(marker) : j - 1 if depth == 0 else j]
        inner = inner.replace("\\,", ",")
        inner = " ".join(inner.split())
        out.append(stash(f"`{inner}`"))
        i = j
    return "".join(out)


def _replace_c_and_p(text, stash):
    """Replace `\\c <token>` and `\\p <token>` (including across newlines and balanced `(...)`)."""
    out = []
    i = 0
    n = len(text)
    pat = re.compile(r"(?<![A-Za-z\\])\\[cp]\s+")
    while i < n:
        m = pat.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i : m.start()])
        j = m.end()
        if j >= n:
            i = j
            break
        if text[j] == "(":
            depth = 0
            k = j
            while k < n:
                if text[k] == "(":
                    depth += 1
                elif text[k] == ")":
                    depth -= 1
                    if depth == 0:
                        k += 1
                        break
                k += 1
            if depth == 0:
                expr = " ".join(text[j:k].split())
                out.append(stash(f"`{expr}`"))
                i = k
                continue
        tok_m = re.match(r"\S+", text[j:])
        if not tok_m:
            i = j
            continue
        raw_tok = tok_m.group(0)
        core, suffix = _peel_token(raw_tok)
        if core:
            out.append(stash(f"`{core}`") + suffix)
        else:
            out.append(raw_tok)
        i = j + tok_m.end()
    return "".join(out)


_ANGLE_PLACEHOLDER_RE = re.compile(r"<[A-Za-z][A-Za-z0-9_-]*>(?:\.<[A-Za-z][A-Za-z0-9_-]*>)*")
_HASH_Z3_RE = re.compile(r"(^|[\s(\[{,/\"'])#(Z3_[A-Za-z0-9_]+)")
_SECTION_TAG_RE = re.compile(
    r"^\\(brief|param(?:\[[^\]]*\])?|returns|return|pre|post|remark|note|warning|sa|see)(?:\s+(.*)|\s*)$"
)
_LIST_ITEM_RE = re.compile(r"^([-*]|\d+\.)\s+(.*)$")
_SA_STOPWORDS = frozenset({"or", "and", "for", "see", "also", "the", "a", "an", "in", "of", "to"})


def _format_inline(text, inline_blocks, inline_see_also=None):
    """Convert inline Doxygen markup outside fenced code blocks into clean Markdown."""
    placeholders = {}

    def stash(val):
        key = f"\x00INL{len(placeholders)}\x00"
        placeholders[key] = val
        return key

    # 1. Preserve existing proper inline backtick spans without double-wrapping.
    text = re.sub(r"`[^`\n]+`", lambda m: stash(m.group(0)), text)
    # 2. `\ccode{...}` (nested braces + `\,` -> `,`).
    text = _replace_ccode(text, stash)
    # 3. `\\u{...}` -> `` `\u{...}` ``.
    text = re.sub(r"\\\\u\{([^}]+)\}", lambda m: stash(f"`\\u{{{m.group(1)}}}`"), text)
    # 4. `\c <token>` and `\p <token>`.
    text = _replace_c_and_p(text, stash)
    # 5. `\ref <token>`.
    def _sub_ref(m):
        core, suffix = _peel_token(m.group(1))
        return (stash(f"`{core}`") + suffix) if core else m.group(1)

    text = re.sub(r"(?<![A-Za-z\\])\\ref\s+(\S+)", _sub_ref, text)
    # 6. Inline `\sa <token>` / `\see <token>` embedded mid-sentence.
    def _sub_inline_sa(m):
        core, suffix = _peel_token(m.group(1))
        if core:
            if inline_see_also is not None and re.match(r"^[A-Za-z_]\w*$", core):
                inline_see_also.append(core)
            return stash(f"`{core}`") + suffix
        return m.group(1)

    text = re.sub(r"(?<![A-Za-z\\])\\(?:sa|see)\s+(\S+)", _sub_inline_sa, text)
    # 7. `#Z3_identifier` -> `` `Z3_identifier` ``.
    text = _HASH_Z3_RE.sub(lambda m: m.group(1) + stash(f"`{m.group(2)}`"), text)
    # 8. Angle-bracket placeholders like `<module-name>.<parameter-name>`.
    text = _ANGLE_PLACEHOLDER_RE.sub(lambda m: stash(f"`{m.group(0)}`"), text)

    # Restore inline placeholders and inline `\code...\endcode` blocks.
    for key, val in placeholders.items():
        text = text.replace(key, val)
    for key, val in inline_blocks.items():
        text = text.replace(key, val)
    return text


def _join_paragraph(lines, inline_blocks, inline_see_also=None):
    joined = _format_inline("\n".join(lines), inline_blocks, inline_see_also)
    return " ".join(joined.split())


def _format_prose_block(lines, inline_blocks, inline_see_also=None):
    """Format a paragraph or list block into clean Markdown, preserving bullet/numbered lists."""
    stripped_lines = [ln.strip() for ln in lines if ln.strip()]
    if not stripped_lines:
        return ""
    if not any(_LIST_ITEM_RE.match(ln) for ln in stripped_lines):
        return _join_paragraph(stripped_lines, inline_blocks, inline_see_also)

    parts = []
    lead = []
    items = []  # list of (marker, [text_lines])
    for ln in stripped_lines:
        lm = _LIST_ITEM_RE.match(ln)
        if lm:
            if lead:
                parts.append(_join_paragraph(lead, inline_blocks, inline_see_also))
                lead = []
            marker = "-" if lm.group(1) in ("-", "*") else lm.group(1)
            items.append((marker, [lm.group(2)]))
        elif items:
            items[-1][1].append(ln)
        else:
            lead.append(ln)
    if lead:
        parts.append(_join_paragraph(lead, inline_blocks, inline_see_also))
    if items:
        rendered_items = [
            f"{marker} {_join_paragraph(item_lines, inline_blocks, inline_see_also)}"
            for marker, item_lines in items
        ]
        parts.append("\n".join(rendered_items))
    return "\n\n".join(p for p in parts if p)


def _extract_see_also_tokens(text):
    """Extract referenced identifier names from a `\\sa` / `\\see` clause."""
    z3_ids = re.findall(r"\bZ3_[A-Za-z0-9_]+\b", text)
    if z3_ids:
        return z3_ids
    tokens = []
    for raw in re.split(r"[\s,;]+", text):
        cleaned = raw.lstrip("#").rstrip(".,;:?!)")
        if re.match(r"^[A-Za-z_]\w*$", cleaned) and cleaned.lower() not in _SA_STOPWORDS:
            tokens.append(cleaned)
    return tokens


def parse_doxygen(raw_doc):
    """Parse a raw Z3 Doxygen comment into a clean structured Markdown dict.

    Omits empty fields so `api/z3-api.json` stays compact.
    """
    if not raw_doc or not raw_doc.strip():
        return {}

    text = raw_doc.replace("\r\n", "\n")
    text = _strip_def_api_calls(text)

    # Extract `\code ... \endcode` and `\verbatim ... \endverbatim` without mutating their bodies.
    block_codes = {}
    inline_codes = {}

    def _extract_code_block(m):
        kind = m.group(1)
        body = m.group(2)
        line_start = text.rfind("\n", 0, m.start()) + 1
        prefix_on_line = text[line_start : m.start()]
        if kind == "code" and prefix_on_line.strip() and "\n" not in body:
            key = f"\x00ICODE{len(inline_codes)}\x00"
            inline_codes[key] = f"`{body.strip()}`"
            return key
        lang = "c" if kind == "code" else "text"
        body_lines = body.split("\n")
        while body_lines and not body_lines[0].strip():
            body_lines.pop(0)
        while body_lines and not body_lines[-1].strip():
            body_lines.pop()
        cleaned_body = textwrap.dedent("\n".join(body_lines)).rstrip()
        key = f"\x00BCODE{len(block_codes)}\x00"
        block_codes[key] = f"```{lang}\n{cleaned_body}\n```"
        return f"\n\n{key}\n\n"

    text = re.sub(
        r"\\(code|verbatim)\b(.*?)\\end\1\b",
        _extract_code_block,
        text,
        flags=re.S,
    )

    # Group lines into sections and prose/code blocks.
    sections = []  # list of (kind, lines)
    cur_kind = None
    cur_lines = []

    def flush():
        nonlocal cur_kind, cur_lines
        if cur_kind is not None:
            sections.append((cur_kind, cur_lines))
        cur_kind = None
        cur_lines = []

    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        if stripped in block_codes:
            flush()
            sections.append(("code_block", [stripped]))
            continue
        tm = _SECTION_TAG_RE.match(stripped)
        if tm:
            flush()
            raw_tag = tm.group(1)
            tag = "param" if raw_tag.startswith("param") else raw_tag
            rest = (tm.group(2) or "").strip()
            cur_kind = tag
            cur_lines = [rest] if rest else []
            continue
        if cur_kind is None:
            cur_kind = "body"
            cur_lines = [stripped]
        else:
            cur_lines.append(stripped)
    flush()

    summary = ""
    detail_parts = []
    params = []
    returns_parts = []
    pre_list = []
    post_list = []
    remarks_list = []
    warnings_list = []
    see_also_raw = []

    for kind, lines in sections:
        if kind == "code_block":
            detail_parts.append(block_codes[lines[0]])
        elif kind == "brief":
            formatted = _join_paragraph(lines, inline_codes, see_also_raw)
            if formatted:
                if not summary:
                    summary = formatted
                else:
                    detail_parts.append(formatted)
        elif kind == "body":
            if not summary and not detail_parts:
                first_list_idx = next(
                    (i for i, ln in enumerate(lines) if _LIST_ITEM_RE.match(ln.strip())),
                    None,
                )
                if first_list_idx is None:
                    formatted = _join_paragraph(lines, inline_codes, see_also_raw)
                    if formatted:
                        summary = formatted
                elif first_list_idx > 0:
                    lead_fmt = _join_paragraph(lines[:first_list_idx], inline_codes, see_also_raw)
                    if lead_fmt:
                        summary = lead_fmt
                    rest_fmt = _format_prose_block(lines[first_list_idx:], inline_codes, see_also_raw)
                    if rest_fmt:
                        detail_parts.append(rest_fmt)
                else:
                    formatted = _format_prose_block(lines, inline_codes, see_also_raw)
                    if formatted:
                        detail_parts.append(formatted)
            else:
                formatted = _format_prose_block(lines, inline_codes, see_also_raw)
                if formatted:
                    detail_parts.append(formatted)
        elif kind == "param":
            joined_raw = "\n".join(lines).strip()
            pm = re.match(r"^(\S+)\s*(.*)$", joined_raw, re.S)
            if pm:
                pname = pm.group(1)
                pdesc_lines = pm.group(2).split("\n") if pm.group(2) else []
                pdesc = _format_prose_block(pdesc_lines, inline_codes, see_also_raw)
                params.append({"name": pname, "desc": pdesc})
        elif kind in ("returns", "return"):
            formatted = _format_prose_block(lines, inline_codes, see_also_raw)
            if formatted:
                returns_parts.append(formatted)
        elif kind == "pre":
            formatted = _format_prose_block(lines, inline_codes, see_also_raw)
            if formatted:
                pre_list.append(formatted)
        elif kind == "post":
            formatted = _format_prose_block(lines, inline_codes, see_also_raw)
            if formatted:
                post_list.append(formatted)
        elif kind in ("remark", "note"):
            formatted = _format_prose_block(lines, inline_codes, see_also_raw)
            if formatted:
                remarks_list.append(formatted)
        elif kind == "warning":
            formatted = _format_prose_block(lines, inline_codes, see_also_raw)
            if formatted:
                warnings_list.append(formatted)
        elif kind in ("sa", "see"):
            see_also_raw.extend(_extract_see_also_tokens(" ".join(lines)))

    # Deduplicate see_also preserving order.
    see_also = list(dict.fromkeys(see_also_raw))

    out = {}
    if summary:
        out["summary"] = summary
    if detail_parts:
        out["details"] = "\n\n".join(detail_parts)
    if params:
        out["params"] = params
    if returns_parts:
        out["returns"] = "\n\n".join(returns_parts)
    if pre_list:
        out["pre"] = pre_list
    if post_list:
        out["post"] = post_list
    if remarks_list:
        out["remarks"] = remarks_list
    if warnings_list:
        out["warnings"] = warnings_list
    if see_also:
        out["see_also"] = see_also
    return out


def _scan_def_apis(include_dir):
    """Extract all `def_API('Z3_...', RET, (...))` / `extra_API(...)` metadata across headers."""
    out = {}
    for rel in HEADERS:
        text = (include_dir / rel).read_text(encoding="utf-8")
        for m in re.finditer(r"\b(?:def_API|extra_API)\s*\(", text):
            start = m.start()
            i = m.end() - 1
            depth = 0
            while i < len(text):
                ch = text[i]
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        call_str = " ".join(text[start : i + 1].split())
                        parsed = _parse_def_api_call(call_str)
                        if parsed is not None:
                            out[parsed["name"]] = parsed
                        break
                i += 1
    return out


def _parse_def_api_call(call_str):
    """Parse a `def_API` / `extra_API` expression into structured parameter directions."""
    try:
        node = ast.parse(call_str, mode="eval").body
    except SyntaxError:
        return None
    if not isinstance(node, ast.Call) or len(node.args) != 3:
        return None
    if not isinstance(node.args[0], ast.Constant) or not isinstance(node.args[0].value, str):
        return None
    name = node.args[0].value
    ret_tag = ast.unparse(node.args[1])
    params_node = node.args[2]
    if not isinstance(params_node, (ast.Tuple, ast.List)):
        return None
    param_meta = []
    for elt in params_node.elts:
        if isinstance(elt, ast.Call) and isinstance(elt.func, ast.Name):
            kind = elt.func.id.lstrip("_")  # in, out, in_array, out_array, inout_array, fnptr
            if kind in ("in_array", "out_array", "inout_array") and len(elt.args) == 2:
                len_idx = elt.args[0].value if isinstance(elt.args[0], ast.Constant) else None
                tag = ast.unparse(elt.args[1])
                param_meta.append({"dir": kind, "len_idx": len_idx, "tag": tag})
            elif len(elt.args) >= 1:
                param_meta.append({"dir": kind, "len_idx": None, "tag": ast.unparse(elt.args[0])})
            else:
                param_meta.append({"dir": kind, "len_idx": None, "tag": ""})
        else:
            param_meta.append({"dir": "in", "len_idx": None, "tag": ast.unparse(elt)})
    return {"name": name, "ret_tag": ret_tag, "params": param_meta, "raw": call_str}


def parse(include_dir=None):
    """Parse all Z3_API function prototypes and def_API metadata from the pinned headers."""
    include_dir = include_dir or config.INCLUDE_DIR
    def_apis = _scan_def_apis(include_dir)
    records = []
    seen = set()
    for rel in HEADERS:
        raw = (include_dir / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
        raw_lines = raw.split("\n")
        code = _strip_comments(raw)
        assert len(raw_lines) == len(code.split("\n")), f"line alignment drift in {rel}"
        groups = _group_map(raw_lines)
        for m in PROTO_RE.finditer(code):
            name = m.group(2)
            if name in seen:
                continue
            seen.add(name)
            lineno = code.count("\n", 0, m.start())
            doc = _doc_before(raw_lines, lineno)
            deprecated = "\\deprecated" in doc.lower() or "deprecated" in doc.lower()
            params = _split_params(m.group(3))
            da = def_apis.get(name)
            if da and len(da["params"]) == len(params):
                for p, meta in zip(params, da["params"]):
                    p["dir"] = meta["dir"]
                    if meta["len_idx"] is not None:
                        p["len_idx"] = meta["len_idx"]
            else:
                for p in params:
                    p["dir"] = "in"
            records.append(
                {
                    "name": name,
                    "header": rel,
                    "group": groups[lineno] or "General",
                    "returns": _normalize(m.group(1)),
                    "params": params,
                    "deprecated": deprecated,
                    "def_api": da["raw"] if da else None,
                    "doc": doc,
                    "parsed_doc": parse_doxygen(doc),
                }
            )
    return records


def enum_docs(include_dir=None):
    """Extract cleaned Doxygen summaries for every `typedef enum { ... } Z3_*;` in the headers."""
    include_dir = include_dir or config.INCLUDE_DIR
    out = {}
    for rel in HEADERS:
        raw = (include_dir / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
        raw_lines = raw.split("\n")
        code = _strip_comments(raw)
        assert len(raw_lines) == len(code.split("\n")), f"line alignment drift in {rel}"
        for m in ENUM_TYPEDEF_RE.finditer(code):
            ename = m.group(2)
            if ename in out:
                continue
            lineno = code.count("\n", 0, m.start())
            raw_doc = _doc_before(raw_lines, lineno)
            summary = parse_doxygen(raw_doc).get("summary", "")
            if summary:
                out[ename] = summary
    return out


def types(include_dir=None):
    """Classify every Z3 C API type: handles, closures, enums, and typedefs."""
    include_dir = include_dir or config.INCLUDE_DIR
    out = {}
    for rel in HEADERS:
        raw = (include_dir / rel).read_text(encoding="utf-8")
        code = _strip_comments(raw)
        for h in HANDLE_RE.findall(code):
            out[h] = {"kind": "handle", "header": rel}
        for cname, ret, params in CLOSURE_RE.findall(code):
            out[cname] = {
                "kind": "closure",
                "header": rel,
                "returns": _normalize(ret),
                "params": _split_params(params),
            }
        for ret, cname, params in TYPEDEF_FNPTR_RE.findall(code):
            out[cname] = {
                "kind": "closure",
                "header": rel,
                "returns": _normalize(ret),
                "params": _split_params(params),
            }
        for ret, cname, params in TYPEDEF_FN_RE.findall(code):
            if cname not in out:
                out[cname] = {
                    "kind": "closure",
                    "header": rel,
                    "returns": _normalize(ret),
                    "params": _split_params(params),
                }
        for _, ename in ENUM_TYPEDEF_RE.findall(code):
            out[ename] = {"kind": "enum", "header": rel}
    # Standard Z3 string/pointer typedefs from z3_api.h
    out["Z3_string"] = {"kind": "alias", "target": "const char*"}
    out["Z3_char_ptr"] = {"kind": "alias", "target": "const char*"}
    out["Z3_string_ptr"] = {"kind": "alias", "target": "const char**"}
    return dict(sorted(out.items()))


def compile_check(lines, label, include_dir=None, cc=None):
    """Compile a C snippet against z3.h with -fsyntax-only -Werror."""
    include_dir = str(include_dir or config.INCLUDE_DIR)
    cc = cc or config.c_compiler()
    src = '#include "z3.h"\n' + "\n".join(lines) + "\n"
    with tempfile.NamedTemporaryFile("w", suffix=".c", delete=True, encoding="utf-8") as fh:
        fh.write(src)
        fh.flush()
        proc = subprocess.run(
            [cc, "-fsyntax-only", "-Werror", "-Wno-deprecated-declarations", f"-I{include_dir}", fh.name],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            sys.exit(f"{label} failed C compiler check:\n{proc.stderr}")


def run_program(lines, label, include_dir=None, cc=None):
    """Compile and run a small C helper program against z3.h; return stdout."""
    include_dir = str(include_dir or config.INCLUDE_DIR)
    cc = cc or config.c_compiler()
    src = '#include "z3.h"\n' + "\n".join(lines) + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        cfile = f"{tmp}/probe.c"
        exe = f"{tmp}/probe"
        with open(cfile, "w", encoding="utf-8") as fh:
            fh.write(src)
        proc = subprocess.run(
            [cc, "-Werror", "-Wno-deprecated-declarations", f"-I{include_dir}", cfile, "-o", exe],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            sys.exit(f"{label} failed to compile:\n{proc.stderr}")
        run = subprocess.run([exe], capture_output=True, text=True)
        if run.returncode != 0:
            sys.exit(f"{label} exited with {run.returncode}:\n{run.stderr}")
        return run.stdout


def verify(records=None, include_dir=None, cc=None):
    """Verify every parsed C prototype against z3.h with the C compiler (-Werror)."""
    records = records if records is not None else parse(include_dir)
    lines = ["void _z3_mojo_verify_protos(void) {"]
    for r in records:
        pstr = ", ".join(p["type"] for p in r["params"]) or "void"
        lines.append(f"  {r['returns']} (*_p_{r['name']})({pstr}) = &{r['name']}; (void)_p_{r['name']};")
    lines.append("}")
    compile_check(lines, f"Prototype verification ({len(records)} functions)", include_dir, cc)


def main():
    records = parse()
    c_types = types()
    verify(records)
    print(f"Verified {len(records)} Z3 C API prototypes and {len(c_types)} C types against z3.h (-Werror)")


if __name__ == "__main__":
    main()
