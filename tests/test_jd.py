# -*- coding: utf-8 -*-
"""JD parsing tests: extraction, red flags, type detection and no-guess rules."""
from __future__ import annotations

import unittest

from _layout import data_path, demo_jobs, demo_posting
from jobhunter.jd import (extract_degree, extract_job_type, extract_location,
                          extract_years, find_skills, load_jobs, parse_job,
                          requirement_keywords)


class DemoParsingTests(unittest.TestCase):
    def test_first_demo_job_fields(self):
        job = demo_posting()
        self.assertEqual(job.company, "示例云科技（上海）有限公司")
        self.assertEqual(job.title, "高级产品经理（B 端）")
        self.assertEqual(job.location, "上海")
        self.assertEqual(job.company_type, "private")
        self.assertEqual(job.degree_req, "本科")
        self.assertEqual(job.years_min, 3.0)
        self.assertEqual(job.job_type, "experienced")
        self.assertEqual((job.salary["min_monthly"], job.salary["max_monthly"]), (25000, 35000))
        self.assertEqual(job.salary["months"], 14)
        for skill in ("SQL", "数据分析", "需求分析", "Axure", "Figma"):
            self.assertIn(skill, job.skills_required)
        self.assertEqual(job.red_flags, [])
        self.assertTrue(job.id)

    def test_demo_file_parses_all_postings_with_unique_ids(self):
        jobs = demo_jobs()
        self.assertEqual(len(jobs), 6)
        self.assertEqual(len({job.id for job in jobs}), 6)
        self.assertEqual(jobs[3].job_type, "public_sector")
        self.assertEqual(jobs[3].company_type, "public_institution")
        self.assertEqual(jobs[2].company_type, "foreign")

    def test_load_jobs_accepts_string_items(self):
        import tempfile
        from pathlib import Path
        from _layout import write_json
        with tempfile.TemporaryDirectory() as tmp:
            path = write_json(tmp, "jobs.json", ["招聘产品经理\n上海\n20-30K", demo_posting().to_dict()])
            jobs = load_jobs(path)
            self.assertEqual(len(jobs), 2)
            self.assertEqual(jobs[0].title, "产品经理")
            self.assertEqual(jobs[1].company, demo_posting().company)
            missing = Path(tmp) / "missing.json"
            with self.assertRaises(ValueError):
                load_jobs(missing)


class ExtractionTests(unittest.TestCase):
    def test_meta_overrides_dominate(self):
        job = parse_job("任意正文\n岗位职责：\n1. 负责产品规划", {
            "title": "产品经理", "company": "示例科技有限公司", "location": "北京",
            "company_type": "foreign", "salary_text": "30-40K", "url": "https://example.com/j/1",
        })
        self.assertEqual(job.title, "产品经理")
        self.assertEqual(job.company, "示例科技有限公司")
        self.assertEqual(job.location, "北京")
        self.assertEqual(job.company_type, "foreign")
        self.assertEqual(job.url, "https://example.com/j/1")
        self.assertEqual((job.salary["min_monthly"], job.salary["max_monthly"]), (30000, 40000))

    def test_salary_degree_and_years(self):
        job = parse_job("高级产品经理\n某科技有限公司\n上海\n25-35K·14薪\n"
                        "任职要求：\n1. 本科及以上学历，3-5 年产品经验\n2. 熟练使用 SQL")
        self.assertEqual(job.degree_req, "本科")
        self.assertEqual((job.years_min, job.years_max), (3.0, 5.0))
        self.assertEqual(job.salary["annual_min"], 350000)
        self.assertIn("SQL", job.skills_required)

    def test_degree_extraction_chooses_highest(self):
        self.assertEqual(extract_degree("本科及以上，硕士优先"), "硕士")
        self.assertEqual(extract_degree("学历不限"), "不限")
        self.assertEqual(extract_degree("有相关经验即可"), "")

    def test_years_extraction_variants(self):
        self.assertEqual(extract_years("3-5年"), (3.0, 5.0))
        self.assertEqual(extract_years("3年以上"), (3.0, None))
        self.assertEqual(extract_years("经验不限"), (0.0, None))
        self.assertEqual(extract_years("应届生"), (0.0, None))
        self.assertEqual(extract_years("有经验优先"), (None, None))

    def test_location_uses_city_catalog(self):
        self.assertEqual(extract_location("工作地点：上海 · 25-35K"), "上海")
        self.assertEqual(extract_location("远程办公"), "")
        self.assertEqual(extract_location("随便哪里", {"location": "杭州"}), "杭州")

    def test_job_type_detection(self):
        self.assertEqual(extract_job_type("2026 届校园招聘 管培生"), "campus")
        self.assertEqual(extract_job_type("事业单位公开招聘 综合管理岗"), "public_sector")
        self.assertEqual(extract_job_type("招聘实习生"), "intern")
        self.assertEqual(extract_job_type("兼职 日结"), "part_time")
        self.assertEqual(extract_job_type("社会招聘 产品经理"), "experienced")

    def test_find_skills_respects_token_boundaries(self):
        hits = find_skills("熟悉 Python 和 SQL，了解 Go 语言")
        self.assertIn("Python", hits)
        self.assertIn("SQL", hits)
        self.assertIn("Go", hits)
        self.assertNotIn("Go", find_skills("google analytics"))

    def test_requirement_keywords_returns_skill_metadata(self):
        keywords = requirement_keywords(demo_posting())
        self.assertIn("产品经理", keywords)
        self.assertEqual(keywords["产品经理"]["canonical"], "产品经理")


