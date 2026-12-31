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

Use an empty local channel. Pixi supplies Python 3.13 for the verifier,
including on macOS machines with an older system Python.
The script installs the candidate outside the checkout,
checks its source, version, libraries and notices, then runs the quickstart,
low-level C example and all 39 Mojo tests without a library override.

```sh
pixi publish --clean --target-channel .cache/pkg-build
pixi exec --spec python=3.13 python -m scripts.check_package
```

## Publish to Mojo Forge

- [x] Claim `z3_mojo` for `Spellbound-Mojo/z3_mojo` on Mojo Forge.
- [x] Confirm [main CI](https://github.com/Spellbound-Mojo/z3_mojo/actions/runs/53050056516)
  and [documentation deployment](https://github.com/Spellbound-Mojo/z3_mojo/actions/runs/53050056530)
  passed for `42fd9f4`.
- [x] Verify clean installs, both examples and 39 tests on Linux x86-64,
  Linux ARM64 and Apple Silicon in the [manual workflow](https://github.com/Spellbound-Mojo/z3_mojo/actions/runs/53050068606).
  An independent Apple Silicon run also passed.
- [x] Push `v5.5.0.0` at `42fd9f4` and repeat all three verification jobs
  in the [tag workflow](https://github.com/Spellbound-Mojo/z3_mojo/actions/runs/53050365306).
- [x] Publish three [native builds](https://prefix.dev/channels/mojo-forge/packages/z3_mojo)
  using the `publish.yml` trusted publisher. Each artifact has an attestation.
- [x] Install from `https://forge.mojolang.org` on all three platforms.
  The examples and all 39 tests passed on each public build.
- [x] Update the installation guide and README, and publish the
  [GitHub release](https://github.com/Spellbound-Mojo/z3_mojo/releases/tag/v5.5.0.0).

For future releases, allow time for uploaded packages to reach the public
index. To repeat the live check, run
`pixi exec --spec python=3.13 python -m scripts.check_package --forge`.
Use a new binding revision for corrections to a published build.
