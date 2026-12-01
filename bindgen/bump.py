"""Move the pin in z3-version.toml to a new Z3 release.

Resolves the release tag and commit, downloads the binary and source
archives, computes their sha256, and rewrites z3-version.toml,
recipes/z3_mojo/recipe.yaml, and the PyPI pin of the oracle environment
in pixi.toml. Run `pixi run generate` afterwards and review
`pixi run api-diff`.

Usage:
    python -m bindgen.bump                     # latest Z3 release
    python -m bindgen.bump 5.3.3               # a specific version
    python -m bindgen.bump --refresh-binaries  # refresh builds of the current release

Prints `bumped <old> -> <new>` or `up to date <version>`. Set GITHUB_TOKEN
to avoid GitHub API rate limits.
"""

import argparse
import hashlib
import json
import os
import re
import urllib.request

from . import config

REPO = "Z3Prover/z3"
RECIPE = config.ROOT / "recipes" / "z3_mojo" / "recipe.yaml"

# Match official Z3 prebuilt release zips for our three conda platforms,
# tolerating upstream glibc / macOS SDK minor-version bumps.
ASSET_PATTERNS = {
    "linux-64": re.compile(r"^z3-[^-]+-x64-glibc-[\d.]+\.zip$"),
    "linux-aarch64": re.compile(r"^z3-[^-]+-arm64-glibc-[\d.]+\.zip$"),
    "osx-arm64": re.compile(r"^z3-[^-]+-arm64-osx-[\d.]+\.zip$"),
}


def _api(path):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}")
    req.add_header("Accept", "application/vnd.github+json")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def _sha256(url):
    print(f"hashing {url}", flush=True)
    h = hashlib.sha256()
    with urllib.request.urlopen(url) as resp:
        while chunk := resp.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _commit(tag):
    ref = _api(f"git/ref/tags/{tag}")["object"]
    while ref["type"] == "tag":
        ref = _api(f"git/tags/{ref['sha']}")["object"]
    return ref["sha"]


def release_binaries(release, current=None):
    """Select supported official shared builds and hash newly selected assets."""
    binaries = {}
    for target, pattern in ASSET_PATTERNS.items():
        matches = [a for a in release["assets"] if pattern.fullmatch(a["name"])]
        if len(matches) != 1:
            raise RuntimeError(
                f"expected 1 asset for {target} matching {pattern.pattern}, "
                f"found {[a['name'] for a in matches]}"
            )
        asset = matches[0]
        url = asset["browser_download_url"]
        previous = (current or {}).get(target, {})
        digest = previous["sha256"] if previous.get("url") == url else _sha256(url)
        binaries[target] = dict(
            url=url,
            sha256=digest,
            root=asset["name"].removesuffix(".zip"),
        )
    return {target: binaries[target] for target in sorted(binaries)}


def render(version, tag, commit, binaries, src_sha):
    binary_sections = "\n".join(
        f'[binary.{target}]\nurl = "{spec["url"]}"\nsha256 = "{spec["sha256"]}"\nroot = "{spec["root"]}"\n'
        for target, spec in binaries.items()
    )
    return f'''# The Z3 release that the bindings are generated from.
#
# Single source of truth: every bindgen step reads this file, and
# `pixi run bump` rewrites it when Z3 publishes a new release.
# Do not edit by hand.
version = "{version}"
tag = "{tag}"
commit = "{commit}"

# Official prebuilt shared libraries, selected and hashed from the release.
{binary_sections}
# Source archive of the same tag. Only the files listed in
# bindgen/fetch.py:SOURCE_PATHS are extracted.
[source]
url = "https://github.com/{REPO}/archive/refs/tags/{tag}.tar.gz"
sha256 = "{src_sha}"
root = "z3-{tag}"
'''


def _update_recipe(recipe_text, version, unchanged, binaries):
    if not unchanged:
        recipe_text = re.sub(r'(?m)^(  version: )"[^"]*"', rf'\g<1>"{version}.0"', recipe_text)
    recipe_text = re.sub(r'(z3_version: )"[^"]*"', rf'\g<1>"{version}"', recipe_text)
    for target, spec in binaries.items():
        pat = re.compile(
            rf'(if: target_platform == "{re.escape(target)}"\n\s+then:\n\s+url: )[^\n]+(\n\s+sha256: )\w+'
        )
        recipe_text, count = pat.subn(rf'\g<1>{spec["url"]}\g<2>{spec["sha256"]}', recipe_text)
        if count != 1:
            raise RuntimeError(f"recipe must select exactly one source for {target}")
    return recipe_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", nargs="?")
    parser.add_argument(
        "--refresh-binaries",
        action="store_true",
        help="Refresh supported binary assets, preserving the current version by default",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Initialize z3-version.toml even if it does not yet exist",
    )
    args = parser.parse_args()
    current = config.pinned() if config.VERSION_FILE.exists() else None
    requested = args.version or (current["version"] if (args.refresh_binaries and current) else None)
    release = _api(f"releases/tags/z3-{requested}" if requested else "releases/latest")
    tag = release["tag_name"]
    version = tag.removeprefix("z3-")
    if current and version == current["version"] and not args.refresh_binaries and not args.init:
        print(f"up to date {version}")
        return
    unchanged = bool(current and version == current["version"])
    commit = _commit(tag)
    if unchanged and commit != current["commit"]:
        raise RuntimeError("upstream release tag moved; refusing to refresh its binaries")
    binaries = release_binaries(release, current.get("binary") if unchanged else None)
    src_url = f"https://github.com/{REPO}/archive/refs/tags/{tag}.tar.gz"
    src_sha = current["source"]["sha256"] if unchanged else _sha256(src_url)
    pin_text = render(version, tag, commit, binaries, src_sha)

    recipe = _update_recipe(RECIPE.read_text(), version, unchanged, binaries)

    pixi = config.ROOT / "pixi.toml"
    manifest = pixi.read_text()
    if not unchanged:
        manifest = re.sub(r'(?m)^(version = )"[^"]*"', rf'\g<1>"{version}.0"', manifest)
    manifest = re.sub(r'(?m)^(z3-solver = )"==[^"]*"', rf'\g<1>"=={version}.0"', manifest)

    config.VERSION_FILE.write_text(pin_text)
    RECIPE.write_text(recipe)
    pixi.write_text(manifest)
    if not current:
        print(f"initialized {version}")
    elif unchanged:
        print(f"refreshed binaries for {version}")
    else:
        print(f"bumped {current['version']} -> {version}")


if __name__ == "__main__":
    main()
