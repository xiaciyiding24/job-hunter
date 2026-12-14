# -*- coding: utf-8 -*-
"""Unit tests for text normalisation, salary/date parsing and JSON IO."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _layout import SKILL_ROOT  # noqa: F401  (sets sys.path and JOB_HUNTER_HOME)
from jobhunter.util import (compact, load_json, norm_key, norm_text, parse_date,
                            parse_salary, salary_band, salary_overlap, save_json,
                            split_items, stable_id, unique, years_between)


class TextTests(unittest.TestCase):
    def test_norm_text_folds_width_case_and_spaces(self):
        self.assertEqual(norm_text("  ＡＢＣ１２３　Ｋ  "), "abc123 k")
        self.assertEqual(norm_text(None), "")
        self.assertEqual(norm_text("Hello\t\tWorld"), "hello world")

    def test_norm_key_keeps_only_letters_digits_cjk(self):
        self.assertEqual(norm_key("Python / SQL, 数据分析"), "pythonsql数据分析")
        self.assertEqual(norm_key("AI-Agent_v2"), "aiagentv2")

    def test_compact_collapses_whitespace(self):
        self.assertEqual(compact("  a \n b\t c  "), "a b c")
        self.assertEqual(compact(None), "")

    def test_unique_deduplicates_after_normalisation(self):
        self.assertEqual(unique(["SQL", "sql", " Python ", ""]), ["SQL", "Python"])

    def test_split_items_handles_cjk_and_ascii_separators(self):
        self.assertEqual(split_items("SQL、Python/Excel，Tableau;Jira"),
                         ["SQL", "Python", "Excel", "Tableau", "Jira"])
        self.assertEqual(split_items([" A ", "", None, "B"]), ["A", "B"])
        self.assertEqual(split_items(""), [])

    def test_stable_id_is_short_deterministic_and_input_sensitive(self):
        first = stable_id("示例公司", "产品经理", "jd")
        self.assertEqual(first, stable_id("示例公司", "产品经理", "jd"))
        self.assertEqual(len(first), 12)
        self.assertNotEqual(first, stable_id("示例公司", "数据分析师", "jd"))


class SalaryTests(unittest.TestCase):
    def test_monthly_range_with_extra_months(self):
        parsed = parse_salary("25-35K·14薪")
        self.assertEqual(parsed["kind"], "monthly")
        self.assertEqual((parsed["min_monthly"], parsed["max_monthly"]), (25000, 35000))
        self.assertEqual(parsed["months"], 14)
        self.assertEqual((parsed["annual_min"], parsed["annual_max"]), (350000, 490000))

    def test_annual_range_with_prefix(self):
        parsed = parse_salary("年薪 30-50 万")
        self.assertEqual(parsed["kind"], "annual")
        self.assertEqual((parsed["annual_min"], parsed["annual_max"]), (300000, 500000))
        self.assertEqual(parsed["min_monthly"], 25000)
        self.assertEqual(parsed["max_monthly"], 41667)

    def test_annual_range_with_suffix(self):
        parsed = parse_salary("20-40万/年")
        self.assertEqual((parsed["annual_min"], parsed["annual_max"]), (200000, 400000))

    def test_single_annual_value(self):
        parsed = parse_salary("年薪30万")
        self.assertEqual(parsed["kind"], "annual")
        self.assertEqual((parsed["annual_min"], parsed["annual_max"]), (300000, 300000))

    def test_negotiable_is_not_numeric(self):
        parsed = parse_salary("薪资面议")
        self.assertTrue(parsed["negotiable"])
        self.assertEqual(parsed["kind"], "negotiable")
        self.assertIsNone(parsed["min_monthly"])

    def test_daily_and_hourly_rates(self):
        daily = parse_salary("300-500 元/天")
        self.assertEqual(daily["kind"], "daily")
        self.assertEqual(daily["min_monthly"], 6525)
        hourly = parse_salary("50元/小时")
        self.assertEqual(hourly["kind"], "hourly")
        self.assertEqual(hourly["min_monthly"], 8700)

    def test_unknown_salary_stays_unknown(self):
        parsed = parse_salary("待遇从优")
        self.assertEqual(parsed["kind"], "unknown")
        self.assertIsNone(parsed["annual_min"])
        self.assertFalse(parsed["negotiable"])

    def test_salary_band_display(self):
        self.assertEqual(salary_band(parse_salary("25-35K·14薪")), "25-35K·14薪")
        self.assertEqual(salary_band(parse_salary("15K")), "15K")
        self.assertEqual(salary_band(parse_salary("面议")), "面议")
        self.assertEqual(salary_band({}), "未提供")

    def test_overlap_uses_annual_figures(self):
        job = parse_salary("25-35K·14薪")
        ratio, note = salary_overlap(252000, 350000, job)
        self.assertEqual(ratio, 1.0)
        self.assertIn("覆盖", note)
        low, _ = salary_overlap(500000, 600000, job)
        self.assertEqual(low, 0.3)
        partial, _ = salary_overlap(450000, 550000, job)
        self.assertEqual(partial, 0.6)
        missing, note = salary_overlap(200000, 300000, {})
        self.assertIsNone(missing)
        self.assertIn("未披露", note)
        empty, note = salary_overlap(0, 0, job)
        self.assertIsNone(empty)
        self.assertIn("未填写", note)


class DateTests(unittest.TestCase):
    def test_parse_date_variants(self):
        self.assertEqual(parse_date("2021年3月"), (2021, 3))
        self.assertEqual(parse_date("2021-03"), (2021, 3))
        self.assertEqual(parse_date("2021/3"), (2021, 3))
        self.assertEqual(parse_date("2021"), (2021, None))
        self.assertEqual(parse_date(2021), (2021, None))
        self.assertEqual(parse_date("至今"), (None, None))
        self.assertEqual(parse_date(""), (None, None))

    def test_years_between(self):
        self.assertEqual(years_between("2018-07", "2021-02"), 2.6)
        self.assertEqual(years_between("", "2021-02"), 0.0)


class JsonTests(unittest.TestCase):
    def test_round_trip_keeps_chinese_and_atomic_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "data.json"
            save_json(path, {"名称": "示例", "values": [1, 2]})
            raw = path.read_text(encoding="utf-8")
            self.assertIn("示例", raw)
            self.assertTrue(raw.endswith("\n"))
            self.assertEqual(load_json(path), {"名称": "示例", "values": [1, 2]})
            self.assertFalse(list(path.parent.glob("*.tmp")))
            self.assertEqual(load_json(Path(tmp) / "missing.json", {"x": 1}), {"x": 1})


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# Tests need no logging. Salary fixtures include the annual/monthly/daily/hourly
# branches because earlier unit conversion bugs silently multiplied salaries by 12.
