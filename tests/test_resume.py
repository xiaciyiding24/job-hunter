# -*- coding: utf-8 -*-
"""Resume generation, rendering, ATS checks and cover letters."""
from __future__ import annotations

import copy
import unittest
from types import SimpleNamespace

import _layout  # noqa: F401  (bootstrap)

from jobhunter.profile import sample_profile
from jobhunter.resume import ats_check, build_resume, cover_letter, render_html, render_markdown


def _job(title="高级产品经理（B 端）", required=None, preferred=None):
    return SimpleNamespace(
        title=title,
        company="示例云科技（上海）有限公司",
        skills_required=list(required or []),
        skills_preferred=list(preferred or []),
    )


class TestBuildResume(unittest.TestCase):
    def setUp(self):
        self.profile = sample_profile("experienced")
        self.job = _layout.demo_posting()

    def test_core_fields(self):
        resume = build_resume(self.profile, self.job)
        self.assertEqual(resume["name"], "林晓")
        self.assertEqual(resume["target"], "高级产品经理（B 端）")
        self.assertIn("13800000000", resume["contact"])
        self.assertIn("linxiao@example.com", resume["contact"])
        self.assertEqual(resume["job_type"], "experienced")
        self.assertEqual(resume["lang"], "zh")
        self.assertEqual(resume["placeholders"], [])

    def test_skills_prioritized_by_job(self):
        resume = build_resume(self.profile, self.job)
        technical = resume["skills"]["technical"]
        self.assertEqual(technical[0], "SQL")
        self.assertIn("Python", technical)
        self.assertEqual(resume["required_matched"], self.job.skills_required)

    def test_gaps_reported_never_inserted(self):
        job = _job(required=["Go", "Kubernetes"])
        resume = build_resume(self.profile, job)
        self.assertEqual(set(resume["gaps"]), {"Go", "Kubernetes"})
        text = render_markdown(resume)
        self.assertNotIn("Kubernetes", text)
        self.assertTrue(any("无法从画像中证明" in w for w in resume["warnings"]))

    def test_placeholder_when_name_missing(self):
        profile = copy.deepcopy(self.profile)
        profile["basic"]["name"] = ""
        resume = build_resume(profile, self.job)
        self.assertEqual(resume["placeholders"], ["姓名未填写"])
        self.assertIn("（姓名）", render_markdown(resume))

    def test_warnings_for_missing_education_and_contact(self):
        profile = copy.deepcopy(self.profile)
        profile["education"] = []
        profile["basic"]["phone"] = ""
        profile["basic"]["email"] = ""
        profile["basic"]["city"] = ""
        resume = build_resume(profile, self.job)
        joined = " ".join(resume["warnings"])
        self.assertIn("教育经历为空", joined)
        self.assertIn("缺少联系方式", joined)

    def test_campus_puts_education_first(self):
        profile = sample_profile("campus")
        resume = build_resume(profile, _layout.demo_jobs()[1])
        md = render_markdown(resume)
        self.assertEqual(resume["job_type"], "campus")
        self.assertLess(md.index("## 教育背景"), md.index("## 实习经历"))
        self.assertNotIn("## 工作经历", md)

    def test_experienced_puts_work_before_education(self):
        md = render_markdown(build_resume(self.profile, self.job))
        self.assertLess(md.index("## 工作经历"), md.index("## 教育背景"))

    def test_improvements_flag_unquantified_bullets(self):
        profile = copy.deepcopy(self.profile)
        profile["experiences"][0]["responsibilities"] = ["负责 B 端客户管理模块的需求分析与迭代"]
        resume = build_resume(profile, self.job)
        self.assertTrue(any("缺少量化结果" in x for x in resume["improvements"]))
        self.assertLessEqual(len(resume["improvements"]), 8)

    def test_english_summary_and_labels(self):
        resume = build_resume(self.profile, self.job, lang="en")
        self.assertEqual(resume["labels"]["summary"], "Summary")
        self.assertIn("years of experience", resume["summary"])
        self.assertIn("targeting", resume["summary"])
        self.assertTrue(any("英文内容按原样保留" in w for w in resume["warnings"]))


