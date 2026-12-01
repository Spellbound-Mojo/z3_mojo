"""Summarize the Z3 API difference between two snapshots.

Used for Z3 upgrade pull requests: compares the committed snapshot
(`HEAD:api/z3-api.json`) with the freshly generated one and prints Markdown.

Usage:
    python -m bindgen.diff                  # HEAD:api/z3-api.json vs working tree
    python -m bindgen.diff OLD.json NEW.json
"""

import json
import subprocess
import sys

from . import config


def _load_head():
    rel = config.SNAPSHOT_FILE.relative_to(config.ROOT)
    out = subprocess.run(
        ["git", "show", f"HEAD:{rel}"], cwd=config.ROOT, capture_output=True, text=True
    )
    if out.returncode != 0:
        sys.exit(f"cannot read {rel} at HEAD: {out.stderr.strip()}")
    return json.loads(out.stdout)


def _sig(r):
    return f"{r['returns']} ({', '.join(p['type'] for p in r['params'])})"


def diff(old, new):
    lines = [f"## Z3 API changes: {old['z3']['version']} -> {new['z3']['version']}", ""]

    def block(title, items):
        if items:
            lines.extend([f"### {title} ({len(items)})", ""] + items + [""])

    oc, nc = old["c_functions"], new["c_functions"]
    block("C functions added", [f"- `{n}` {_sig(nc[n])}" for n in nc if n not in oc])
    block("C functions removed", [f"- `{n}`" for n in oc if n not in nc])
    block(
        "C signatures changed",
        [f"- `{n}`: {_sig(oc[n])} -> {_sig(nc[n])}" for n in nc if n in oc and _sig(oc[n]) != _sig(nc[n])],
    )
    block(
        "C functions newly deprecated",
        [f"- `{n}`" for n in nc if nc[n].get("deprecated") and not oc.get(n, {}).get("deprecated")],
    )
    block(
        "Public API binding changes",
        [
            f"- `{n}`: {oc[n].get('public_binding')} -> {nc[n].get('public_binding')}"
            for n in nc
            if n in oc and oc[n].get("public_binding") != nc[n].get("public_binding")
        ],
    )

    oh, nh = old.get("handles", {}), new.get("handles", {})
    block(
        "Handle ownership changes",
        [
            f"- `{h}`: {oh.get(h, {}).get('ownership', 'absent')} -> {nh.get(h, {}).get('ownership', 'absent')}"
            for h in sorted(set(oh) | set(nh))
            if oh.get(h) != nh.get(h)
        ],
    )

    enum_items = []
    for e in sorted(set(old.get("enums", {})) | set(new.get("enums", {}))):
        ov = old.get("enums", {}).get(e, {}).get("values", {})
        nv = new.get("enums", {}).get(e, {}).get("values", {})
        added = [k for k in nv if k not in ov]
        removed = [k for k in ov if k not in nv]
        changed = [k for k in nv if k in ov and nv[k] != ov[k]]
        if added:
            enum_items.append(f"- `{e}`: added " + ", ".join(added))
        if removed:
            enum_items.append(f"- `{e}`: removed " + ", ".join(removed))
        if changed:
            enum_items.append(f"- `{e}`: renumbered " + ", ".join(f"{k} {ov[k]}->{nv[k]}" for k in changed))
    block("Enum changes", enum_items)

    on, nn = old.get("native_libraries", {}), new.get("native_libraries", {})
    native_items = []
    for plat in sorted(set(on) | set(nn)):
        if on.get(plat) != nn.get(plat):
            old_needed = [n for info in on.get(plat, {}).values() for n in info.get("needed", [])]
            new_needed = [n for info in nn.get(plat, {}).values() for n in info.get("needed", [])]
            if old_needed != new_needed:
                native_items.append(f"- `{plat}` NEEDED: {old_needed} -> {new_needed}")
            else:
                native_items.append(f"- `{plat}` binary updated")
    block("Native library changes", native_items)

    if len(lines) == 2:
        lines.append("No API changes.")
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) == 3:
        old, new = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:])
    elif len(sys.argv) == 1:
        old, new = _load_head(), json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
    else:
        sys.exit(__doc__)
    sys.stdout.write(diff(old, new))


if __name__ == "__main__":
    main()
