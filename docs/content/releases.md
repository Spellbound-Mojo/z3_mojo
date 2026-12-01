# Release notes

## 5.3.3.0

First public release, targeting **Mojo 1.2.0**, **Z3 5.3.3**, and **APN Mojo 1.0.2**.

- **Generated from a pinned release.** `z3-version.toml` pins Z3 5.3.3 across
  `linux-64`, `linux-aarch64`, and `osx-arm64`, with `pixi run bump`,
  `generate`, `api-diff`, `check-api`, and `.github/workflows/z3-update.yml`.
- **Full C API coverage.** All 817 exported functions across Z3's nine C
  headers are verified against `z3.h` with `cc -Werror` and bound in
  `z3_mojo._c.raw`.
- **Public Mojo API.** 759 public methods and functions (618 generated, 141
  hand-written) across all 29 Z3 handle types and all 10 enums (370 entries),
  covering `QF_NRA`/`qfnra-nlsat`, quantified `NRA`, `Optimize`, `Fixedpoint`,
  `Tactic`, `Goal`, `Probe`, `Simplifier`, IEEE-754 `FPA`, bitvectors, strings
  and regex, arrays, datatypes, polynomial subresultants, and `RcfNum`.
- **Safe lifetimes and exact numbers.** Child handles keep their `Context`
  alive through `ArcPointer[_ContextOwner]` (including across `translate`
  calls), Z3 error codes raise Mojo `Error("z3: ...")`, and integers/rationals
  convert losslessly to and from `apn_mojo.Integer` and `apn_mojo.Rational`.
- **Tests and packaging.** Ships with unit tests for the generator, raw layer,
  and public API, five runnable examples (`pixi run docs-test`), differential
  checks against `z3-solver==5.3.3.0`, strict MkDocs documentation, and a
  `modular-community` conda recipe (`recipes/z3_mojo/recipe.yaml`).