class TestRender(unittest.TestCase):
    def setUp(self):
        self.resume = build_resume(sample_profile("experienced"), _layout.demo_posting())

    def test_markdown_sections(self):
        md = render_markdown(self.resume)
        for heading in ("# 林晓", "## 个人概述", "## 核心技能", "## 工作经历",
                        "## 教育背景", "## 证书与语言"):
            self.assertIn(heading, md)
        self.assertIn("13800000000 | linxiao@example.com", md)

    def test_html_escapes_user_content(self):
        resume = copy.deepcopy(self.resume)
        resume["name"] = "<script>alert(1)</script>"
        html = render_html(resume)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("<!DOCTYPE html>", html)

    def test_html_has_core_sections(self):
        html = render_html(self.resume)
        self.assertIn("<h1>林晓</h1>", html)
        self.assertIn("个人概述", html)
        self.assertIn("工作经历", html)


class TestATSCheck(unittest.TestCase):
    def setUp(self):
        self.profile = sample_profile("experienced")
        self.job = _layout.demo_posting()
        self.text = render_markdown(build_resume(self.profile, self.job))

    def test_full_match_scores_high(self):
        ats = ats_check(self.text, self.job, self.profile)
        self.assertEqual(ats["keyword_coverage"], 100)
        self.assertEqual(ats["missing_required"], [])
        self.assertGreaterEqual(ats["score"], 90)
        self.assertIn("林晓", ats["file_name"])
        self.assertIn("不模拟任何特定厂商", ats["note"])

    def test_missing_keywords_reported_not_rewritten(self):
        text = self.text.replace("SQL", "数据库")
        ats = ats_check(text, self.job, self.profile)
        self.assertIn("SQL", ats["missing_required"])
        self.assertLess(ats["keyword_coverage"], 100)
        self.assertTrue(any("不要编造" in s for s in ats["suggestions"]))

    def test_structure_checks_fail_on_plain_text(self):
        ats = ats_check("随便写一点内容", self.job, self.profile)
        failed = [c["item"] for c in ats["checks"] if not c["pass"]]
        self.assertIn("结构：联系方式", failed)
        self.assertIn("结构：个人概述", failed)
        self.assertLess(ats["score"], 60)

    def test_no_required_skills_is_full_coverage(self):
        job = _job(required=[], preferred=[])
        ats = ats_check("个人概述\n核心技能\n工作经历\n教育背景\n13800000000", job, self.profile)
        self.assertEqual(ats["keyword_coverage"], 100)
        self.assertEqual(ats["missing_required"], [])
        self.assertLessEqual(ats["score"], 100)

    def test_file_name_replaces_slash(self):
        ats = ats_check(self.text, _job(title="增长/运营"), self.profile)
        self.assertNotIn("/", ats["file_name"])
        self.assertTrue(ats["file_name"].endswith("-简历.md"))


class TestCoverLetter(unittest.TestCase):
    def setUp(self):
        self.profile = sample_profile("experienced")
        self.job = _layout.demo_posting()

    def test_chinese_salutation_and_facts(self):
        text = cover_letter(self.profile, self.job)
        self.assertIn("尊敬的示例云科技（上海）有限公司招聘负责人", text)
        self.assertIn("高级产品经理（B 端）", text)
        self.assertIn("林晓", text)
        self.assertIn("13800000000", text)

    def test_english_version(self):
        text = cover_letter(self.profile, self.job, "en")
        self.assertTrue(text.startswith("Dear Hiring Manager"))
        self.assertIn("高级产品经理（B 端）", text)
        self.assertIn("林晓", text)

    def test_gap_skills_only_named_as_gaps_in_letter(self):
        text = cover_letter(self.profile, _job(required=["Kubernetes", "Go"]))
        self.assertNotIn("经历覆盖Kubernetes", text)
        self.assertIn("补足Kubernetes", text)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# Tests assert the truthfulness contract directly: gap skills must be absent from
# rendered text, ATS suggestions must tell the user not to fabricate, and HTML must
# escape profile-supplied strings. No logging needed in test code.
