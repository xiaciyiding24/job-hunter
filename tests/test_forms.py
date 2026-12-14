# -*- coding: utf-8 -*-
"""Web application forms: field matching, consent, plans and read-back."""
from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

import _layout  # noqa: F401  (bootstrap)

from jobhunter.forms import (build_fill_plan, canonical_fields, catalog, consent_list,
                             match_field, platform_for_url, render_plan, sensitive_keys,
                             submission_policy, verify_report)
from jobhunter.profile import sample_profile


class TestCatalog(unittest.TestCase):
    def test_catalog_sizes(self):
        self.assertEqual(len(canonical_fields()), 46)
        self.assertEqual(len(sensitive_keys()), 15)
        self.assertEqual(len(catalog().get("platforms") or {}), 18)

    def test_core_sensitive_keys_are_canonical_fields(self):
        keys = {f["key"] for f in canonical_fields()}
        for key in ("id_number", "hukou", "address", "political_status",
                    "marital_status", "ethnicity"):
            self.assertIn(key, keys)
            self.assertIn(key, sensitive_keys())

    def test_submission_policy_covers_user_only_and_no_bypass(self):
        joined = " ".join(submission_policy())
        self.assertIn("用户", joined)
        self.assertIn("验证码", joined)
        self.assertIn("不得代点", joined)
        self.assertIn("不要保存用户密码", joined)
        self.assertIn("反爬", joined)

    def test_platform_detection(self):
        cases = {
            "https://app.mokahr.com/campus/apply": "moka",
            "https://example.zhiye.com/social": "beisen",
            "https://acme.wd1.myworkdayjobs.com/en-US/job/123": "workday",
            "https://jobs.lever.co/acme/123": "lever",
            "https://example.com/jobs/1": None,
            "": None,
        }
        for url, expected in cases.items():
            info = platform_for_url(url)
            if expected is None:
                self.assertIsNone(info, url)
            else:
                self.assertEqual(info["id"], expected, url)


class TestMatchField(unittest.TestCase):
    def test_common_labels(self):
        cases = {
            ("手机号", "tel"): "phone",
            ("联系电话", "text"): "phone",
            ("电子邮箱", "email"): "email",
            ("姓名", "text"): "name",
            ("最高学历", "select"): "degree",
            ("身份证号码", "text"): "id_number",
            ("公司名称", "text"): "company",
        }
        for (label, ftype), key in cases.items():
            hit = match_field({"label": label, "type": ftype})
            self.assertIsNotNone(hit, label)
            self.assertEqual(hit["key"], key, label)

    def test_verification_code_is_not_a_resume_field(self):
        self.assertIsNone(match_field({"label": "短信验证码", "type": "text"}))

    def test_used_key_lowers_confidence(self):
        fresh = match_field({"label": "姓名", "type": "text"})
        reused = match_field({"label": "姓名", "type": "text"}, {"name"})
        self.assertLess(reused["confidence"], fresh["confidence"])


