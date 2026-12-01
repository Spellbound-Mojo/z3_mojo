"""Inspect Z3's native shared libraries across all supported platforms.

Uses LLVM tools (`llvm-nm`, `llvm-readelf`, `llvm-objdump`) so Linux can
inspect macOS Mach-O binaries and vice versa without executing foreign code.
Every supported release archive must export the same Z3 C API symbols.

Usage: python -m bindgen.c_library
"""

import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from . import c_headers, config


def _tool(name):
    local = Path(sys.prefix) / "bin" / name
    found = str(local) if local.is_file() else shutil.which(name)
    if not found:
        raise RuntimeError(f"native extraction needs {name}; install llvm-tools via Pixi")
    return found


def _inspect(tool, *args):
    return subprocess.check_output(
        [_tool(tool), *map(str, args)],
        text=True,
        env={**os.environ, "LC_ALL": "C"},
    )


def library_stem(filename):
    """Remove the platform suffix and numeric ABI version from a library name."""
    return re.sub(r"(?:\.so(?:\.\d+)*|(?:\.\d+)*\.dylib)$", "", filename)


def _elf_metadata(path):
    dynamic = _inspect("llvm-readelf", "-d", path)
    versions = _inspect("llvm-readelf", "--version-info", path)
    tags = {}
    for tag, value in re.findall(r"\((NEEDED|SONAME|RPATH|RUNPATH)\).*?\[([^\]]+)\]", dynamic):
        tags.setdefault(tag, []).append(value)
    return dict(
        soname=tags.get("SONAME", []),
        needed=tags.get("NEEDED", []),
        rpath=tags.get("RPATH", []),
        runpath=tags.get("RUNPATH", []),
        symbol_versions=sorted(set(re.findall(r"Name: ((?:GLIBC|GLIBCXX|CXXABI)_[\d.]+)", versions))),
    )


def _macho_metadata(path):
    headers = _inspect("llvm-objdump", "--macho", "--private-headers", path)
    tags, minimum_os = {}, []
    for block in re.split(r"(?m)^Load command \d+\n", headers)[1:]:
        command = re.search(r"(?m)^\s*cmd (LC_\w+)\s*$", block)
        if not command:
            continue
        kind = command[1]
        if kind in ("LC_BUILD_VERSION", "LC_VERSION_MIN_MACOSX"):
            field = "minos" if kind == "LC_BUILD_VERSION" else "version"
            value = re.search(rf"(?m)^\s*{field} ([\d.]+)$", block)
            if value:
                minimum_os.append(value[1])
        field = "path" if kind == "LC_RPATH" else "name"
        if kind == "LC_RPATH" or kind.endswith("_DYLIB"):
            value = re.search(rf"(?m)^\s*{field} (.+) \(offset \d+\)$", block)
            if value:
                tags.setdefault(kind, []).append(value[1])
    return dict(
        soname=tags.get("LC_ID_DYLIB", []),
        needed=[v for k, values in tags.items() if k.endswith("_DYLIB") and k != "LC_ID_DYLIB" for v in values],
        rpath=tags.get("LC_RPATH", []),
        runpath=[],
        symbol_versions=[],
        minimum_os=sorted(set(minimum_os)),
    )


def native_inventory(bin_dir=None):
    """Extract byte identities and ELF/Mach-O metadata for `libz3` in a Z3 release `bin/`."""
    bin_dir = bin_dir or config.BINARY_DIR / "bin"
    result = {}
    for path in sorted(bin_dir.iterdir()):
        if not path.is_file():
            continue
        stem = library_stem(path.name)
        if stem != "libz3" or path.name not in ("libz3.so", "libz3.dylib"):
            continue
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        metadata = _macho_metadata(path) if path.suffix == ".dylib" else _elf_metadata(path)
        result[path.name] = dict(
            sha256=digest,
            size=path.stat().st_size,
            aliases=[],
            **metadata,
        )
    if not result:
        raise ValueError(f"no libz3 shared library in {bin_dir}")
    return result


def exports(names, bin_dir=None):
    """Return {C function: 'libz3'} for all `names` exported by `libz3` in `bin_dir`."""
    bin_dir = bin_dir or config.BINARY_DIR / "bin"
    wanted = set(names)
    out = {}
    for path in sorted(bin_dir.iterdir()):
        if path.name not in ("libz3.so", "libz3.dylib"):
            continue
        args = ["--defined-only", "--extern-only", "--format=posix"]
        if path.suffix != ".dylib":
            args.append("--dynamic")
        for line in _inspect("llvm-nm", *args, path).splitlines():
            symbol = line.split()[0]
            if path.suffix == ".dylib":
                symbol = symbol.removeprefix("_")
            symbol = symbol.split("@")[0]
            if symbol in wanted:
                out[symbol] = "libz3"
    return out


def main():
    names = [r["name"] for r in c_headers.parse()]
    found = exports(names)
    missing = sorted(set(names) - set(found))
    print(f"{len(found)}/{len(names)} Z3 C API functions exported by libz3")
    if missing:
        print(f"Not exported ({len(missing)}): {', '.join(missing[:20])}")


if __name__ == "__main__":
    main()
