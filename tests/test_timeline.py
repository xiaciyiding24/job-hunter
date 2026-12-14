# -*- coding: utf-8 -*-
"""Dated job-search timelines: phases, windows, deadlines and caveats."""
from __future__ import annotations

import unittest

from jobhunter.timeline import plan, render, types


class TestTimeline(unittest.TestCase):
    def test_six_types(self):
        self.assertEqual(len(types()), 6)
        for key in ("campus", "experienced", "intern", "public_sector",
                    "part_time", "freelance"):
            self.assertIn(key, types())

    def test_dates_are_computed_from_start(self):
        result = plan("campus", "2026-12-01", 16)
        self.assertEqual(result["start"], "2026-12-01")
        self.assertEqual(result["end"], "2027-03-23")
        self.assertEqual(result["phases"][0]["start"], "2026-12-01")
        self.assertEqual(result["phases"][0]["end"], "2026-12-10")
        self.assertTrue(all("start" in p and "end" in p for p in result["phases"]))
        short = plan("campus", "2026-12-01", 8)
        self.assertTrue(any(not p["in_window"] for p in short["phases"]))
        self.assertTrue(any("超出" in w for w in short["warnings"]))

    def test_deadline_compression_warning(self):
        result = plan("public_sector", "2026-12-01", 24, "2027-01-15")
        self.assertTrue(any("并行" in w or "压缩" in w for w in result["warnings"]))
        result = plan("campus", "2026-12-01", 16, "2027-06-30")
        self.assertTrue(any("时间充足" in w for w in result["warnings"]))

    def test_calendar_months_are_relative(self):
        result = plan("campus", "2026-12-01", 16)
        months = [item["month"] for item in result["calendar"]]
        self.assertEqual(months[0], "2026-12")
        self.assertIn("2027-03", months)
        self.assertTrue(all(item["distance_months"] <= 6 for item in result["calendar"]))

    def test_unknown_type_and_bad_input(self):
        with self.assertRaises(ValueError):
            plan("unknown")
        with self.assertRaises(ValueError):
            plan("campus", "2026/12/01")
        with self.assertRaises(ValueError):
            plan("campus", "2026-12-01", -1)
        with self.assertRaises(ValueError):
            plan("campus", "2026-12-01", 200)
        with self.assertRaises(ValueError):
            plan("campus", "2026-12-01", 16, "2026-01-01")

    def test_render_contains_checkboxes_and_notice(self):
        result = plan("intern", "2026-12-01", 8)
        text = render(result)
        self.assertIn("## 求职时间线", text)
        self.assertIn("- [ ]", text)
        self.assertIn("官方公告", text)
        self.assertEqual(text, result["markdown"])

    def test_default_weeks(self):
        self.assertEqual(plan("experienced", "2026-12-01")["weeks"], 12)
        self.assertEqual(plan("campus", "2026-12-01")["weeks"], 16)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# No logging and no network. Fixed start dates keep assertions deterministic while
# still proving that phase dates are derived from the user's start date rather than
# hard-coded calendar values.

