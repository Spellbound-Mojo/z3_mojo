# Z3 Mojo

In-process Mojo 1.2 bindings for the [Z3](https://github.com/Z3Prover/z3) SMT
solver, built directly on `libz3`. No shelling out to a `z3` binary, no
serializing formulas to SMT-LIB2 text and parsing answers back, and no losing
precision on big integers or rationals.

![Mojo 1.2.0](https://img.shields.io/badge/Mojo-1.2.0-orange)
![Z3 5.3.3](https://img.shields.io/badge/Z3-5.3.3-blue)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20Apple%20Silicon-blue)
![License](https://img.shields.io/badge/license-Apache%202.0%20with%20LLVM%20exceptions-green)

## A quick taste

If you have used Z3 from Python (`z3-solver`), this should look familiar right
away:

```mojo
from std.testing import assert_equal
from z3_mojo import Context, Real, Solver, unsat

def main() raises:
    var ctx = Context()
    var s = Solver.from_tactic(ctx, "qfnra-nlsat")
    var x = Real("x", ctx)
    s.add(x * x < 0)
    assert_equal(s.check(), unsat)
```

Everything is tied to an explicit `Context` (no hidden global state). Child
handles keep their context alive automatically, and Z3 API errors raise a
normal Mojo `Error` instead of aborting your process.

## Two APIs, side by side

People use Z3 in two very different ways, so `z3_mojo` gives you both layers
and lets you mix them freely:

### 1. Ported Python Z3 API (`from z3_mojo import ...`)

Most users start here. It mirrors `z3-solver` 5.3.3 closely:

- Familiar classes (`Solver`, `Optimize`, `Model`, `Goal`, `Tactic`, `Probe`,
  `Fixedpoint`, `Datatype`) with the method names you expect (`add`, `check()
  == sat`, `model()`, `solutions`, `unsat_core`, `to_smt2`, `set`, `evaluate`,
  `project`, `t.solver()`, `g.as_expr()`).
- Operator overloading on `Ast`, `Probe`, and `RcfNum`, plus over 370 free
  functions covering arithmetic, bitvectors, IEEE-754 floating point, strings,
  regex, arrays, sets, algebraic and polymorphic datatypes, finite fields,
  finite sets, complex numbers, and order relations.
- Exact arbitrary-precision `Integer` and `Rational` conversions through
  [`apn_mojo`](https://github.com/Spellbound-Mojo/apn_mojo), plus Z3's native
  real-closed-field numbers (`RcfNum`) for algebraic roots, `pi`, and `e`.
- Safe Mojo traits for Z3 callbacks (`UserPropagator`, `ClauseHandler` /
  `OnClause`, and `ModelHandler` / `Optimize.set_on_model`) with heap-pinned
  state and exception safety across the C boundary.
- All 769 safe 1-to-1 `Context` and handle methods are also right there on the
  same types whenever you want to call them directly.

### 2. Low-level C API (`from z3_mojo.c import c_api, ...`)

Nothing is hidden. If you are porting C/C++ code, want manual AST reference
counting via `Z3_mk_context_rc`, or need one of the raw C callbacks, you can
call every single one of Z3's 817 exported `Z3_*` functions directly:

```mojo
from z3_mojo.c import c_api, c_bytes, to_string, null, Lbool

var api = c_api()
var cfg = api[].Z3_mk_config()
var ctx = api[].Z3_mk_context_rc(cfg)
api[].Z3_del_config(cfg)
api[].Z3_set_error_handler(ctx, null[NoneType]())
# ... build ASTs with Z3_inc_ref / Z3_dec_ref and solve ...
api[].Z3_del_context(ctx)
```

## Getting started

Release **5.3.3.0** targets **Mojo 1.2.0**, **Z3 5.3.3**, and **APN Mojo 1.0.2**
on Linux (`linux-64`, `linux-aarch64`) and macOS 15+ Apple Silicon (`osx-arm64`).

### From a checkout (recommended right now)

Channel publication to `modular-community` is pending; until then, clone and
run directly with [Pixi](https://pixi.sh/):

```sh
git clone https://github.com/Spellbound-Mojo/z3_mojo.git
cd z3_mojo
pixi install --all
pixi run fetch
pixi run mojo run -I src docs/examples/quickstart.mojo
```

`pixi run fetch` downloads the pinned Z3 5.3.3 libraries and headers and
verifies their SHA-256 hashes.

### Installing via Pixi (once published)

```sh
pixi init solver-project --platform linux-64 --platform linux-aarch64 \
  --platform osx-arm64 -c https://conda.modular.com/max \
  -c https://repo.prefix.dev/modular-community -c conda-forge
cd solver-project
pixi add "mojo==1.2.0" "z3_mojo==5.3.3.0"
```

The package bundles the matching `libz3` beside `z3_mojo` and installs
`apn_mojo`, so no `-I` flags or library paths are needed.

## Documentation

Browse the full site at
[spellbound-mojo.github.io/z3_mojo](https://spellbound-mojo.github.io/z3_mojo/)
or run it locally with `pixi run -e docs docs-serve`.

| Guide or reference | What is inside |
|---|---|
| [Installation](docs/content/start/installation.md) | Package setup, checkout workflow, and how `libz3` is located |
| [Tutorials (Parts 1–5)](docs/content/tutorials/index.md) | Hands-on five-part walkthrough from first constraints to custom propagators and `z3_mojo.c` |
| [Ownership and errors](docs/content/start/ownership.md) | Lifetimes, callback safety, cross-context translation, threads, and errors |
| [User guide](docs/content/guides/quickstart.md) | Nonlinear reals, quantifiers, unsat cores, tactics, `Optimize`, `RcfNum`, and all theories |
| [Callbacks and propagators](docs/content/guides/callbacks.md) | Writing custom `UserPropagator`, `OnClause`, and `Optimize.set_on_model` handlers |
| [Low-level C API guide](docs/content/guides/c-api.md) | Working directly with `z3_mojo.c`, `Z3_mk_context_rc`, and FFI helpers |
| [Python to Mojo migration](docs/content/guides/python-migration.md) | Side-by-side cheat sheet for `z3-solver` users |
| [Example gallery](docs/content/examples/index.md) | Twelve runnable Mojo examples covering tutorials, callbacks, and both APIs |
| [Ported Python Z3 API](docs/content/reference/python-api.md) | Full reference for Pythonic helpers, operators, callback traits, and class methods |
| [Safe Handle & Context API](docs/content/reference/api.md) | All 29 safe handle structs and 769 C-API methods |
| [Low-Level C API](docs/content/reference/c-api.md) | All 817 `Z3_*` functions in `z3_mojo.c`, raw handles, and FFI helpers |
| [Enums](docs/content/reference/enums.md) & [Coverage](docs/content/reference/coverage.md) | All 10 enums (370 values) and header-by-header C API accounting |
| [Architecture](docs/content/architecture/overview.md) & [Upgrading Z3](docs/content/architecture/upgrades.md) | How the header-verified generator works and how Z3 upgrades happen |

## How it stays accurate

Everything is generated from a single pinned Z3 release in `z3-version.toml`.
The generator in `bindgen/` parses Z3's nine headers, checks every prototype
and type size against `z3.h` with `cc -Werror`, checks symbol exports across
all three platforms with LLVM tools, and differential tests compare `z3_mojo`
results directly against official Python `z3-solver==5.3.3.0`.

Common development tasks:

```sh
pixi run generate              # regenerate enums, snapshot, raw, api, and reference docs
pixi run check-api             # verify every Z3 C function and override is accounted for
pixi run test                  # run bindgen, raw C, core Mojo, Pythonic, and callback tests
pixi run docs-test             # compile and run every example in docs/examples/
pixi run -e oracle oracle-test # differential tests against Python z3-solver 5.3.3.0
pixi run -e docs docs-check    # strict MkDocs build + link, anchor, and search audit
pixi run package               # precompile build/z3_mojo.mojoc with --Werror
```

## License

Apache License 2.0 with LLVM Exceptions (see [LICENSE](LICENSE) and
[NOTICE](NOTICE)). Built packages bundle the official MIT-licensed Z3 shared
library (`libz3`).
