"""Low-level C API example using `z3_mojo.c` with `Z3_mk_context_rc` manual refcounting."""

from std.testing import assert_equal, assert_true
from z3_mojo.c import c_api, c_bytes, to_string, null, Lbool


def main() raises:
    var api = c_api()
    var cfg = api[].Z3_mk_config()
    var ctx = api[].Z3_mk_context_rc(cfg)
    api[].Z3_del_config(cfg)
    api[].Z3_set_error_handler(ctx, null[NoneType]())

    var int_sort = api[].Z3_mk_int_sort(ctx)
    var int_sort_ast = api[].Z3_sort_to_ast(ctx, int_sort)
    api[].Z3_inc_ref(ctx, int_sort_ast)

    var x_name = c_bytes("x")
    var x_sym = api[].Z3_mk_string_symbol(ctx, x_name.unsafe_ptr())
    var x = api[].Z3_mk_const(ctx, x_sym, int_sort)
    api[].Z3_inc_ref(ctx, x)

    var forty = api[].Z3_mk_int(ctx, 40, int_sort)
    api[].Z3_inc_ref(ctx, forty)
    var gt = api[].Z3_mk_gt(ctx, x, forty)
    api[].Z3_inc_ref(ctx, gt)

    var solver = api[].Z3_mk_solver(ctx)
    api[].Z3_solver_inc_ref(ctx, solver)
    api[].Z3_solver_assert(ctx, solver, gt)

    var res = api[].Z3_solver_check(ctx, solver)
    assert_equal(res, Lbool.TRUE)

    var model = api[].Z3_solver_get_model(ctx, solver)
    api[].Z3_model_inc_ref(ctx, model)
    var text = to_string(api[].Z3_model_to_string(ctx, model))
    assert_true("x" in text)
    print("C API (Z3_mk_context_rc) model:", text.strip())

    api[].Z3_model_dec_ref(ctx, model)
    api[].Z3_solver_dec_ref(ctx, solver)
    api[].Z3_dec_ref(ctx, gt)
    api[].Z3_dec_ref(ctx, forty)
    api[].Z3_dec_ref(ctx, x)
    api[].Z3_dec_ref(ctx, int_sort_ast)
    api[].Z3_del_context(ctx)
