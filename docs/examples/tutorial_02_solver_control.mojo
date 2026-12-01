"""Tutorial Part 2: Solver Control — Incremental Solving, Unsat Cores, Optimize, and Tactics."""

from std.testing import assert_equal, assert_true
from apn_mojo import Integer
from z3_mojo import (
    sat,
    unsat,
    BoolVar,
    Context,
    Eq,
    Goal,
    IntVal,
    IntVar,
    Ints,
    Optimize,
    Params,
    Probe,
    Real,
    Solver,
    Tactic,
    Then,
    When,
    With,
)


def main() raises:
    var ctx = Context()

    # 1. Diagnosing an over-constrained server allocation using an unsat core.
    #    Use Solver.for_logic (not Solver.from_tactic) when you need unsat cores.
    var s = Solver.for_logic(ctx, "QF_LIA")
    s.set_unsat_core(True)
    s.set_timeout_ms(2000)
    s.set_seed(0)

    var cpus = Ints("web db ml", ctx)
    var web = cpus[0]
    var db = cpus[1]
    var ml = cpus[2]

    var p_budget = BoolVar("budget_16_cores", ctx)
    var p_web = BoolVar("web_min_4", ctx)
    var p_db = BoolVar("db_min_6", ctx)
    var p_ml = BoolVar("ml_min_8", ctx)

    s.assert_and_track(web + db + ml <= 16, p_budget)
    s.assert_and_track(web >= 4, p_web)
    s.assert_and_track(db >= 6, p_db)
    s.assert_and_track(ml >= 8, p_ml)

    assert_equal(s.check(), unsat)
    var core = s.unsat_core()
    assert_equal(len(core), 4)
    print("Unsat core size:", len(core))

    # 2. Incremental exploration with push / pop
    var s_inc = Solver(ctx)
    s_inc.add(web >= 4, db >= 6, ml >= 8)
    s_inc.push()
    s_inc.add(web + db + ml <= 16)
    assert_equal(s_inc.check(), unsat)
    s_inc.pop()

    s_inc.push()
    s_inc.add(web + db + ml <= 20)
    assert_equal(s_inc.check(), sat)
    print("With 20 cores -> web:", s_inc.model().get_integer(web).value(),
          "db:", s_inc.model().get_integer(db).value(),
          "ml:", s_inc.model().get_integer(ml).value())
    s_inc.pop()

    # 3. Weighted soft constraints and maximization with Optimize
    var opt = Optimize(ctx)
    opt.add(web >= 2, db >= 2, ml >= 2, web + db + ml <= 16)
    _ = opt.add_soft(web >= 4, 10, "sla")
    _ = opt.add_soft(db >= 6, 10, "sla")
    _ = opt.add_soft(ml >= 8, 5, "sla")  # Lower priority than web/db
    var obj_ml = opt.maximize(ml)

    assert_equal(opt.check(), sat)
    var om = opt.model()
    assert_equal(om.get_integer(web).value(), Integer(4))
    assert_equal(om.get_integer(db).value(), Integer(6))
    assert_equal(om.get_integer(ml).value(), Integer(6))
    print("Optimal allocation -> web:", om.get_integer(web).value(),
          "db:", om.get_integer(db).value(),
          "ml:", opt.upper(obj_ml))

    # 4. Custom Tactic + Probe + Goal pipeline
    var g = Goal(ctx)
    var rx = Real("rx", ctx)
    g.add(rx * rx + 1 < 0)
    var is_qfnra = Probe("is-qfnra", ctx)
    var p = Params(ctx)
    p.set_bool("factor", True)
    var pipeline = Then(
        Tactic("simplify", ctx),
        When(is_qfnra > 0, With(Tactic("qfnra-nlsat", ctx), p)),
    )
    var tac_solver = pipeline.solver()
    tac_solver.add(g.as_expr())
    assert_equal(tac_solver.check(), unsat)
    print("Custom tactic pipeline:", tac_solver.check())
