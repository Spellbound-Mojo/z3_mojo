# z3_mojo

Auto-generated, release-pinned Mojo 1.2 bindings for the **[Z3 Theorem Prover](https://github.com/Z3Prover/z3)** C API (`libz3`) with exact [`apn_mojo`](https://github.com/Spellbound-Mojo/apn_mojo) `Integer`/`Rational` interop.

Designed on the same auto-updating bindgen architecture as [`cvc5_mojo`](https://github.com/Spellbound-Mojo/cvc5_mojo): `z3-version.toml` pins one upstream Z3 release, and `pixi run generate` extracts, C-compiler-verifies (`-Werror`), and regenerates the enums, API snapshot, 1-to-1 raw C FFI layer (all 817 exported Z3 C API functions), and idiomatic RAII Mojo public API.

## Architecture

| Layer | File(s) | Role |
|---|---|---|
| Release pin & updater | `z3-version.toml`, `bindgen/bump.py`, `.github/workflows/z3-update.yml` | Single source of truth for Z3 version, commit, 3-platform binaries (`linux-64`, `linux-aarch64`, `osx-arm64`), conda recipe, and Python oracle pin. |
| Extraction & verification | `bindgen/c_headers.py`, `bindgen/c_library.py`, `bindgen/enums.py`, `bindgen/snapshot.py`, `api/z3-api.json` | Verifies every parsed prototype against `z3.h` with `cc -Werror`, checks 100% export parity across all 3 platforms via LLVM tools, dumps exact C enum values, and enforces handle ownership & override staleness via `bindgen/overrides.toml`. |
| Raw 1-to-1 C layer | `src/z3_mojo/_c/ffi.mojo`, `src/z3_mojo/_c/raw.mojo`, `src/z3_mojo/enums.mojo` | 29 typed opaque handles, 10 C-verified enums (370 entries), process-wide singleton `CApi` resolving all 817 symbols once via `_DLCallable`, C-ABI-safe `UInt8` bool crossing, and automatic `Z3_get_error_code` -> Mojo `Error` checking. |
| Public Mojo API | `src/z3_mojo/api.mojo`, `src/z3_mojo/__init__.mojo` | Complete auto-generated public API covering all **29** Z3 handles and **759** public Mojo methods (`618` auto-generated + `141` ergonomic manual wrappers, `40` RAII lifecycle, `18` raw-only C callbacks/manual-RC via `c_api()` = **817/817** accounted for by `check-api`): `QF_NRA`/`qfnra-nlsat`, quantified `NRA`, IEEE-754 FPA, BitVectors, Strings/Regex, Arrays, Datatypes/Tuples/Enums, Algebraic numbers, Polynomials, `Optimize`, `Fixedpoint`/Spacer, `Tactic`, `Probe`, `Simplifier`, `AstMap`, `AstVector`, `Stats`, `Config`, and native `RcfNum`, with exact `apn_mojo.Integer`/`Rational` interop. |
| Packaging | `recipes/z3_mojo/recipe.yaml`, `bindgen/package_native.py` | Bundles the verified `libz3` into `$PREFIX/lib/z3_mojo/lib/` for `modular-community` without colliding with `conda-forge` `libz3`. |

## Quick Start & Commands

```sh
pixi install --all
pixi run fetch             # Download & SHA-256 verify pinned Z3 binaries + sources
pixi run generate          # Regenerate enums, api/z3-api.json, raw.mojo, and api.mojo
pixi run check-api         # Completeness & override-staleness gate
pixi run test              # Run bindgen, raw C FFI, and public Mojo API test suites
pixi run -e oracle oracle-test  # Differential test against pinned Python z3-solver
pixi run package           # Precompile build/z3_mojo.mojoc with --Werror
```

## Upgrading to a New Z3 Release

```sh
pixi run bump [version]    # Moves z3-version.toml, recipe.yaml, and oracle pin
pixi run generate          # Re-extracts, verifies (-Werror), and regenerates bindings
pixi run api-diff          # Prints Markdown summary of C API / enum / handle changes
pixi run check-api
pixi run test
pixi run -e oracle oracle-test
pixi run package
```

`.github/workflows/z3-update.yml` automates this pipeline on schedule or via manual `workflow_dispatch`, opening a PR with the Markdown API diff and test log.

## License

Apache-2.0 WITH LLVM-exception (see [LICENSE](LICENSE) and [NOTICE](NOTICE)). Z3 itself is MIT-licensed.