class TestFillPlan(unittest.TestCase):
    def setUp(self):
        self.profile = sample_profile("experienced")
        self.fields = _layout.sample_form_fields()

    def _by_key(self, plan, key):
        return next(x for x in plan["fields"] if x["key"] == key)

    def test_base_plan_counts_and_values(self):
        plan = build_fill_plan(self.profile, self.fields)
        self.assertEqual(plan["counts"], {"total": 7, "fill": 5, "ask": 2, "blank": 0})
        self.assertEqual(self._by_key(plan, "name")["value"], "林晓")
        self.assertEqual(self._by_key(plan, "degree")["action"], "select")
        self.assertEqual(self._by_key(plan, "expected_salary")["value"],
                         "18000-25000元/月·14薪（年约25-35万）")
        self.assertIn("只能由用户本人点击", plan["submit_rule"])
        self.assertIn("验证码", plan["next_step"])

    def test_sensitive_field_defaults_blank(self):
        plan = build_fill_plan(self.profile, self.fields)
        item = self._by_key(plan, "id_number")
        self.assertTrue(item["sensitive"])
        self.assertEqual(item["value"], "")
        self.assertEqual(item["action"], "ask_user")
        self.assertIn("逐项同意", item["reason"])
        for row in plan["fields"]:
            if row["sensitive"]:
                self.assertEqual(row["value"], "")

    def test_consent_enables_only_that_key(self):
        profile = copy.deepcopy(self.profile)
        profile["basic"]["id_number"] = "320100199601011234"
        plan = build_fill_plan(profile, self.fields, consent=["id_number"])
        item = self._by_key(plan, "id_number")
        self.assertEqual(item["action"], "fill")
        self.assertEqual(item["value"], "320100199601011234")
        self.assertEqual(consent_list(plan), [{"key": "id_number", "label": "身份证号"}])
        for row in plan["fields"]:
            if row["sensitive"] and row["key"] != "id_number":
                self.assertEqual(row["value"], "")

    def test_missing_profile_value_leaves_blank(self):
        profile = copy.deepcopy(self.profile)
        profile["basic"]["city"] = ""
        fields = [{"label": "现居城市", "name": "city", "type": "text"}]
        plan = build_fill_plan(profile, fields)
        self.assertEqual(plan["fields"][0]["action"], "leave_blank")
        self.assertEqual(plan["counts"]["blank"], 1)

    def test_unmatched_select_option_requires_user(self):
        profile = copy.deepcopy(self.profile)
        fields = [{"label": "最高学历", "name": "degree", "type": "select",
                   "options": ["大专", "博士"]}]
        plan = build_fill_plan(profile, fields)
        item = plan["fields"][0]
        self.assertEqual(item["value"], "本科")
        self.assertEqual(item["action"], "ask_user")
        self.assertIn("人工确认", item["reason"])

    def test_file_field_checks_local_path(self):
        profile = copy.deepcopy(self.profile)
        profile["resume"]["path"] = "D:/definitely/missing/resume.pdf"
        fields = [{"label": "简历附件", "name": "resume_file", "type": "file"}]
        plan = build_fill_plan(profile, fields)
        self.assertEqual(plan["fields"][0]["action"], "ask_user")
        with tempfile.TemporaryDirectory() as tmp:
            actual = Path(tmp) / "resume.md"
            actual.write_text("demo", encoding="utf-8")
            profile["resume"]["path"] = str(actual)
            plan = build_fill_plan(profile, fields)
            self.assertEqual(plan["fields"][0]["action"], "upload")
            self.assertEqual(plan["fields"][0]["value"], str(actual))

    def test_unknown_field_is_never_guessed(self):
        plan = build_fill_plan(self.profile, [{"label": "你对加班的看法", "name": "q1"}])
        item = plan["fields"][0]
        self.assertEqual(item["key"], "")
        self.assertEqual(item["action"], "ask_user")
        self.assertIn("未匹配", item["reason"])
        self.assertEqual(plan["unknown"], [item])

    def test_platform_attached_from_url(self):
        plan = build_fill_plan(self.profile, self.fields,
                               url="https://app.mokahr.com/campus/apply")
        self.assertEqual(plan["platform"]["id"], "moka")
        self.assertEqual(plan["platform"]["name"], "Moka")

    def test_input_fields_not_mutated(self):
        fields = copy.deepcopy(self.fields)
        build_fill_plan(self.profile, fields)
        self.assertEqual(fields, self.fields)


class TestRenderPlan(unittest.TestCase):
    def test_plan_markdown(self):
        plan = build_fill_plan(sample_profile("experienced"), _layout.sample_form_fields())
        md = render_plan(plan)
        self.assertIn("## 网申填写计划", md)
        self.assertIn("共 7，自动 5，待确认 2，留空 0", md)
        self.assertIn("| 姓名 | 林晓 | 自动填写 |", md)
        self.assertIn("需要你确认或补充", md)
        self.assertIn("最终提交按钮只能由用户本人点击", md)
        self.assertNotIn("320100199601011234", md)


class TestVerifyReport(unittest.TestCase):
    def setUp(self):
        self.plan = build_fill_plan(sample_profile("experienced"),
                                    _layout.sample_form_fields())
        self.observed = {x["selector"]: x["value"] for x in self.plan["fields"]
                         if x["action"] in ("fill", "select", "upload")}

    def test_all_confirmed(self):
        report = verify_report(self.plan, self.observed)
        self.assertTrue(report["ok"])
        self.assertEqual(report["confirmed"], 5)
        self.assertIn("一致", report["message"])

    def test_mismatch_and_missing_are_reported(self):
        observed = dict(self.observed)
        name_selector = next(x["selector"] for x in self.plan["fields"] if x["key"] == "name")
        observed[name_selector] = "张三"
        dropped = next(x["selector"] for x in self.plan["fields"] if x["key"] == "email")
        observed.pop(dropped)
        report = verify_report(self.plan, observed)
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["mismatched"]), 1)
        self.assertEqual(report["mismatched"][0]["observed"], "张三")
        self.assertEqual(len(report["missing"]), 1)
        self.assertIn("人工核对", report["message"])

    def test_blank_and_ask_items_are_ignored(self):
        report = verify_report(self.plan, {})
        self.assertFalse(report["ok"])
        self.assertEqual(report["confirmed"], 0)
        self.assertEqual(len(report["missing"]), 5)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# Tests pin the consent boundary: no sensitive value may appear in a plan without
# an explicit per-key consent, and the final submit is always the user's action.
# Temporary files live in a TemporaryDirectory outside the package tree.
