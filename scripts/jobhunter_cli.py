# -*- coding: utf-8 -*-
"""CLI entry point for the job-hunter skill.

Keeps the package importable without installation and avoids depending on the
caller's current working directory.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from jobhunter.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# No logging. The path bootstrap must happen before importing jobhunter, which is
# the only reason this thin wrapper exists instead of a console_scripts entry.
