# -*- coding: utf-8 -*-
"""The offline self-check must pass and keep its pinned counts."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import unittest

import _layout

SCRIPT = _layout.SKILL_ROOT / "scripts" / "selfcheck.py"


def _load():
    spec = importlib.util.spec_from_file_location("jobhunter_selfcheck", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestSelfcheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = _load()

    def test_run_checks_passes(self):
        result = self.module.run_checks()
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["ok"])
        joined = "\n".join(result["checks"])
        for marker in ("版本链", "数据量", "MCP 工具", "演示档案", "匹配：", "简历：ATS",
                       "网申：", "背调：", "面试：", "看板与简报", "JD 解析"):
            self.assertIn(marker, joined)
        self.assertEqual(result["version"], self.module.__dict__["__version__"])
        self.assertTrue(result["root"].endswith("job-hunter"))

    def test_pinned_counts_match_data(self):
        counts = {}
        lex = _layout.load_data("skills_lexicon.json")
        counts["skills"] = len(lex["skills"])
        counts["role_families"] = len(lex["role_families"])
        counts["platforms"] = len(_layout.load_data("platforms.json")["platforms"])
        counts["cities"] = len(_layout.load_data("cities.json")["cities"])
        tax = _layout.load_data("company_risk_taxonomy.json")
        counts["dimensions"] = len(tax["dimensions"])
        counts["company_types"] = len(tax["company_types"])
        counts["vetoes"] = len(tax["vetoes"])
        ats = _layout.load_data("ats_platforms.json")
        counts["ats_fields"] = len(ats["fields"])
        counts["ats_sensitive"] = len(ats["sensitive_keys"])
        counts["ats_platforms"] = len(ats["platforms"])
        bank = _layout.load_data("interview_bank.json")
        counts["interview_questions"] = len(bank["questions"])
        counts["interview_rounds"] = len(bank["rounds"])
        counts["demo_jobs"] = len(_layout.load_data("demo_jobs.json"))
        counts["timeline_types"] = len(_layout.load_data("timelines.json")["types"])
        counts["offer_dimensions"] = len(
            _layout.load_data("offer_rubric.json")["dimensions"])
        counts["mcp_tools"] = len(self.module.TOOLS)
        self.assertEqual(counts, self.module.EXPECTED)

    def test_json_and_human_exit_codes(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = self.module.main(["--json"])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertTrue(payload["ok"])
        self.assertIn("checks", payload)
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = self.module.main([])
        self.assertEqual(code, 0)
        self.assertIn("结论：通过", buffer.getvalue())

    def test_script_is_offline_and_read_only_by_construction(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for banned in ("requests.", "urlopen", "socket.", "subprocess."):
            self.assertNotIn(banned, source)
        self.assertNotIn("write_text", source)
        self.assertNotIn("save_json", source)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. The self-check script is imported by path, then its JSON and human
# entry points run under redirected stdout so exit codes and output shape are both
# verified without touching the real home directory.
