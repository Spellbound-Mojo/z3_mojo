"""Safe Mojo 1.2 helpers for Z3 User Propagator, Clause (`OnClause`), and Optimize model callbacks.

Callbacks are bound safely to the lifetime of their `Solver` or `Optimize` handle:
callback state is heap-pinned for as long as the solver/optimizer lives, Mojo errors
raised inside callbacks are captured instead of unwinding across C, and any captured
error is re-raised immediately when `check()` returns.
"""

from std.memory import ArcPointer
from .api import (
    ClauseHandler,
    FuncDecl,
    ModelHandler,
    Solver,
    SolverCallback,
    Sort,
    UserPropagator,
)


def PropagateFunction(name: String, domain: List[Sort], range_: Sort) raises -> FuncDecl:
    """Declare a function tracked by a `UserPropagator`'s `created` callback (`Z3_solver_propagate_declare`)."""
    var c = range_.ctx()
    return c.solver_propagate_declare(c.mk_symbol(name), domain, range_)


def PropagateFunction(name: String, d1: Sort, range_: Sort) raises -> FuncDecl:
    """Declare a unary function tracked by a `UserPropagator`'s `created` callback."""
    var dom: List[Sort] = [d1]
    return PropagateFunction(name, dom, range_)


def PropagateFunction(name: String, d1: Sort, d2: Sort, range_: Sort) raises -> FuncDecl:
    """Declare a binary function tracked by a `UserPropagator`'s `created` callback."""
    var dom: List[Sort] = [d1, d2]
    return PropagateFunction(name, dom, range_)


def OnClause[H: ClauseHandler](solver: Solver, handler: ArcPointer[H]) raises:
    """Register a `ClauseHandler` on `solver` (Python Z3 `OnClause(s, cb)`)."""
    solver.register_on_clause(handler)
