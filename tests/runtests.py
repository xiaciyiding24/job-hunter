# -*- coding: utf-8 -*-
"""Run the skill test suite without pytest: python tests/runtests.py [-v]."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    verbosity = 2 if ("-v" in argv or "--verbose" in argv) else 1
    suite = unittest.defaultTestLoader.discover(str(TESTS), pattern="test_*.py",
                                                top_level_dir=str(TESTS))
    result = unittest.TextTestRunner(verbosity=verbosity).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# No logging. The runner fixes module discovery paths so the suite works from any cwd
# and on an extracted zip copy; verbosity is the only option because CI only needs the
# exit code.
