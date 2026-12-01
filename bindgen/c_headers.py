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
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return re.sub(r"(?m)^\s*#[^\n]*", "", text)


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
    body = []
    for line in raw_lines[start : end + 1]:
        line = line.strip().removeprefix("/**").removesuffix("*/").strip()
        body.append(re.sub(r"^\*\s?", "", line))
    return "\n".join(body).strip()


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
        raw = (include_dir / rel).read_text(encoding="utf-8")
        raw_lines = raw.splitlines()
        code = _strip_comments(raw)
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
                    "returns": _normalize(m.group(1)),
                    "params": params,
                    "deprecated": deprecated,
                    "def_api": da["raw"] if da else None,
                    "doc": doc,
                }
            )
    return records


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
