"""Quickstart: prove that the square of a real number cannot be negative."""

from std.testing import assert_equal
from z3_mojo import Context, Real, Solver, unsat


def main() raises:
    var ctx = Context()
    var solver = Solver.from_tactic(ctx, "qfnra-nlsat")
    var x = Real("x", ctx)
    var neg_sq = x * x < 0
    solver.add(neg_sq)
    var res = solver.check()
    assert_equal(res, unsat)
    print(neg_sq, "is", res)
