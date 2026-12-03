"""Combined single-build runner for all `z3_mojo` Mojo test suites.

Compiles `z3_mojo` and all four test modules (`test_raw`, `test_z3`,
`test_pythonic`, `test_callbacks`) once instead of four separate compilations.
Each module also remains runnable standalone.
"""

import test_raw
import test_z3
import test_pythonic
import test_callbacks


def main() raises:
    test_raw.main()
    test_z3.main()
    test_pythonic.main()
    test_callbacks.main()
