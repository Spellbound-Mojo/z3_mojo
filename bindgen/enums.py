"""Generate src/z3_mojo/enums.mojo from the pinned Z3 C headers.

The numeric values are never computed by parsing. Enumerator names are
collected from the headers, then a tiny C program compiled against `z3.h`
prints every enumerator's exact integer value. This stays correct across
all future Z3 releases even if upstream inserts or renumbers values.

Usage: python -m bindgen.enums
"""

import re

from . import c_headers, config

ENUM_NAME_MAP = {
    "Z3_lbool": ("Lbool", "Z3_L_"),
    "Z3_symbol_kind": ("SymbolKind", "Z3_"),
    "Z3_parameter_kind": ("ParameterKind", "Z3_PARAMETER_"),
    "Z3_sort_kind": ("SortKind", "Z3_"),
    "Z3_ast_kind": ("AstKind", "Z3_"),
    "Z3_decl_kind": ("DeclKind", "Z3_OP_"),
    "Z3_param_kind": ("ParamKind", "Z3_PK_"),
    "Z3_ast_print_mode": ("AstPrintMode", "Z3_PRINT_"),
    "Z3_error_code": ("ErrorCode", "Z3_"),
    "Z3_goal_prec": ("GoalPrec", "Z3_GOAL_"),
}


def _to_pascal(c_name):
    if c_name in ENUM_NAME_MAP:
        return ENUM_NAME_MAP[c_name][0]
    base = c_name.removeprefix("Z3_")
    return "".join(part.capitalize() for part in base.split("_"))


def _member_name(c_enum, c_entry):
    prefix = ENUM_NAME_MAP.get(c_enum, (None, "Z3_"))[1]
    name = c_entry.removeprefix(prefix) if c_entry.startswith(prefix) else c_entry.removeprefix("Z3_")
    if name and name[0].isdigit():
        name = "OP_" + name
    return name


def collect(include_dir=None):
    """Return [(c_enum_name, mojo_name, [(c_entry, mojo_member), ...])] in header order."""
    include_dir = include_dir or config.INCLUDE_DIR
    out = []
    for rel in c_headers.HEADERS:
        raw = (include_dir / rel).read_text(encoding="utf-8")
        code = c_headers._strip_comments(raw)
        for body, c_enum in c_headers.ENUM_TYPEDEF_RE.findall(code):
            entries = []
            for item in body.split(","):
                item = item.strip()
                if not item:
                    continue
                c_entry = item.split("=")[0].strip()
                if re.fullmatch(r"Z3_[A-Za-z0-9_]+", c_entry):
                    entries.append((c_entry, _member_name(c_enum, c_entry)))
            if entries:
                out.append((c_enum, _to_pascal(c_enum), entries))
    return out


def values(include_dir=None, cc=None):
    """Compile and run a C program against z3.h to dump every enumerator value.

    Returns {c_enum_name: {"mojo_name": str, "entries": [(mojo_member, c_entry, int_val), ...]}}.
    """
    collected = collect(include_dir)
    lines = ["#include <stdio.h>", "int main(void) {"]
    for c_enum, _, entries in collected:
        for c_entry, m_name in entries:
            lines.append(
                f'  printf("%s|%s|%s|%lld\\n", "{c_enum}", "{m_name}", "{c_entry}", (long long){c_entry});'
            )
    lines += ["  return 0;", "}"]
    raw = c_headers.run_program(lines, "Z3 enum value extraction", include_dir, cc)
    by_enum = {c_enum: {"mojo_name": mojo_name, "entries": []} for c_enum, mojo_name, _ in collected}
    for row in raw.splitlines():
        c_enum, m_name, c_entry, val = row.split("|")
        by_enum[c_enum]["entries"].append((m_name, c_entry, int(val)))
    return by_enum


def emit_enum(c_enum, mojo_name, entries):
    """Emit one Mojo enum struct (`Int32` wrapper with comptime members, Eq, Hash, Writable)."""
    first_m, _, first_v = entries[0]
    out = [
        "@fieldwise_init",
        f"struct {mojo_name}(ImplicitlyCopyable, Equatable, Hashable, Writable):",
        f'    """The Z3 `{mojo_name}` (C enum `{c_enum}`).',
        "",
        f"    Prints as `{mojo_name}.{first_m}`; `repr` is `<{mojo_name}.{first_m}: {first_v}>`.",
        '    """',
        "",
        "    var value: Int32",
        "",
    ]
    seen_members = set()
    unique_by_val = []
    seen_vals = set()
    for m_name, _, val in entries:
        if m_name in seen_members:
            continue
        seen_members.add(m_name)
        out.append(f"    comptime {m_name} = {mojo_name}({val})")
        if val not in seen_vals:
            seen_vals.add(val)
            unique_by_val.append((val, m_name))

    out += [
        "",
        "    def __eq__(self, other: Self) -> Bool:",
        "        return self.value == other.value",
        "",
        "    def __ne__(self, other: Self) -> Bool:",
        "        return self.value != other.value",
        "",
        "    def __hash__[H: Hasher](self, mut hasher: H):",
        "        self.value.__hash__(hasher)",
        "",
        "    def _name(self) -> StaticString:",
        '        """Return the member name, or "" for an unknown integer value."""',
    ]
    # Sparse-safe lookup (Z3_decl_kind has sparse hex blocks like 0x100, 0x200, ..., 0x1000).
    for idx, (val, m_name) in enumerate(unique_by_val):
        kw = "if" if idx == 0 else "elif"
        out.append(f"        {kw} self.value == {val}:")
        out.append(f'            return "{m_name}"')
    out += [
        '        return ""',
        "",
        "    def write_to(self, mut writer: Some[Writer]):",
        '        """Write the qualified member name, or the numeric value for an unknown member."""',
        "        var name = self._name()",
        "        if name:",
        f'            writer.write("{mojo_name}.", name)',
        "        else:",
        f'            writer.write("{mojo_name}(", self.value, ")")',
        "",
        "    def write_repr_to(self, mut writer: Some[Writer]):",
        '        """Include the numeric value alongside the member name in debug output."""',
        "        var name = self._name()",
        "        if name:",
        f'            writer.write("<{mojo_name}.", name, ": ", self.value, ">")',
        "        else:",
        f'            writer.write("{mojo_name}(", self.value, ")")',
    ]
    return out


def emit_mojo(enum_map, version):
    out = [
        f"# Generated by bindgen.enums from the Z3 {version} C headers. Do not edit.",
        "# Regenerate with `pixi run generate`.",
        '"""Z3 C API enumerations, extracted and verified against the pinned Z3 release."""',
        "",
        "from std.hash import Hasher",
        "",
    ]
    for c_enum, info in enum_map.items():
        out += [""] + emit_enum(c_enum, info["mojo_name"], info["entries"])
    return "\n".join(out) + "\n"


def main():
    pin = config.pinned()
    enum_map = values()
    text = emit_mojo(enum_map, pin["version"])
    config.ENUMS_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.ENUMS_FILE.write_text(text, encoding="utf-8")
    total = sum(len(info["entries"]) for info in enum_map.values())
    print(f"Wrote {config.ENUMS_FILE.relative_to(config.ROOT)} ({len(enum_map)} enums, {total} entries)")


if __name__ == "__main__":
    main()
