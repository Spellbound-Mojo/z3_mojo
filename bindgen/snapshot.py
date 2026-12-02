"""Build and validate the committed Z3 API snapshot (`api/z3-api.json`).

Extracts:
  1. Every Z3_API function prototype across all 9 headers, verified with `-Werror`.
  2. Every Z3 C type (handles, closures, enums, string aliases).
  3. Every Z3 enum with exact values dumped from the C compiler.
  4. Handle ownership classification (auto-detected + verified against overrides.toml).
  5. Cross-platform export verification and ELF/Mach-O native library inventory across
     all platforms pinned in `z3-version.toml` (`linux-64`, `linux-aarch64`, `osx-arm64`).

Usage:
    python -m bindgen.snapshot           # generate and write api/z3-api.json
    python -m bindgen.snapshot --check   # completeness & staleness gate (no write)
"""

import argparse
import json
import sys

from . import c_headers, c_library, config, enums, gen_api


def _classify_handles(c_types, c_functions, ov):
    """Classify every handle type's ownership; fail on unclassified or stale overrides."""
    fn_names = set(c_functions)
    ov_handles = ov.get("handles", {})
    handles = {}
    errors = []

    all_handle_names = sorted(t for t, info in c_types.items() if info["kind"] == "handle")
    for h in all_handle_names:
        base = h.removeprefix("Z3_")
        inc_fn = f"Z3_{base}_inc_ref"
        dec_fn = f"Z3_{base}_dec_ref"
        del_fn = f"Z3_del_{base}"
        if h in ov_handles:
            entry = dict(ov_handles[h])
            if "del_fn" in entry and entry["del_fn"] not in fn_names:
                errors.append(f"override handle {h}: del_fn `{entry['del_fn']}` not in Z3 headers")
            handles[h] = entry
        elif inc_fn in fn_names and dec_fn in fn_names:
            handles[h] = {"ownership": "refcounted", "inc_ref": inc_fn, "dec_ref": dec_fn}
        elif del_fn in fn_names:
            handles[h] = {"ownership": "explicit_del", "del_fn": del_fn}
        else:
            errors.append(f"handle `{h}` has no inferred ownership; add it to bindgen/overrides.toml")

    for h in sorted(ov_handles):
        if h not in all_handle_names:
            errors.append(f"stale override in [handles]: `{h}` is no longer in Z3 headers")

    for fn in ov.get("raw_error_skip", {}).get("functions", []):
        if fn not in fn_names:
            errors.append(f"stale override in [raw_error_skip]: `{fn}` is no longer in Z3 headers")

    for fn in ov.get("raw_exclude", {}).get("functions", {}):
        if fn not in fn_names:
            errors.append(f"stale override in [raw_exclude]: `{fn}` is no longer in Z3 headers")

    for fn in ov.get("public_exclude", {}):
        if fn not in fn_names:
            errors.append(f"stale override in [public_exclude]: `{fn}` is no longer in Z3 headers")

    return handles, errors


def build_snapshot():
    pin = config.pinned()
    ov = config.overrides()

    records = c_headers.parse()
    c_headers.verify(records)
    c_types = c_headers.types()
    enum_map = enums.values()
    enum_doc_map = c_headers.enum_docs()

    c_functions = {}
    for r in records:
        c_functions[r["name"]] = {
            "header": r["header"],
            "group": r["group"],
            "returns": r["returns"],
            "params": r["params"],
            "deprecated": r["deprecated"],
            "def_api": r["def_api"],
            "doc": r["parsed_doc"],
            "library": "libz3",
        }

    # Verify every declared C API function is exported on EVERY supported platform.
    native_libraries = {}
    all_names = list(c_functions.keys())
    export_errors = []
    for target in sorted(pin["binary"]):
        bin_dir = config.binary_dir(target) / "bin"
        if not bin_dir.is_dir():
            export_errors.append(f"missing fetched binary dir for {target}: {bin_dir} (run `pixi run fetch`)")
            continue
        found = c_library.exports(all_names, bin_dir=bin_dir)
        missing = sorted(set(all_names) - set(found))
        if missing:
            export_errors.append(
                f"{target} libz3 missing {len(missing)} declared symbols: {', '.join(missing[:10])}"
            )
        native_libraries[target] = c_library.native_inventory(bin_dir=bin_dir)

    handles, handle_errors = _classify_handles(c_types, c_functions, ov)
    errors = export_errors + handle_errors

    snap = {
        "z3": {
            "version": pin["version"],
            "tag": pin["tag"],
            "commit": pin["commit"],
        },
        "c_functions": dict(sorted(c_functions.items())),
        "c_types": c_types,
        "handles": handles,
        "enums": {
            c_enum: {
                "mojo_name": info["mojo_name"],
                **({"doc": enum_doc_map[c_enum]} if enum_doc_map.get(c_enum) else {}),
                "values": {m_name: val for m_name, _, val in info["entries"]},
            }
            for c_enum, info in enum_map.items()
        },
        "native_libraries": native_libraries,
    }
    pub_bindings, _ = gen_api.classify_public(snap, ov)
    for fn_name, binfo in pub_bindings.items():
        snap["c_functions"][fn_name]["public_binding"] = binfo
        if binfo["status"] == "unresolved":
            errors.append(f"unresolved public binding for `{fn_name}`: {binfo.get('reason', '')}")
    return snap, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Run completeness & staleness gate without writing")
    args = parser.parse_args()

    snap, errors = build_snapshot()
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    if args.check:
        if config.SNAPSHOT_FILE.exists():
            committed = json.loads(config.SNAPSHOT_FILE.read_text(encoding="utf-8"))
            if committed != snap:
                print(
                    "ERROR: api/z3-api.json is out of date with fetched Z3 headers; run `pixi run generate`",
                    file=sys.stderr,
                )
                sys.exit(1)
        counts = {}
        for fn in snap["c_functions"].values():
            st = fn["public_binding"]["status"]
            counts[st] = counts.get(st, 0) + 1
        cov = ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
        print(
            f"OK: z3 {snap['z3']['version']} | {len(snap['c_functions'])} C functions ({cov}) | "
            f"{len(snap['handles'])} handles | {len(snap['enums'])} enums | "
            f"{len(snap['native_libraries'])} platforms verified"
        )
        return

    config.API_DIR.mkdir(parents=True, exist_ok=True)
    config.SNAPSHOT_FILE.write_text(json.dumps(snap, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(
        f"Wrote {config.SNAPSHOT_FILE.relative_to(config.ROOT)} "
        f"({len(snap['c_functions'])} C functions, {len(snap['handles'])} handles, "
        f"{len(snap['enums'])} enums, {len(snap['native_libraries'])} platforms)"
    )


if __name__ == "__main__":
    main()
