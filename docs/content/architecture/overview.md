# Architecture overview

`z3_mojo` uses the same release-pinned generator structure as
[`cvc5_mojo`](https://github.com/Spellbound-Mojo/cvc5_mojo). Hand-written
edits go into `bindgen/` (not the generated `.mojo` files) so fixes survive
future Z3 upgrades.

## Three layers

| Layer | Files | Role |
|---|---|---|
| Public Mojo API | `src/z3_mojo/api.mojo`, `src/z3_mojo/__init__.mojo`, `src/z3_mojo/enums.mojo` | Typed handle structs with RAII cleanup, public methods across all theories, `apn_mojo` number conversions, and generated enums. |
| Raw C bindings | `src/z3_mojo/_c/ffi.mojo`, `src/z3_mojo/_c/raw.mojo` | Loads `libz3` once per process, resolves every C function into a cached `_DLCallable`, converts C `bool` via `UInt8`, and raises Mojo errors from `Z3_get_error_code`. |
| Native Z3 | `libz3.so` / `libz3.dylib` | The official MIT-licensed Z3 shared library pinned by SHA-256 in `z3-version.toml`. |

## How generation works

1. **`bindgen/fetch.py`** downloads the pinned Z3 binaries for `linux-64`,
   `linux-aarch64`, and `osx-arm64`, plus the matching source archive, and
   verifies every SHA-256 hash into `third_party/`.
2. **`bindgen/c_headers.py`** parses all nine headers included by `z3.h`,
   extracts Z3's `def_API`/`extra_API` parameter direction and array-length
   annotations, and checks every parsed prototype against `z3.h` by compiling a
   generated C file with `cc -fsyntax-only -Werror`.
3. **`bindgen/c_library.py`** inspects `libz3` across all three platforms with
   `llvm-nm`, `llvm-readelf`, and `llvm-objdump` (so Linux can inspect macOS
   Mach-O binaries without running them) and checks that every declared symbol
   is exported everywhere.
4. **`bindgen/enums.py`** compiles and runs a small C program against `z3.h`
   that prints every enumerator's exact value, then writes
   `src/z3_mojo/enums.mojo`.
5. **`bindgen/snapshot.py`** writes `api/z3-api.json` and enforces the
   completeness gate (`pixi run check-api`): every handle needs an ownership
   rule, every C function must be accounted for (`auto`, `manual`, `lifecycle`,
   or listed in `bindgen/overrides.toml`), and stale overrides fail the build.
6. **`bindgen/gen_raw.py`** checks scalar, `bool`, enum, and pointer sizes and
   signedness with `_Static_assert`, then writes `src/z3_mojo/_c/raw.mojo`.
7. **`bindgen/gen_api.py`** and **`bindgen/gen_docs.py`** generate
   `src/z3_mojo/api.mojo`, `src/z3_mojo/__init__.mojo`, and the reference pages
   under `docs/content/reference/`.

## Direct access to the raw layer

If you need one of the 18 raw-only C functions (such as user-propagator
callbacks or manual AST refcounting via `Z3_mk_context_rc`), call them through
`from z3_mojo import c_api` and `z3_mojo._c.raw`.
