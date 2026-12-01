"""Repository paths and the pinned Z3 release."""

import json
import os
import pathlib
import platform
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "z3-version.toml"
OVERRIDES_FILE = ROOT / "bindgen" / "overrides.toml"

THIRD_PARTY = ROOT / "third_party"
BINARY_DIR = THIRD_PARTY / "z3"
SOURCE_DIR = THIRD_PARTY / "z3-src"
INCLUDE_DIR = BINARY_DIR / "include"

ENV_PREFIX = pathlib.Path(sys.prefix)
APN_PACKAGE_DIR = ENV_PREFIX / "lib" / "mojo"

API_DIR = ROOT / "api"
SNAPSHOT_FILE = API_DIR / "z3-api.json"

PACKAGE_DIR = ROOT / "src" / "z3_mojo"
ENUMS_FILE = PACKAGE_DIR / "enums.mojo"
RAW_FILE = PACKAGE_DIR / "_c" / "raw.mojo"


def pinned():
    """Return the parsed z3-version.toml."""
    with open(VERSION_FILE, "rb") as fh:
        return tomllib.load(fh)


def platform_name():
    """Conda platform for the native toolchain and solver."""
    targets = {
        ("Linux", "x86_64"): "linux-64",
        ("Linux", "aarch64"): "linux-aarch64",
        ("Linux", "arm64"): "linux-aarch64",
        ("Darwin", "arm64"): "osx-arm64",
    }
    try:
        return targets[platform.system(), platform.machine()]
    except KeyError:
        raise RuntimeError("z3_mojo supports Linux x86-64/ARM64 and macOS Apple Silicon") from None


def library_filename(stem="libz3", target=None):
    """Unversioned shared-library filename for a conda target."""
    return stem + (".dylib" if (target or platform_name()).startswith("osx-") else ".so")


def binary_dir(target):
    """Keep the host build at the runtime's checkout discovery path."""
    return BINARY_DIR if target == platform_name() else THIRD_PARTY / ("z3-" + target)


def overrides():
    """Return the parsed bindgen/overrides.toml."""
    with open(OVERRIDES_FILE, "rb") as fh:
        return tomllib.load(fh)


def c_compiler():
    return os.environ.get("CC", "cc")
