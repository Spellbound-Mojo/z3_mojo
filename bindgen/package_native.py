"""Stage the snapshot's native `libz3` shared library and license notices.

Used by `recipes/z3_mojo/recipe.yaml` and by local packaging unit tests.
Verifies the release binary SHA-256 against `api/z3-api.json` before copying.

Usage:
    python bindgen/package_native.py --release third_party/z3 --prefix /tmp/stage
"""

import argparse
import json
from pathlib import Path
import shutil
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bindgen import c_library, config


def stage(release, prefix, project=config.ROOT, target=None):
    target = target or config.platform_name()
    snapshot = json.loads((project / "api/z3-api.json").read_text(encoding="utf-8"))
    if target not in snapshot["native_libraries"]:
        raise ValueError(f"unsupported package platform: {target}")
    bin_dir = release / "bin"
    inventory = c_library.native_inventory(bin_dir)
    if inventory != snapshot["native_libraries"][target]:
        raise ValueError("release libz3 differs from the committed api/z3-api.json snapshot")
    z3_license = release / "LICENSE.txt"
    if not z3_license.is_file():
        raise ValueError("release is missing LICENSE.txt")
    for name in ("LICENSE", "NOTICE"):
        if not (project / name).is_file():
            raise ValueError(f"project is missing {name}")

    dest = prefix / "lib/z3_mojo"
    lic = prefix / "share/licenses/z3_mojo"
    if dest.exists() or lic.exists():
        raise ValueError("native library or license destination already exists")
    (dest / "lib").mkdir(parents=True)
    lic.mkdir(parents=True)

    external = sorted({dep for info in inventory.values() for dep in info.get("needed", [])})
    for name in inventory:
        shutil.copy2(bin_dir / name, dest / "lib" / name)
    shutil.copy2(z3_license, lic / "z3-LICENSE.txt")
    for name in ("LICENSE", "NOTICE"):
        shutil.copy2(project / name, lic / name)

    manifest = dict(
        z3=snapshot["z3"],
        platform=target,
        libraries=inventory,
        external_dependencies=external,
        license_files=sorted(str(p.relative_to(lic)) for p in lic.rglob("*") if p.is_file()),
    )
    (dest / "native-libraries.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    parser.add_argument("--prefix", type=Path, required=True)
    parser.add_argument("--platform", default=config.platform_name(), help="Target conda platform")
    args = parser.parse_args()
    manifest = stage(args.release.resolve(), args.prefix.resolve(), target=args.platform)
    print(f"Staged {len(manifest['libraries'])} native libraries for {manifest['platform']}")
    print("External dependencies: " + ", ".join(manifest["external_dependencies"]))


if __name__ == "__main__":
    main()
