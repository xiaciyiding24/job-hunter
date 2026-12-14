# -*- coding: utf-8 -*-
"""Employer background-check tests: grading, vetoes, negation and coverage."""
from __future__ import annotations

import unittest

from _layout import load_data
from jobhunter.company import (_negated, assess, checklist, company_types,
                               dimensions, render_assessment, render_checklist)


class TaxonomyTests(unittest.TestCase):
    def test_taxonomy_scale_is_stable(self):
        self.assertEqual(len(dimensions()), 12)
        self.assertEqual(len(company_types()), 14)
        tax = load_data("company_risk_taxonomy.json")
        self.assertEqual(len(tax["vetoes"]), 7)
        self.assertEqual([g["id"] for g in tax["grades"]], ["A", "B", "C", "D", "E"])

    def test_checklist_contains_actions_links_and_red_lines(self):
        data = checklist("private", "示例公司")
        self.assertEqual(data["type_name"], "私营企业")
        self.assertGreaterEqual(len(data["base_checks"]), 8)
        self.assertTrue(data["extra_checks"])
        self.assertTrue(data["must_ask"])
        self.assertTrue(data["source_links"])
        self.assertEqual(len(data["red_lines"]), 7)
        self.assertIn("未检出", data["note"])
        rendered = render_checklist(data)
        self.assertIn("示例公司", rendered)
        self.assertIn("红线", rendered)
        self.assertIn("数据缺口", rendered)

    def test_unknown_type_still_gets_generic_checklist(self):
        data = checklist("", "")
        self.assertTrue(data["base_checks"])
        self.assertTrue(data["must_ask"])


class AssessmentTests(unittest.TestCase):
    def test_no_evidence_is_u_not_clean(self):
        data = assess({"company": "示例公司"})
        self.assertEqual(data["grade"], "U")
        self.assertEqual(data["data_quality"], 0)
        self.assertTrue(data["grade_cap_note"])
        self.assertIn("未提供来源清单", " ".join(data["source_gaps"]))
        self.assertIn("未检出", data["disclaimer"])
        self.assertIn("安全", data["disclaimer"])

    def test_positive_evidence_can_reach_a(self):
        data = assess({
            "company": "示例公司", "company_type": "private",
            "facts": {"work_schedule": "双休"},
            "notes": "五险一金 按时发工资 官网招聘 不加班 管理规范 晋升透明 "
                     "职责清晰 行业增长 合同一式两份 业务增长",
        })
        self.assertEqual(data["grade"], "A")
        self.assertEqual(data["score"], 0)
        self.assertGreaterEqual(data["data_quality"], 50)
        self.assertFalse(data["findings"])

    def test_finding_with_low_coverage_stays_u_but_keeps_finding(self):
        data = assess({"company": "示例公司",
                       "facts": {"social_insurance_count": 0, "claimed_employees": 100}})
        self.assertEqual(data["grade"], "U")
        self.assertIn("social_insurance_missing", {f["id"] for f in data["findings"]})
        self.assertIn("数据覆盖仅", data["grade_cap_note"])

    def test_veto_forces_e(self):
        data = assess({"company": "示例公司", "signals": ["fee_any"]})
        self.assertEqual(data["grade"], "E")
        self.assertEqual(data["score"], 100)
        self.assertTrue(data["veto_hits"])
        self.assertIn("一票否决", render_assessment(data))

    def test_dishonest_fact_forces_e(self):
        data = assess({"company": "示例公司", "facts": {"dishonest": True}})
        self.assertEqual(data["grade"], "E")
        self.assertEqual(data["veto_hits"][0]["id"], "dishonest")

    def test_negated_absence_is_not_a_finding(self):
        data = assess({"company": "示例公司",
                       "notes": "未检出重大司法与行政处罚，未发现失信记录"})
        ids = {f["id"] for f in data["findings"]}
        self.assertNotIn("administrative_penalty", ids)
        self.assertNotIn("dishonest", ids)
        self.assertEqual(data["grade"], "U")
        self.assertTrue(_negated("未检出重大司法与行政处罚", "行政处罚"))
        self.assertFalse(_negated("存在行政处罚", "行政处罚"))

    def test_blocked_source_is_reported_and_not_clean(self):
        data = assess({"company": "示例公司",
                       "sources": [{"name": "gsxt", "result": "blocked"}]})
        self.assertEqual(data["grade"], "U")
        self.assertIn("gsxt：blocked", data["source_gaps"])
        entity = next(d for d in data["dimensions"] if d["id"] == "entity")
        self.assertFalse(entity["known"])
        self.assertIn("已查来源", entity["unknown_reason"])

    def test_branch_entity_and_work_schedule_signals(self):
        data = assess({"company": "示例公司",
                       "facts": {"business_status": "吊销", "work_schedule": "996"}})
        ids = {f["id"] for f in data["findings"]}
        self.assertIn("entity_abnormal", ids)
        self.assertIn("996", ids)
        self.assertTrue(data["interview_questions"])

    def test_render_includes_dimension_table_and_disclaimer(self):
        data = assess({"company": "示例公司", "signals": ["996"]})
        rendered = render_assessment(data)
        self.assertIn("维度结果", rendered)
        self.assertIn("文化与工时", rendered)
        self.assertIn("未检出", rendered)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# No logging. These tests protect the "unknown ≠ safe" contract: U for thin
# evidence, E for vetoes, and negated phrases must not become findings.
