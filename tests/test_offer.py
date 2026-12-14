# -*- coding: utf-8 -*-
"""Offer comparison: total compensation, missing data and ranking."""
from __future__ import annotations

import unittest

import _layout

from jobhunter.offer import compare, normalize_offer, render


def _offer(company="A", **kwargs):
    data = {"company": company, "title": "产品经理", "location": "上海",
            "base_monthly": 30000, "months": 14, "bonus_months": 2,
            "sign_on": 50000, "allowance_annual": 12000, "equity_annual": 0,
            "ratings": {"growth": 4, "team": 3, "stability": 4, "workload": 3,
                        "risk": 4, "commute": 4}}
    data.update(kwargs)
    return data


class TestNormalise(unittest.TestCase):
    def test_total_compensation(self):
        item = normalize_offer(_offer())
        self.assertEqual(item["base_annual"], 420000)
        self.assertEqual(item["bonus_annual"], 60000)
        self.assertEqual(item["total_ongoing"], 492000)
        self.assertEqual(item["total_first_year"], 542000)
        self.assertEqual(item["cash_annual"], 542000)
        self.assertEqual(item["cash_ratio"], 1.0)

    def test_missing_salary_stays_missing(self):
        item = normalize_offer({"company": "B"})
        self.assertIsNone(item["total_ongoing"])
        self.assertIsNone(item["total_first_year"])
        self.assertIn("月薪/年薪", item["missing"])
        self.assertEqual(item["weight_coverage"] if "weight_coverage" in item else 0, 0)

    def test_salary_text_uses_midpoint_and_flags_estimate(self):
        item = normalize_offer({"company": "C", "salary_text": "25-35K"})
        self.assertEqual(item["monthly"], 30000)
        self.assertTrue(item["monthly_estimated"])
        self.assertEqual(item["months"], 12)
        result = compare([{"company": "C", "salary_text": "25-35K"}])
        self.assertTrue(any("中位数" in flag for flag in result["offers"][0]["flags"]))

    def test_partial_components(self):
        item = normalize_offer({"company": "D", "base_monthly": 20000,
                                "months": 12, "bonus_months": 0})
        self.assertEqual(item["total_ongoing"], 240000)
        self.assertEqual(item["equity_annual"], None)
        self.assertIn("股权/期权", item["missing"])


class TestCompare(unittest.TestCase):
    def test_ranking_prefers_higher_total(self):
        result = compare([_offer("A"), _offer("B", base_monthly=40000)])
        self.assertEqual(result["ranking"][0]["company"], "B")
        self.assertEqual(result["offers"][0]["rank"], 1)
        self.assertEqual(len(result["ranking"]), 2)

    def test_cash_ratio_and_flags(self):
        result = compare([_offer("A", equity_annual=300000, bonus_months=0)])
        item = result["offers"][0]
        self.assertLess(item["cash_ratio"], 0.7)
        self.assertTrue(any("现金占比" in flag for flag in item["flags"]))
        self.assertTrue(any("股权" in flag for flag in item["flags"]))

    def test_weights_override_changes_order(self):
        offers = [_offer("A", ratings={"growth": 5, "team": 5, "stability": 5,
                                       "workload": 5, "risk": 5, "commute": 5}),
                  _offer("B", base_monthly=60000,
                         ratings={"growth": 1, "team": 1, "stability": 1,
                                  "workload": 1, "risk": 1, "commute": 1})]
        by_total = compare(offers, weights={"total": 100, "cash": 0, "growth": 0,
                                            "team": 0, "stability": 0, "commute": 0,
                                            "workload": 0, "risk": 0})
        self.assertEqual(by_total["offers"][0]["company"], "B")
        by_soft = compare(offers, weights={"total": 0, "cash": 0, "growth": 40,
                                           "team": 30, "stability": 30})
        self.assertEqual(by_soft["offers"][0]["company"], "A")

    def test_profile_expectation_flag(self):
        profile = _layout.demo_profile("experienced")
        result = compare([_offer("A", base_monthly=5000)], profile)
        self.assertTrue(any("低于期望" in flag for flag in result["offers"][0]["flags"]))

    def test_empty_and_invalid(self):
        with self.assertRaises(ValueError):
            compare([])
        with self.assertRaises(ValueError):
            compare([_offer() for _ in range(13)])

    def test_markdown_and_notice(self):
        result = compare([_offer("A")])
        self.assertIn("## Offer 对比", result["markdown"])
        self.assertIn("覆盖率", result["markdown"])
        self.assertIn("不提供市场薪资行情", result["disclaimer"])
        self.assertEqual(render(result), result["markdown"])

    def test_note_does_not_leak_into_numbers(self):
        result = compare([_offer("A", notes="口头承诺 16 薪")])
        self.assertEqual(result["offers"][0]["months"], 14)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# No logging: offer data is sensitive. Tests pin the "missing stays missing" rule
# and verify that weights are renormalised, because a silently zero-filled amount
# would rank an unknown offer last and look like evidence.

