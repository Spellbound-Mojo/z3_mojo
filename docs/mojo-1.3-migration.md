# Release plan for z3_mojo 5.5.0.0

Ship [Z3 5.5.0](https://github.com/Z3Prover/z3/releases/tag/z3-5.5.0)
with [Mojo 1.3.0](https://mojolang.org/releases/v1.3.0/) and
[APN Mojo 1.0.3](https://github.com/Spellbound-Mojo/apn_mojo/blob/main/pixi.toml).
The last component of the binding version counts packaging and binding
revisions for this Z3 version. Keep `v5.3.3.0` available for Mojo 1.2 users.

## Completed in the checkout

- [x] Pin the Z3 tag, commit and archive hashes with `pixi run bump 5.5.0`.
  Update the recipe, workspace version and Python oracle to 5.5.0.0.
- [x] Resolve all three platforms with Pixi 0.87.0. Use the Modular channel,
  conda-forge and Mojo Forge in that order for the workspace and consumers.
- [x] Adapt the generator to optional string search offsets in Mojo 1.3.
  Regenerate the snapshot, both binding layers and the API reference.
  The 817 C functions, 769 safe bindings and enum values remain stable.
- [x] Test exact numerals, reversed comparisons, integer and real powers,
  and the per-call `keep_sat_subgoals` option.
- [x] Build with `pixi-build-rattler-build` and `recipe/recipe.yaml`.
  Verify the private native library and license files for each platform.
  The package requires glibc 2.43+ on Linux x86-64, glibc 2.38+ on Linux
  ARM64, or macOS 15+ on Apple Silicon.
- [x] Validate on Linux x86-64 with Mojo 1.3.0 (421b1046). All 9 generator
  tests, 39 Mojo tests, 12 documentation examples and 7 Python comparisons
  passed. A second generation produced identical files. The strict site
  build and link checks passed.

## Reproduce verification

Run from a clean checkout of the candidate. Review `api-diff` before
committing an upgrade. It compares the working snapshot with `HEAD`.

```sh
pixi install --locked --all
pixi run --locked mojo --version
pixi run --locked generate
pixi run --locked api-diff
pixi run --locked check-api
git diff --exit-code -- api/ src/ docs/content/reference/
pixi run --locked package
pixi run --locked test
pixi run --locked docs-test
pixi run --locked -e oracle oracle-test
pixi run --locked -e docs docs-check
```

Use an empty local channel and Python 3.11 or later. This check passed on
Linux x86-64. The script installs the candidate outside the checkout,
checks its source, version, libraries and notices, then runs the quickstart,
low-level C example and all 39 Mojo tests without a library override.

```sh
pixi publish --clean --target-channel .cache/pkg-build
python3 -m scripts.check_package
```

## Publish to Mojo Forge

- [ ] Confirm the `z3_mojo` name and trusted publisher in
  [Forge administration](https://prefix.dev/channels/mojo-forge) for
  `Spellbound-Mojo/z3_mojo` and workflow `publish.yml`. Leave the environment
  blank. Only the publish job in this workflow needs `id-token: write`.
- [ ] After CI and docs pass on main, dispatch `publish.yml` manually.
  Confirm successful installation and runtime tests on Linux x86-64,
  Linux ARM64 and Apple Silicon. Manual runs perform no uploads.
- [ ] Tag the verified main commit `v5.5.0.0`. A matching tag push reruns
  verification on all platforms and then publishes the three native builds
  to `https://prefix.dev/mojo-forge` with OIDC and attestations.
- [ ] Confirm `python3 -m scripts.check_package --forge` passes on all three
  runners using `https://forge.mojolang.org`. Update the availability text in
  the installation guide, README and release notes. Create the GitHub release
  with requirements, behavior changes and verification results. Use a new
  binding revision for corrections to a published build.
