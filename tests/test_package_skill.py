# -*- coding: utf-8 -*-
"""Skill package contract: frontmatter, layout, safety scan and size budget."""
from __future__ import annotations

import re
import unittest

import _layout

from jobhunter import __version__
from jobhunter.mcp_server import TOOLS

ROOT = _layout.SKILL_ROOT
TEXT_SUFFIXES = {".md", ".json", ".py", ".txt", ".ini", ".toml", ".yaml", ".yml"}
BANNED_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip",
                   ".exe", ".dll", ".so", ".dylib", ".pyc", ".pyo", ".db", ".sqlite",
                   ".sqlite3", ".woff", ".woff2", ".ttf", ".mp3", ".mp4", ".mov"}


def _text_files():
    for path in ROOT.rglob("*"):
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def _frontmatter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    block = text[3:end]
    data = {}
    for line in block.splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip()
    return data, text[end + 4:]


class TestSkillFrontmatter(unittest.TestCase):
    def test_required_fields_and_version(self):
        meta, body = _frontmatter(ROOT / "SKILL.md")
        for key in ("name", "description", "description_zh", "description_en", "version",
                    "author", "display_name", "display_name_en", "category"):
            self.assertTrue(meta.get(key), key)
        self.assertEqual(meta["name"], "job-hunter")
        self.assertEqual(meta["display_name"], "求职军师")
        self.assertEqual(meta["version"], __version__)
        self.assertIn("Bash", meta["allowed-tools"])
        self.assertNotIn("\n\n\n", body[:200])

    def test_frontmatter_size_budget(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        front = text.split("\n---", 1)[0]
        self.assertLess(len(front.encode("utf-8")), 6144)

    def test_meta_json(self):
        import json
        meta = json.loads((ROOT / "_meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["_name"], "job-hunter")
        self.assertEqual(meta["version"], __version__)
        self.assertEqual(meta["entry"], "SKILL.md")
        self.assertIn("23 个 MCP 工具", meta["description"])
        self.assertTrue(meta["data_sources"])


class TestSkillLayout(unittest.TestCase):
    def test_required_paths(self):
        for rel in ("SKILL.md", "_meta.json", "requirements.txt", "jobhunter/__init__.py",
                    "jobhunter/cli.py", "jobhunter/mcp_server.py", "scripts/selfcheck.py",
                    "scripts/jobhunter_cli.py", "scripts/mcp_server.py", "scripts/install.py",
                    "examples/01-experienced-product-manager.md",
                    "examples/02-campus-data-analyst.md", "conftest.py", "pytest.ini",
                    "tests/runtests.py"):
            self.assertTrue((ROOT / rel).is_file(), rel)
        for rel in ("data", "references", "examples"):
            self.assertTrue((ROOT / rel).is_dir(), rel)

    def test_references_and_index(self):
        refs = sorted((ROOT / "references").glob("*.md"))
        self.assertEqual(len(refs), 16)
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for ref in refs:
            self.assertIn("references/%s" % ref.name, skill)
            text = ref.read_text(encoding="utf-8")
            self.assertGreater(len(text), 500, ref.name)
            self.assertTrue(text.startswith("# "), ref.name)

    def test_data_files_and_docs(self):
        names = {p.name for p in (ROOT / "data").glob("*.json")}
        self.assertEqual(names, {"skills_lexicon.json", "platforms.json",
                                 "company_risk_taxonomy.json", "cities.json",
                                 "ats_platforms.json", "interview_bank.json",
                                 "demo_jobs.json", "timelines.json",
                                 "offer_rubric.json"})
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for tool in TOOLS:
            self.assertIn(tool["name"], skill)
        for marker in ("门禁 A", "门禁 F", "不虚构", "最终提交"):
            self.assertIn(marker, skill)

    def test_examples_are_clearly_fictional(self):
        for path in (ROOT / "examples").glob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("虚构", text, path.name)
            self.assertIn("演示", text, path.name)


class TestSkillSafety(unittest.TestCase):
    def test_no_caches_or_bytecode(self):
        self.assertEqual(list(ROOT.rglob("__pycache__")), [])
        self.assertEqual(list(ROOT.rglob("*.pyc")), [])
        self.assertEqual(list(ROOT.rglob(".pytest_cache")), [])

    def test_no_binaries(self):
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue
            if path.relative_to(ROOT).as_posix() == "assets/cover.png":
                continue
            self.assertNotIn(path.suffix.lower(), BANNED_SUFFIXES, str(path))
            if path.suffix.lower() in TEXT_SUFFIXES:
                self.assertNotIn(b"\x00", path.read_bytes()[:4096], str(path))

    def test_decision_blocks(self):
        modules = list((ROOT / "jobhunter").glob("*.py")) + list((ROOT / "scripts").glob("*.py"))
        modules += [ROOT / "conftest.py", ROOT / "tests" / "runtests.py"]
        modules += [p for p in (ROOT / "tests").glob("test_*.py")]
        for path in modules:
            text = path.read_text(encoding="utf-8")
            self.assertIn("# LOGGING_AND_COMMENTS_DECISIONS", text, path.name)

    def test_no_absolute_paths_or_secrets(self):
        patterns = [re.compile(r"(?<![A-Za-z])[A-Za-z]:\\(?:Users|home|Documents|Desktop|"
                               r"claude|Git|Windows|Program)"),
                    re.compile(r"/Users/[A-Za-z]"), re.compile(r"/home/[A-Za-z]"),
                    re.compile(r"sk-[A-Za-z0-9]{20,}"),
                    re.compile(r"AKIA[0-9A-Z]{16}"),
                    re.compile(r"(?i)(?:api[_-]?key|client_secret|access_token)\s*=\s*"
                               r"['\"][A-Za-z0-9_\-]{16,}['\"]")]
        for path in _text_files():
            text = path.read_text(encoding="utf-8")
            for pattern in patterns:
                self.assertIsNone(pattern.search(text), "%s: %s" % (path.name, pattern.pattern))

    def test_size_and_file_budget(self):
        # 包体积/文件数预算只统计交付文件，排除 VCS 与缓存元数据：
        # .git 等不属于 git archive 分发包，本地历史膨胀不应触发预算。
        skip_dirs = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
        files = [p for p in ROOT.rglob("*")
                 if p.is_file() and not (set(p.relative_to(ROOT).parts) & skip_dirs)]
        total = sum(p.stat().st_size for p in files)
        self.assertLess(total, 3 * 1024 * 1024)
        self.assertLess(len(files), 200)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. This is the skill-level release gate: it checks the contract the
# marketplace enforces (frontmatter, layout, zero binaries) before the zip is built.
# Development files stay in the source tree; the build script decides what enters the
# uploaded skill package.
