# Z3 Mojo

Z3 Mojo lets Mojo programs use the [Z3](https://github.com/Z3Prover/z3) SMT
solver directly in process through `libz3`. You build expressions on a
`Context`, assert them on a `Solver` (or `Optimize` / `Fixedpoint`), and ask
for satisfiability, exact models, unsat cores, tactics, or real-closed-field
numbers.

![Mojo 1.2.0](https://img.shields.io/badge/Mojo-1.2.0-orange)
![Z3 5.3.3](https://img.shields.io/badge/Z3-5.3.3-blue)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20Apple%20Silicon-blue)
![License](https://img.shields.io/badge/license-Apache%202.0%20with%20LLVM%20exceptions-green)

This program asks Z3 whether the square of a real number can be negative:

```mojo
from std.testing import assert_true
from z3_mojo import Context, Real, Solver

def main() raises:
    var ctx = Context()
    var solver = Solver.from_tactic(ctx, "qfnra-nlsat")
    var x = Real("x", ctx)
    var neg_sq = x * x < 0
    solver.add(neg_sq)
    var res = solver.check()
    assert_true(res.is_unsat())
    print(neg_sq, "is", res)   # (< (* x x) 0.0) is unsat
```

Release **5.3.3.0** targets **Mojo 1.2.0**, **Z3 5.3.3**, and **APN Mojo 1.0.2**.
Channel publication is pending; use the checkout instructions below for now.

## Install

Once published to the
[modular-community channel](https://prefix.dev/channels/modular-community),
install it with [Pixi](https://pixi.sh/) on Linux x86-64 (`linux-64`), Linux
ARM64 (`linux-aarch64`), or macOS 15+ Apple Silicon (`osx-arm64`):

```sh
pixi init solver-project --platform linux-64 --platform linux-aarch64 \
  --platform osx-arm64 -c https://conda.modular.com/max \
  -c https://repo.prefix.dev/modular-community -c conda-forge
cd solver-project
pixi add "mojo==1.2.0" "z3_mojo==5.3.3.0"
```

The package bundles the matching `libz3` shared library in a private directory
beside `z3_mojo` and installs `apn_mojo` for arbitrary-precision integers and
rationals. No `-I` flag or library path is needed.

## Work from a checkout

```sh
git clone https://github.com/Spellbound-Mojo/z3_mojo.git
cd z3_mojo
pixi install --all
pixi run fetch             # downloads and verifies Z3 5.3.3 binaries and headers
pixi run mojo run -I src docs/examples/quickstart.mojo
```

See [Installation](docs/content/start/installation.md) for how `libz3` is
located at runtime.

## What the bindings cover

- **The full C API.** Every function declared in Z3's nine C headers (817 in
  Z3 5.3.3) is bound one to one in `z3_mojo._c.raw` and checked against `z3.h`
  with the C compiler.
- **Typed Mojo wrappers and operators.** 759 public methods and functions (618
  generated directly from Z3's headers and 141 hand-written for overloads, exact
  numbers, and multi-output calls) cover all 29 Z3 handle types and all 10
  enums. On top of that, `Ast` supports arithmetic, bitwise, Boolean, ordering,
  and array-indexing operators (`+`, `-`, `*`, `/`, `<`, `&`, `|`, `~`, `arr[i]`),
  paired with Pythonic helpers (`Real`, `Ints`, `And`, `Or`, `Not`, `Implies`,
  `If`, `Eq`, `Ne`, `ForAll`, `Exists`, `Sum`, `Distinct`, `solver.add(...)`,
  `solver.model()`). The remaining 58 C functions are automatic
  `inc_ref`/`dec_ref`/`del` calls (40) or low-level C callback hooks and manual
  AST refcounting (18), which stay reachable through `z3_mojo.c_api()`.
- **Numbers of any size.** Integers and rationals convert to and from
  `apn_mojo`'s `Integer` and `Rational`. Real algebraic roots, `pi`, `e`, and
  infinitesimals are available through Z3's `RcfNum` API.
- **Safe lifetimes and catchable errors.** Child handles keep their `Context`
  alive until Mojo destroys them. Z3's default aborting error handler is
  disabled on every `Context`, so API errors raise a Mojo `Error("z3: ...")`
  instead of killing the process.
- **Checked against Python Z3.** Differential tests run the same problems in
  Mojo and in the official `z3-solver` Python package at the exact same Z3
  version.

## How the bindings are made

`z3-version.toml` pins a single Z3 release. The generator in `bindgen/` parses
Z3's headers, verifies every prototype and ABI assumption with `cc -Werror`,
checks symbol exports across all three platforms with LLVM tools, and writes
the enums, raw C layer, public Mojo wrappers, and reference pages. Fixes go
into the generator so they carry over when Z3 releases a new version.

See [Architecture](docs/content/architecture/overview.md) for the layout and
[Upgrading Z3](docs/content/architecture/upgrades.md) for the release update
workflow.

## Documentation

Read the published documentation at
[spellbound-mojo.github.io/z3_mojo](https://spellbound-mojo.github.io/z3_mojo/),
or browse [`docs/content/`](docs/content/index.md) locally:

```sh
pixi run -e docs docs-serve
```

| Start with | For |
|---|---|
| [Installation](docs/content/start/installation.md) | Package setup, checkout workflow, and library discovery |
| [Ownership and errors](docs/content/start/ownership.md) | Lifetimes, cross-context translation, threads, and error handling |
| [User guide](docs/content/guides/quickstart.md) | `qfnra-nlsat`, quantified `NRA`, unsat cores, tactics, `Optimize`, `RcfNum`, and other theories |
| [Python to Mojo migration](docs/content/guides/python-migration.md) | Side-by-side mapping from `z3-solver` to `z3_mojo` |
| [Example gallery](docs/content/examples/index.md) | Runnable Mojo programs in `docs/examples/` |
| [API reference](docs/content/reference/api.md) | Every public struct, method, and global function |
| [Enums reference](docs/content/reference/enums.md) | All 10 Z3 enums and their values |
| [C API coverage](docs/content/reference/coverage.md) | Header-by-header accounting of all 817 C functions |
| [Architecture](docs/content/architecture/overview.md) | How extraction, codegen, and the runtime work |
| [Upgrading Z3](docs/content/architecture/upgrades.md) | Bumping to a new Z3 release |
| [Release notes](docs/content/releases.md) | Version history |

## Development

```sh
pixi run generate              # regenerate enums, snapshot, raw, api, and reference docs
pixi run check-api             # check that every Z3 C function and override is accounted for
pixi run test                  # run bindgen, raw C API, and Mojo public API tests
pixi run docs-test             # compile and run every example in docs/examples/
pixi run -e oracle oracle-test # compare Mojo results against Python z3-solver 5.3.3.0
pixi run -e docs docs-check    # build the docs site in strict mode and audit links/search
pixi run package               # precompile build/z3_mojo.mojoc with --Werror
```

## License

Apache License 2.0 with LLVM Exceptions; see [LICENSE](LICENSE) and
[NOTICE](NOTICE). Built packages bundle the official MIT-licensed Z3 shared
library (`libz3`).
