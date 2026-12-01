"""Tutorial Part 1: First Steps — Constraints, Models, and Exact Numbers."""

from std.testing import assert_equal, assert_false, assert_true
from apn_mojo import Integer, Rational
from z3_mojo import (
    sat,
    unsat,
    And,
    BoolVar,
    Context,
    Distinct,
    Eq,
    If,
    IntVar,
    Ints,
    Real,
    Solver,
)


def main() raises:
    var ctx = Context()

    # 1. A small scheduling puzzle: 4 talks in slots 1..4
    var slots = Ints("a b c d", ctx)
    var a = slots[0]
    var b = slots[1]
    var c = slots[2]
    var d = slots[3]

    var s = Solver(ctx)
    for i in range(4):
        s.add(slots[i] >= 1, slots[i] <= 4)
    s.add(
        Distinct(slots),
        a < b,            # Talk A must finish before Talk B
        Eq(c, d + 1),     # Talk C goes right after Talk D
        d > 1,            # Talk D cannot be first
    )

    assert_equal(s.check(), sat)
    var m = s.model()
    var av = m.get_integer(a).value()
    var bv = m.get_integer(b).value()
    var cv = m.get_integer(c).value()
    var dv = m.get_integer(d).value()
    print("Schedule -> A:", av, "B:", bv, "C:", cv, "D:", dv)

    # Enumerate every valid schedule!
    var all_schedules = s.solutions(slots)
    assert_equal(len(all_schedules), 2)
    print("Total valid schedules:", len(all_schedules))

    # 2. Exact arbitrary-precision Rational vs irrational algebraic roots
    var s_real = Solver.from_tactic(ctx, "qfnra-nlsat")
    var x = Real("x", ctx)
    var y = Real("y", ctx)
    # Circle x^2 + y^2 = 1 with rational point x = 3/5, y > 0 -> y = 4/5
    s_real.add(Eq(x * x + y * y, 1), Eq(x, Rational(3, 5)), y > 0)
    assert_equal(s_real.check(), sat)
    var mr = s_real.model()
    var yv = mr.get_rational(y).value()
    assert_equal(yv, Rational(4, 5))
    print("Exact rational point: x =", mr.get_rational(x).value(), ", y =", yv)

    # Now ask for sqrt(2): x^2 = 2, x > 0 (irrational algebraic number)
    var s_irr = Solver.from_tactic(ctx, "qfnra-nlsat")
    var r = Real("r", ctx)
    s_irr.add(Eq(r * r, 2), r > 0)
    assert_equal(s_irr.check(), sat)
    var m_irr = s_irr.model()
    var r_ast = m_irr[r].value()
    assert_true(r_ast.is_algebraic_number())
    assert_false(Bool(m_irr.get_rational(r)))  # Never silently rounded!
    print("Irrational root (exact algebraic AST):", r_ast)

    # 3. Quick check of If + BoolVar
    var bonus = BoolVar("bonus", ctx)
    var score = IntVar("score", ctx)
    var s_if = Solver(ctx)
    s_if.add(bonus, Eq(score, If(bonus, 100, 50)))
    assert_equal(s_if.check(), sat)
    assert_equal(s_if.model().get_integer(score).value(), Integer(100))
