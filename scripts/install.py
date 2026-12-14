# -*- coding: utf-8 -*-
"""Offline installer / inspector for the job-hunter skill.

Examples:
    python scripts/install.py --check
    python scripts/install.py --print-mcp-config
    python scripts/install.py --copy-to "C:/skills/job-hunter" --force

No network, no registry edits, no password handling. Copy mode skips tests,
caches and bytecode because the skill upload format does not need them.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", "tests", ".git", ".idea", ".vscode"}
EXCLUDE_FILES = {"conftest.py", "pytest.ini"}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".log", ".tmp", ".db", ".sqlite", ".sqlite3"}


def _ignore(_dir, names):
    out = set()
    for name in names:
        if name in EXCLUDE_DIRS or name in EXCLUDE_FILES:
            out.add(name)
        elif Path(name).suffix.lower() in EXCLUDE_SUFFIX:
            out.add(name)
    return out


def print_mcp_config():
    server = ROOT / "scripts" / "mcp_server.py"
    config = {"mcpServers": {"jobhunter": {
        "command": sys.executable,
        "args": [str(server)],
        "env": {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
    }}}
    print(json.dumps(config, ensure_ascii=False, indent=2))


def run_check():
    script = ROOT / "scripts" / "selfcheck.py"
    proc = subprocess.run([sys.executable, str(script)], cwd=str(ROOT),
                          text=True, encoding="utf-8")
    return proc.returncode


def copy_skill(target, force=False):
    target = Path(target).expanduser().resolve()
    if target == ROOT:
        raise SystemExit("目标目录不能是技能自身：%s" % target)
    if target.exists() and any(target.iterdir()) and not force:
        raise SystemExit("目标目录非空：%s（用 --force 覆盖同名文件）" % target)
    target.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT, target, dirs_exist_ok=True, ignore=_ignore)
    print("已复制技能到：%s" % target)
    print("入口：%s" % (target / "SKILL.md"))
    print("自检：python \"%s\"" % (target / "scripts" / "selfcheck.py"))
    print("MCP：python \"%s\"" % (target / "scripts" / "mcp_server.py"))


def main(argv=None):
    parser = argparse.ArgumentParser(description="job-hunter 安装/配置助手（离线）")
    parser.add_argument("--check", action="store_true", help="运行离线自检")
    parser.add_argument("--print-mcp-config", action="store_true", help="打印 MCP 客户端配置")
    parser.add_argument("--copy-to", default="", help="复制技能到指定目录")
    parser.add_argument("--force", action="store_true", help="覆盖目标目录中的同名文件")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if args.copy_to:
        copy_skill(args.copy_to, force=args.force)
        return 0
    if args.print_mcp_config:
        print_mcp_config()
        return 0
    if args.check or len(sys.argv) == 1:
        return run_check()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# No logging. Copy mode explicitly excludes tests and caches so the result matches
# the uploadable skill layout; it refuses a non-empty target without --force to
# avoid overwriting a user's in-progress edits.
