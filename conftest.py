# -*- coding: utf-8 -*-
"""Pytest bootstrap: no bytecode, isolated home, clean caches.

Tests must never write into the skill directory. JOB_HUNTER_HOME is redirected
to a temporary directory for the whole session so profile/board defaults stay
outside the package. JOB_HUNTER_DATA_DIR is deliberately left untouched because
the engine reads its knowledge tables from it.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if not os.environ.get("JOB_HUNTER_HOME"):
    os.environ["JOB_HUNTER_HOME"] = tempfile.mkdtemp(prefix="jobhunter-tests-")


def _clean_caches():
    for pattern in ("__pycache__", ".pytest_cache"):
        for path in ROOT.rglob(pattern):
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)


_clean_caches()


def pytest_sessionfinish(session, exitstatus):
    _clean_caches()


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. The session-level home redirect is the only environment mutation;
# it is guarded by setdefault so an operator-provided JOB_HUNTER_HOME wins.
