# -*- coding: utf-8 -*-
"""CLI end-to-end: subprocess calls against a temporary JOB_HUNTER_HOME."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _layout

from jobhunter import __version__


class CliCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="jobhunter-cli-")
        cls.root = Path(cls._tmp.name)
        cls.env = os.environ.copy()
        cls.env["PYTHONPATH"] = str(_layout.SKILL_ROOT)
        cls.env["PYTHONDONTWRITEBYTECODE"] = "1"
        cls.env["PYTHONIOENCODING"] = "utf-8"
        cls.env["JOB_HUNTER_HOME"] = str(cls.root / "home")
        cls.profile = cls.root / "profile.json"
        cls.jobs = cls.root / "jobs.json"
        cls._run("demo", "--out", str(cls.root / "demo"), check=True)
        cls.profile = cls.root / "demo" / "profile.json"
        cls.jobs = cls.root / "demo" / "jobs.json"

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    @classmethod
    def _run(cls, *args, check=False):
        proc = subprocess.run([sys.executable, "-m", "jobhunter", *args],
                              cwd=str(_layout.SKILL_ROOT), env=cls.env,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        if check and proc.returncode != 0:
            raise AssertionError("CLI failed: %s\n%s" % (args, proc.stderr))
        return proc

    def test_version_and_help(self):
        proc = self._run("--version")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("jobhunter %s" % __version__, proc.stdout)
        proc = self._run()
        self.assertEqual(proc.returncode, 0)
        self.assertIn("usage: jobhunter", proc.stdout)

    def test_init_and_profile(self):
        path = self.root / "fresh.json"
        proc = self._run("init", "--profile", str(path), "--demo", "--force")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("已创建档案", proc.stdout)
        again = self._run("init", "--profile", str(path))
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("已存在", again.stderr)
        show = self._run("profile", "show", "--profile", str(path), "--json")
        self.assertEqual(show.returncode, 0)
        self.assertEqual(json.loads(show.stdout)["basic"]["name"], "林晓")
        validate = self._run("profile", "validate", "--profile", str(path), "--json")
        self.assertEqual(validate.returncode, 0)
        self.assertEqual(json.loads(validate.stdout)["completeness"], 96)
        summary = self._run("profile", "summary", "--profile", str(path))
        self.assertIn("林晓", summary.stdout)

    def test_demo_match_and_report(self):
        proc = self._run("match", "--profile", str(self.profile), "--jobs", str(self.jobs),
                         "--json", check=True)
        results = json.loads(proc.stdout)
        self.assertEqual(len(results), 6)
        self.assertEqual(results[0]["tier"], "优先投递")
        table = self._run("report", "--profile", str(self.profile), "--jobs", str(self.jobs),
                          "--checklist", check=True)
        self.assertIn("# 求职作战简报", table.stdout)
        self.assertIn("## 岗位筛选结果", table.stdout)
        self.assertIn("## 投递前检查清单", table.stdout)

    def test_resume_ats_summary(self):
        out = self.root / "resume.md"
        html = self.root / "resume.html"
        proc = self._run("resume", "--profile", str(self.profile), "--jobs", str(self.jobs),
                         "--out", str(out), "--html", str(html), "--ats", "--cover",
                         check=True)
        self.assertTrue(out.is_file())
        self.assertTrue(html.is_file())
        text = out.read_text(encoding="utf-8")
        self.assertIn("林晓", text)
        self.assertIn("## ATS 自检", text)
        self.assertIn("## 求职信", text)
        self.assertIn("关键词覆盖 100%", proc.stdout)

    def test_search_and_parse_jd(self):
        proc = self._run("search", "--profile", str(self.profile), "--type", "campus",
                         "--channels", "--json", check=True)
        plan = json.loads(proc.stdout[proc.stdout.index("{"):proc.stdout.rindex("}") + 1])
        self.assertEqual(plan["job_type"], "campus")
        self.assertTrue(plan["platforms"])
        self.assertIn("## 渠道清单", proc.stdout)
        proc = self._run("parse-jd", "--text",
                         "数据分析师\n上海\n20-30K\n任职要求：本科，3年经验，熟悉 SQL、Python",
                         "--json", check=True)
        job = json.loads(proc.stdout)
        self.assertEqual(job["title"], "数据分析师")
        self.assertIn("SQL", job["skills_required"])

    def test_forms_and_verify(self):
        fields = _layout.write_json(self.root, "fields.json", [
            {"label": "姓名", "name": "name", "type": "text", "required": True},
            {"label": "电子邮箱", "name": "email", "type": "email"},
            {"label": "身份证号", "name": "id_number", "type": "text"},
        ])
        base = ["forms", "--profile", str(self.profile), "--fields", str(fields), "--json"]
        no_consent = json.loads(self._run(*base, check=True).stdout)
        id_item = next(x for x in no_consent["fields"] if x["key"] == "id_number")
        self.assertEqual(id_item["action"], "ask_user")

        plan_path = self.root / "plan.json"
        saved = self._run(
            "forms", "--profile", str(self.profile), "--fields", str(fields),
            "--consent", "id_number", "--out", str(plan_path), check=True)
        self.assertIn("已保存", saved.stdout)
        consented = json.loads(plan_path.read_text(encoding="utf-8"))
        self.assertEqual(consented["counts"]["total"], 3)
        self.assertTrue(plan_path.is_file())
        observed = {x["selector"]: x["value"] for x in consented["fields"]
                    if x["action"] in ("fill", "select", "upload")}
        obs_path = _layout.write_json(self.root, "observed.json", observed)
        verify = self._run("verify-fill", "--plan", str(plan_path),
                           "--observed", str(obs_path), check=True)
        self.assertIn("一致", verify.stdout)

        observed[next(iter(observed))] = "被页面改写"
        _layout.write_json(self.root, "observed-bad.json", observed)
        bad = self._run("verify-fill", "--plan", str(plan_path),
                        "--observed", str(self.root / "observed-bad.json"), check=True)
        self.assertIn("人工核对", bad.stdout)

    def test_tracker_flow(self):
        board = self.root / "board.json"
        add = self._run("tracker", "add", "--board", str(board), "--title", "数据分析师",
                        "--company", "示例公司", "--location", "上海", "--status", "applied",
                        check=True)
        self.assertIn("已加入看板", add.stdout)
        listing = self._run("tracker", "list", "--board", str(board), "--json", check=True)
        data = json.loads(listing.stdout)
        app = data["applications"][0]
        self.assertEqual(app["company"], "示例公司")
        upd = self._run("tracker", "update", "--board", str(board), "--id", app["id"],
                        "--status", "interview", check=True)
        self.assertIn("已更新", upd.stdout)
        stats = json.loads(self._run("tracker", "stats", "--board", str(board),
                                     check=True).stdout)
        self.assertEqual(stats["interviews"], 1)
        csv_path = self.root / "board.csv"
        exported = self._run("tracker", "export", "--board", str(board), "--out",
                             str(csv_path), check=True)
        self.assertIn("已导出", exported.stdout)
        self.assertTrue(csv_path.read_text(encoding="utf-8-sig").startswith("id,"))
        ics_path = self.root / "board.ics"
        ics = self._run("tracker", "export", "--board", str(board), "--ics",
                        "--out", str(ics_path), check=True)
        self.assertIn("日历导出", ics.stdout)
        raw = ics_path.read_bytes()
        self.assertTrue(raw.startswith(b"BEGIN:VCALENDAR\r\n"))
        self.assertIn(b"BEGIN:VEVENT", raw)

    def test_offer_and_timeline(self):
        offers = _layout.write_json(self.root, "offers.json", [
            {"company": "A", "title": "产品经理", "base_monthly": 30000, "months": 14,
             "ratings": {"growth": 4, "team": 4, "stability": 4, "workload": 3,
                         "risk": 4, "commute": 4}},
            {"company": "B", "title": "产品经理", "base_monthly": 25000, "months": 15,
             "ratings": {"growth": 3, "team": 3, "stability": 3, "workload": 3,
                         "risk": 3, "commute": 3}},
        ])
        result = json.loads(self._run("offer", "--offers", str(offers),
                                      "--profile", str(self.profile), "--json",
                                      check=True).stdout)
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["offers"][0]["rank"], 1)
        self.assertIn("markdown", result)
        timeline = json.loads(self._run("timeline", "--type", "campus", "--start",
                                        "2026-12-01", "--weeks", "8", "--json",
                                        check=True).stdout)
        self.assertEqual(timeline["start"], "2026-12-01")
        self.assertEqual(len(timeline["phases"]), 6)

    def test_interview_actions(self):
        pack = json.loads(self._run("interview", "pack", "--profile", str(self.profile),
                                    "--jobs", str(self.jobs), "--json", check=True).stdout)
        self.assertEqual(pack["family"], "product")
        self.assertTrue(pack["questions"])
        star = json.loads(self._run("interview", "star", "--profile", str(self.profile),
                                    "--json", check=True).stdout)
        self.assertIn("bullets", star)
        salary = json.loads(self._run("interview", "salary", "--profile", str(self.profile),
                                      "--json", check=True).stdout)
        self.assertEqual(salary["target"], 350000)
        context = _layout.write_json(self.root, "followup.json", {
            "name": "林晓", "job": "产品经理", "company": "示例公司"})
        follow = self._run("interview", "followup", "--kind", "thank_you",
                           "--context", str(context), check=True)
        self.assertIn("林晓", follow.stdout)
        debrief = json.loads(self._run("interview", "debrief", "--text",
                                       "有一题没答上，薪资没谈清", "--json", check=True).stdout)
        self.assertTrue(debrief["risks"])

    def test_error_paths(self):
        missing = self._run("profile", "show", "--profile", str(self.root / "nope.json"))
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("档案不存在", missing.stderr)
        bad_match = self._run("match", "--profile", str(self.profile),
                              "--jobs", str(self.root / "nope.json"))
        self.assertNotEqual(bad_match.returncode, 0)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. Every CLI call is a real subprocess with JOB_HUNTER_HOME redirected under
# TemporaryDirectory, so the suite exercises argument parsing, encoding and exit codes
# without touching the user's real profile or the skill directory.
