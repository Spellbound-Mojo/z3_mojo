"""Differential oracle test: compare `z3_mojo` output against pinned Python `z3-solver`."""

from pathlib import Path
import subprocess
import sys

import z3

ROOT = Path(__file__).resolve().parent.parent.parent


def python_oracle():
    out = {}
    out["version"] = z3.get_full_version().split()[0]

    # Arthan1C
    s1 = z3.Tactic("qfnra-nlsat").solver()
    S, C, SI = z3.Reals("S C SI")
    s1.add(S >= z3.Q(217, 100))
    s1.add(SI * SI + C * C == 1)
    t1 = 1 + S + S * S + SI
    t2 = (1 + S) * (2 - SI) + 2 + 4 * S + 2 * C
    t3 = 1 + 2 * S + C
    s1.add(t1 * t2 - 2 * (1 + S) * t3 * t3 >= 0)
    out["arthan1c"] = str(s1.check())

    # Quantified NRA X2-exp2
    s2 = z3.Solver()
    X, Y = z3.Reals("X Y")
    poly = 1 + X + z3.Q(1, 2) * X * X
    s2.add(z3.ForAll([X], z3.Or(X <= 0, poly <= Y * X)))
    out["x2_exp2"] = str(s2.check())

    # Optimize
    opt = z3.Optimize()
    ox, oy = z3.Ints("ox oy")
    opt.add(ox >= 0, oy >= 0, ox + oy <= 10, 2 * ox + oy <= 14)
    oh = opt.maximize(3 * ox + 2 * oy)
    out["opt_status"] = str(opt.check())
    out["opt_val"] = str(opt.upper(oh))

    # Unsat core
    s3 = z3.SolverFor("QF_NRA")
    s3.set(unsat_core=True)
    ux, uy = z3.Reals("ux uy")
    s3.assert_and_track(ux > 2, "p1")
    s3.assert_and_track(ux * ux < 4, "p2")
    s3.assert_and_track(uy >= 0, "p3")
    out["core_status"] = str(s3.check())
    out["core_len"] = str(len(s3.unsat_core()))
    return out


def mojo_actual():
    proc = subprocess.run(
        ["pixi", "run", "-e", "default", "mojo", "run", "-I", "src", "tests/oracle/mojo_oracle_runner.mojo"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    out = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def main():
    expected = python_oracle()
    actual = mojo_actual()
    mismatches = []
    for k, exp in expected.items():
        got = actual.get(k)
        if got != exp:
            mismatches.append(f"  {k}: expected {exp!r}, got {got!r}")
        else:
            print(f"  [MATCH] {k}: {got}")
    if mismatches:
        print("Oracle mismatch between Python z3-solver and z3_mojo:", file=sys.stderr)
        print("\n".join(mismatches), file=sys.stderr)
        sys.exit(1)
    print(f"All {len(expected)} differential oracle checks matched Z3 {expected['version']} exactly.")


if __name__ == "__main__":
    main()
