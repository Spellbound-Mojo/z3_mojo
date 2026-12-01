"""Quickstart: prove that the square of a real number cannot be negative."""

from std.testing import assert_true
from z3_mojo import Context, Solver


def main() raises:
    var ctx = Context()
    var solver = Solver.from_tactic(ctx, "qfnra-nlsat")
    var x = ctx.mk_real_const("x")
    var neg_sq = ctx.mk_lt(ctx.mk_mul(x, x), ctx.mk_real(0))
    solver.assert_formula(neg_sq)
    var res = solver.check()
    assert_true(res.is_unsat())
    print(neg_sq, "is", res)
