"""Smoke and error-handling tests for the auto-generated 1-to-1 `z3_mojo._c.raw` C API layer."""

from std.testing import assert_true, assert_equal, TestSuite
from z3_mojo._c.raw import c_api
from z3_mojo._c.ffi import to_string, null
from z3_mojo.enums import ErrorCode, Lbool, SortKind, AstKind


def test_raw_version_and_error_translation() raises:
    var api = c_api()
    var ver = to_string(api[].Z3_get_full_version())
    assert_true(ver.startswith("5.5.0."))
    print("  [PASS] Raw Z3 version:", ver)

    var cfg = api[].Z3_mk_config()
    var ctx = api[].Z3_mk_context(cfg)
    api[].Z3_del_config(cfg)
    api[].Z3_set_error_handler(ctx, null[NoneType]())

    var rsort = api[].Z3_mk_real_sort(ctx)
    assert_equal(api[].Z3_get_sort_kind(ctx, rsort), SortKind.REAL_SORT)
    var num = api[].Z3_mk_real(ctx, 22, 7)
    assert_equal(api[].Z3_get_ast_kind(ctx, num), AstKind.NUMERAL_AST)
    assert_equal(to_string(api[].Z3_ast_to_string(ctx, num)), "(/ 22.0 7.0)")

    # Intentional API misuse: ask for bitvector width of a Real sort -> must raise Error("z3: ...").
    var caught = False
    try:
        _ = api[].Z3_get_bv_sort_size(ctx, rsort)
    except e:
        assert_true(String(e).startswith("z3:"))
        caught = True
    assert_true(caught)
    api[].Z3_del_context(ctx)
    print("  [PASS] Raw error handler translates Z3_error_code into Mojo Error")


def main() raises:
    TestSuite.discover_tests[__functions_in_module()]().run()
