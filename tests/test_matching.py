# -*- coding: utf-8 -*-
"""Explainable matching tests: ordering, blockers, dealbreakers and components."""
from __future__ import annotations

import copy
import unittest

from _layout import demo_jobs, demo_profile
from jobhunter.jd import parse_job
from jobhunter.matching import (_dealbreaker_hits, match, rank, similarity,
                                WEIGHTS)
from jobhunter.models import JobPosting


class RankingTests(unittest.TestCase):
    def test_demo_ranking_is_sorted_and_explainable(self):
        results = rank(demo_profile(), demo_jobs())
        self.assertEqual(len(results), 6)
        self.assertEqual(results[0]["tier"], "优先投递")
        scores = [r["score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for result in results:
            self.assertTrue(0 <= result["score"] <= 100)
            self.assertTrue(0 <= result["confidence"] <= 100)
            self.assertEqual(set(result["components"]), set(WEIGHTS))
            self.assertEqual(sum(WEIGHTS.values()), 100)
            self.assertLessEqual(abs(sum(result["components"].values()) - result["score"]), 1)

    def test_incomplete_job_has_lower_confidence(self):
        full = match(demo_profile(), demo_jobs()[0])
        minimal = match(demo_profile(), parse_job("产品经理"))
        self.assertGreater(full["confidence"], minimal["confidence"])

    def test_hard_degree_blocker(self):
        job = parse_job("高级算法专家\n要求博士学历，10年以上经验\n北京\n薪资 60-80K")
        result = match(demo_profile(), job)
        self.assertEqual(result["tier"], "不建议")
        self.assertEqual(result["score"], 55)
        self.assertTrue(any("博士" in x for x in result["blockers"]))
        self.assertIn("存在硬伤", " ".join(result["recommendations"]))

    def test_red_flag_forces_no_go_even_with_high_score(self):
        data = copy.deepcopy(demo_jobs()[0].to_dict())
        data["red_flags"] = [{"id": "fee_any", "label": "要求候选人支付费用", "kind": "red_flag",
                              "keyword": "押金", "evidence": "押金"}]
        result = match(demo_profile(), JobPosting.from_dict(data))
        self.assertGreaterEqual(result["score"], 80)
        self.assertEqual(result["tier"], "不建议")
        self.assertTrue(any("招聘真实性红旗" in x for x in result["blockers"]))

    def test_match_assigns_missing_job_id(self):
        job = JobPosting(title="产品经理", company="示例公司")
        result = match(demo_profile(), job)
        self.assertTrue(job.id)
        self.assertEqual(result["job_id"], job.id)

    def test_similarity_is_bounded_and_directional_agnostic(self):
        self.assertAlmostEqual(similarity("产品经理", "高级产品经理"), 0.6)
        self.assertEqual(similarity("产品经理", "数据分析师"), 0.0)
        self.assertEqual(similarity("", "产品经理"), 0.0)


class DealbreakerTests(unittest.TestCase):
    def test_positive_benefits_are_not_dealbreakers(self):
        job = parse_job("产品经理\n上海\n20-30K\n五险一金、双休、不加班、无需出差")
        self.assertEqual(_dealbreaker_hits(demo_profile(), job), [])

    def test_violation_phrases_trigger_dealbreakers(self):
        job = parse_job("产品经理\n上海\n20-30K\n单休、不缴社保")
        hits = set(_dealbreaker_hits(demo_profile(), job))
        self.assertIn("双休", hits)
        self.assertIn("五险一金", hits)
        self.assertIn("不缴社保", hits)
        result = match(demo_profile(), job)
        self.assertEqual(result["tier"], "不建议")
        self.assertTrue(any("命中用户底线" in x for x in result["blockers"]))

    def test_negated_overtime_is_not_a_violation(self):
        job = parse_job("产品经理\n上海\n20-30K\n不强制加班，加班有调休")
        self.assertEqual(_dealbreaker_hits(demo_profile(), job), [])


class ComponentTests(unittest.TestCase):
    def test_location_penalty_and_relocation(self):
        job = parse_job("产品经理\n北京\n20-30K")
        result = match(demo_profile(), job)
        self.assertEqual(result["components"]["location"], 3)
        self.assertTrue(any("工作地点" in x for x in result["warnings"]))
        profile = demo_profile()
        profile["job_search"]["relocate_ok"] = True
        relaxed = match(profile, job)
        self.assertEqual(relaxed["components"]["location"], 8)
        self.assertFalse(any("工作地点" in x for x in relaxed["warnings"]))

    def test_low_salary_creates_gap(self):
        job = parse_job("产品经理\n上海\n5-8K\n任职要求：本科，3年以上经验")
        result = match(demo_profile(), job)
        self.assertEqual(result["components"]["salary"], 0)
        self.assertTrue(any("薪资上限" in x for x in result["gaps"]))

    def test_public_sector_job_gets_process_warning(self):
        job = parse_job("公务员\n北京\n薪资面议")
        result = match(demo_profile(), job)
        self.assertTrue(any("体制内" in x for x in result["warnings"]))

    def test_skill_gaps_are_reported_not_hidden(self):
        job = parse_job("产品经理\n上海\n20-30K\n任职要求：本科，3年以上经验，熟悉 Kubernetes 与 COBOL")
        result = match(demo_profile(), job)
        self.assertIn("Kubernetes", result["gaps"])
        self.assertNotIn("COBOL", result["gaps"])
        self.assertTrue(any("补强" in x for x in result["recommendations"]))
        self.assertTrue(any("COBOL" in x for x in result["recommendations"]))


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# No logging. Tests pin two safety behaviours: hard red flags always force "不建议"
# and benefit words in a JD are not treated as dealbreaker violations.
