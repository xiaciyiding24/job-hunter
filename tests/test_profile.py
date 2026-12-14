# -*- coding: utf-8 -*-
"""Profile schema, completeness, validation and merge tests."""
from __future__ import annotations

import unittest

from _layout import demo_profile
from jobhunter.profile import (all_skills, completeness, empty_profile,
                               expected_annual, merge_profile,
                               normalize_profile, profile_text, redacted,
                               sample_profile, summary, validate_profile,
                               years_experience)


class SchemaTests(unittest.TestCase):
    def test_empty_profile_has_all_sections(self):
        profile = empty_profile()
        for key in ("basic", "job_search", "education", "experiences", "internships",
                    "projects", "skills", "preferences", "self_pr", "resume",
                    "constraints", "meta"):
            self.assertIn(key, profile)
        self.assertEqual(profile["basic"]["nationality"], "中国")
        self.assertEqual(profile["job_search"]["type"], "experienced")

    def test_normalize_fills_missing_but_keeps_user_values(self):
        profile = normalize_profile({
            "basic": {"name": "张三", "phone": "13800000000", "unexpected": "keep"},
            "skills": {"technical": "SQL"},
            "job_search": {"locations": "上海"},
        })
        self.assertEqual(profile["basic"]["name"], "张三")
        self.assertEqual(profile["basic"]["unexpected"], "keep")
        self.assertEqual(profile["basic"]["links"], {"linkedin": "", "github": "", "portfolio": ""})
        self.assertEqual(profile["skills"]["technical"], ["SQL"])
        self.assertEqual(profile["skills"]["tools"], [])
        self.assertEqual(profile["job_search"]["locations"], ["上海"])
        self.assertIn("meta", profile)

    def test_sample_profile_is_complete_and_valid(self):
        profile = demo_profile()
        percent, missing = completeness(profile)
        self.assertEqual(percent, 96)
        self.assertEqual(missing, [])
        self.assertEqual(validate_profile(profile)["errors"], [])

    def test_sample_campus_profile_uses_internships(self):
        profile = demo_profile("campus")
        self.assertEqual(profile["job_search"]["type"], "campus")
        self.assertEqual(profile["experiences"], [])
        self.assertTrue(profile["internships"])
        self.assertGreaterEqual(completeness(profile)[0], 80)


class ValidationTests(unittest.TestCase):
    def test_empty_profile_has_blocking_errors(self):
        result = validate_profile(empty_profile())
        self.assertIn("缺少姓名", result["errors"])
        self.assertTrue(any("联系方式" in x for x in result["errors"]))

    def test_bad_email_and_reversed_salary_are_errors(self):
        profile = normalize_profile(demo_profile())
        profile["basic"]["email"] = "not-an-email"
        profile["job_search"]["salary_min"] = 30000
        profile["job_search"]["salary_max"] = 20000
        result = validate_profile(profile)
        self.assertIn("邮箱格式不正确", result["errors"])
        self.assertIn("期望薪资下限大于上限", result["errors"])

    def test_time_order_is_checked(self):
        profile = normalize_profile(demo_profile())
        profile["education"][0]["start"] = "2018-09"
        profile["education"][0]["end"] = "2014-06"
        profile["experiences"][0]["start"] = "2023-01"
        profile["experiences"][0]["end"] = "2022-01"
        errors = validate_profile(profile)["errors"]
        self.assertTrue(any("教育经历" in x and "晚于" in x for x in errors))
        self.assertTrue(any("工作经历" in x and "晚于" in x for x in errors))

    def test_campus_with_full_time_experience_warns(self):
        profile = normalize_profile(demo_profile())
        profile["job_search"]["type"] = "campus"
        warnings = validate_profile(profile)["warnings"]
        self.assertTrue(any("校招" in x and "工作经历" in x for x in warnings))


class MergeTests(unittest.TestCase):
    def test_nested_patch_does_not_pollute_sections(self):
        base = demo_profile()
        merged = merge_profile(base, {
            "basic": {"city": "北京"},
            "job_search": {"target_titles": ["数据产品经理"]},
        })
        self.assertEqual(merged["basic"]["city"], "北京")
        self.assertEqual(merged["basic"]["name"], "林晓")
        self.assertEqual(merged["job_search"]["target_titles"], ["数据产品经理"])
        self.assertEqual(merged["job_search"]["salary_min"], 18000)
        self.assertNotIn("education", merged["job_search"])
        self.assertNotIn("basic", merged["job_search"])

    def test_list_patch_replaces_only_that_list(self):
        merged = merge_profile(demo_profile(), {"skills": {"technical": ["Go"]}})
        self.assertEqual(merged["skills"]["technical"], ["Go"])
        self.assertTrue(merged["skills"]["tools"])
        self.assertTrue(merged["skills"]["languages"])

    def test_none_values_are_ignored(self):
        base = demo_profile()
        merged = merge_profile(base, {"basic": {"city": None, "phone": "13900000000"}})
        self.assertEqual(merged["basic"]["city"], "上海")
        self.assertEqual(merged["basic"]["phone"], "13900000000")


class DerivedValueTests(unittest.TestCase):
    def test_years_experience_merges_overlapping_intervals(self):
        profile = normalize_profile({"experiences": [
            {"company": "A", "title": "X", "start": "2018-01", "end": "2020-01"},
            {"company": "B", "title": "Y", "start": "2019-01", "end": "2021-01"},
        ]})
        self.assertEqual(years_experience(profile), 3.0)

    def test_internships_count_half(self):
        profile = normalize_profile({"internships": [
            {"company": "C", "title": "实习生", "start": "2023-01", "end": "2024-01"},
        ]})
        self.assertEqual(years_experience(profile), 0.5)

    def test_sample_tenure_is_plausible(self):
        self.assertTrue(7.5 <= years_experience(demo_profile()) <= 9.0)

    def test_expected_annual_applies_months(self):
        self.assertEqual(expected_annual(demo_profile()), (252000, 350000))

    def test_all_skills_and_profile_text(self):
        profile = demo_profile()
        skills = all_skills(profile)
        self.assertIn("SQL", skills)
        self.assertIn("PMP", skills)
        text = profile_text(profile)
        self.assertIn("示例科技有限公司", text)
        self.assertIn("sql", text)

    def test_summary_fields(self):
        data = summary(demo_profile())
        self.assertEqual(data["name"], "林晓")
        self.assertEqual(data["salary"], "25-35万/年")
        self.assertEqual(data["job_type"], "社会招聘")
        self.assertGreaterEqual(data["completeness"], 90)

    def test_redacted_masks_sensitive_basic_fields(self):
        profile = demo_profile()
        profile["basic"].update({"id_number": "310000000000000000",
                                 "address": "某路 1 号", "phone": "13800000000"})
        masked = redacted(profile)
        self.assertEqual(masked["basic"]["id_number"], "***")
        self.assertEqual(masked["basic"]["address"], "***")
        self.assertEqual(masked["basic"]["phone"], "138****0000")
        self.assertEqual(masked["basic"]["name"], "林晓")


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# No logging. The nested-merge regression test exists because merge_profile once
# re-normalised sub-dicts as full profiles and injected whole sections into
# job_search; the pollution check must not be relaxed.
