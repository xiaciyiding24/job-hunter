# -*- coding: utf-8 -*-
"""Shared bootstrap for the skill test suite (not collected as a test module).

Resolves the package from either the source tree (skills/job-hunter) or an
extracted zip copy, redirects JOB_HUNTER_HOME outside the package, and exposes
small fixture helpers. No test may write into the skill directory.
"""
from __future__ import annotations

import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

TESTS_DIR = Path(__file__).resolve().parent
SKILL_ROOT = TESTS_DIR.parent
PACKAGE_ROOT = SKILL_ROOT.parents[1]

if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))

if not os.environ.get("JOB_HUNTER_HOME"):
    _HOME = tempfile.mkdtemp(prefix="jobhunter-tests-")
    os.environ["JOB_HUNTER_HOME"] = _HOME
    atexit.register(shutil.rmtree, _HOME, True)


def _clean_caches(root=SKILL_ROOT):
    for name in ("__pycache__", ".pytest_cache"):
        for path in root.rglob(name):
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
    for path in root.rglob("*.pyc"):
        try:
            path.unlink()
        except OSError:
            pass


_clean_caches()


def data_path(name):
    return SKILL_ROOT / "data" / name


def load_data(name):
    return json.loads(data_path(name).read_text(encoding="utf-8"))


def demo_profile(kind="experienced"):
    from jobhunter.profile import sample_profile
    return sample_profile(kind)


def demo_jobs():
    from jobhunter.jd import load_jobs
    return load_jobs(data_path("demo_jobs.json"))


def demo_posting():
    return demo_jobs()[0]


def write_json(directory, name, data):
    path = Path(directory) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def sample_form_fields():
    return [
        {"label": "姓名", "name": "name", "type": "text", "required": True},
        {"label": "手机号", "name": "phone", "type": "tel", "required": True},
        {"label": "电子邮箱", "name": "email", "type": "email"},
        {"label": "身份证号", "name": "id_number", "type": "text"},
        {"label": "最高学历", "name": "degree", "type": "select",
         "options": ["本科", "硕士", "博士"]},
        {"label": "期望薪资", "name": "expected_salary", "type": "text"},
        {"label": "你对加班的看法", "name": "free_text", "type": "textarea"},
    ]


# LOGGING_AND_COMMENTS_DECISIONS
# Test bootstrap only. It deliberately has no logging and the single environment
# mutation (JOB_HUNTER_HOME) is setdefault-guarded so a caller-provided value wins.