class PreferredExtractionTests(unittest.TestCase):
    def test_inline_priority_clause_only_marks_that_clause(self):
        job = parse_job("数据产品经理\n上海\n20-30K\n任职要求：本科，2 年以上数据分析经验，有互联网行业经验优先；熟悉 SQL。")
        self.assertIn("数据分析", job.skills_required)
        self.assertIn("SQL", job.skills_required)
        self.assertEqual(job.skills_preferred, [])

    def test_inline_priority_marks_its_own_skills(self):
        job = parse_job("产品经理\n上海\n20-30K\n任职要求：本科\n有 CRM 或 SaaS 产品经验优先；熟悉 SQL。")
        self.assertIn("SQL", job.skills_required)
        self.assertEqual(set(job.skills_preferred), {"CRM", "SaaS"})
        self.assertNotIn("CRM", job.skills_required)

    def test_bonus_section_feeds_preferred_list(self):
        job = parse_job("产品经理\n上海\n20-30K\n任职要求：本科\n加分项：\n- 有 SaaS 经验\n- 会 Figma")
        self.assertEqual(set(job.skills_preferred), {"SaaS", "Figma"})
        self.assertNotIn("SaaS", job.skills_required)

    def test_interview_format_is_not_a_skill(self):
        job = parse_job("综合管理岗\n南京\n薪资面议\n任职要求：\n1. 本科，有公文写作经验；\n2. 中共党员优先。\n说明：需参加统一笔试与结构化面试。")
        self.assertIn("公文写作", job.skills_required)
        self.assertNotIn("申论", job.skills_required)
        self.assertNotIn("申论", job.skills_preferred)


class RiskAndNoGuessTests(unittest.TestCase):
    def test_fee_and_social_insurance_flags(self):
        job = parse_job("高薪招聘 兼职 日结 押金 培训费 不交社保")
        ids = {flag["id"] for flag in job.red_flags}
        self.assertIn("fee_any", ids)
        self.assertIn("social_insurance_missing", ids)
        for flag in job.red_flags:
            self.assertTrue(flag["evidence"])
            self.assertTrue(flag["label"])

    def test_generic_hr_line_does_not_become_company(self):
        for text in ("招聘产品经理", "2026 届校园招聘 管培生", "事业单位公开招聘 综合管理岗",
                     "高薪招聘 兼职 日结"):
            job = parse_job(text)
            self.assertEqual(job.company, "", "不应从通用词猜测公司名：%s -> %r" % (text, job.company))
            self.assertIn("no_company", {w["id"] for w in job.warnings})

    def test_explicit_company_line_is_used(self):
        job = parse_job("公司名称：上海示例科技有限公司\n招聘产品经理\n上海\n20-30K")
        self.assertEqual(job.company, "上海示例科技有限公司")
        self.assertNotIn("no_company", {w["id"] for w in job.warnings})

    def test_negotiable_salary_warns_but_is_not_parsed_as_number(self):
        job = parse_job("综合管理岗\n某事业单位\n南京\n薪资面议")
        self.assertEqual(job.salary["kind"], "negotiable")
        self.assertTrue(job.salary["negotiable"])
        ids = {w["id"] for w in job.warnings}
        self.assertIn("no_salary", ids)
        self.assertNotIn("no_salary_parsed", ids)

    def test_missing_salary_gets_explicit_warning(self):
        job = parse_job("招聘产品经理\n上海\n负责产品规划")
        self.assertIn("no_salary_parsed", {w["id"] for w in job.warnings})
        self.assertIsNone(job.salary["min_monthly"])

    def test_unrecognized_skill_term_is_warned_not_invented(self):
        job = parse_job("产品经理\n上海\n20-30K\n任职要求：本科，熟悉 Kubernetes 与 COBOL")
        self.assertIn("Kubernetes", job.skills_required)
        self.assertNotIn("COBOL", job.skills_required)
        unknown = [w for w in job.warnings if w["id"] == "unknown_skill_terms"]
        self.assertEqual(len(unknown), 1)
        self.assertIn("COBOL", unknown[0]["label"])
        self.assertIn("COBOL", unknown[0]["evidence"])

    def test_common_business_acronyms_are_not_flagged(self):
        job = parse_job("运营经理\n上海\n15-20K\n任职要求：熟悉 KPI、OKR 与 B2B 业务")
        self.assertNotIn("unknown_skill_terms", {w["id"] for w in job.warnings})

    def test_empty_text_raises(self):
        with self.assertRaises(ValueError):
            parse_job("   ")


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# No logging. The company-no-guess test is a product invariant: generic hiring
# words must not be promoted to an employer name because background checks and
# resume headers would then reference a company that does not exist.
