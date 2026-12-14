# -*- coding: utf-8 -*-
"""Search planning: platform selection, query construction and rendering."""
from __future__ import annotations

import copy
import unittest

import _layout  # noqa: F401  (bootstrap)

from jobhunter.profile import sample_profile
from jobhunter.search import (all_platforms, build_search_plan, channel_checklist,
                              platforms_for, render_search_plan)


class TestPlatforms(unittest.TestCase):
    def test_catalog_size_and_scopes(self):
        platforms = all_platforms()
        self.assertEqual(len(platforms), 46)
        self.assertEqual(len(platforms_for("experienced")), 28)
        self.assertEqual(len(platforms_for("campus")), 18)
        self.assertEqual(len(platforms_for("intern")), 7)
        self.assertEqual(len(platforms_for("public_sector")), 6)

    def test_category_filter(self):
        rows = platforms_for("experienced", category="国企央企")
        self.assertTrue(rows)
        self.assertTrue(all(x["category"] == "国企央企" for x in rows))

    def test_public_sector_platforms(self):
        ids = {x["id"] for x in platforms_for("public_sector")}
        self.assertIn("scs", ids)
        self.assertIn("mohrss", ids)


class TestSearchPlan(unittest.TestCase):
    def setUp(self):
        self.profile = sample_profile("experienced")

    def test_experienced_plan(self):
        plan = build_search_plan(self.profile)
        self.assertEqual(plan["job_type"], "experienced")
        self.assertEqual(plan["job_type_label"], "社会招聘")
        self.assertEqual(plan["titles"], ["产品经理", "数据分析师"])
        self.assertEqual(plan["cities"], ["上海", "杭州"])
        self.assertTrue(plan["queries"])
        self.assertEqual(plan["warnings"], [])
        self.assertEqual(len(plan["platforms"]), 28)
        self.assertTrue(any("不虚构" in x for x in plan["protocol"]))

    def test_platform_url_is_quoted(self):
        plan = build_search_plan(self.profile)
        boss = next(x for x in plan["platforms"] if x["id"] == "boss")
        self.assertIn("%E4%BA%A7%E5%93%81%E7%BB%8F%E7%90%86", boss["url"])
        self.assertNotIn("产品经理", boss["url"])

    def test_dealbreakers_become_negative_terms(self):
        profile = copy.deepcopy(self.profile)
        profile["constraints"]["dealbreakers"] = ["长期 996", "不接受外包", "拒绝派遣"]
        plan = build_search_plan(profile)
        joined = " ".join(q["query"] for q in plan["queries"])
        self.assertIn('-"996"', joined)
        self.assertIn("-外包", joined)
        self.assertIn("-派遣", joined)

    def test_max_queries_caps_but_reports_total(self):
        plan = build_search_plan(self.profile, max_queries=5)
        self.assertEqual(len(plan["queries"]), 5)
        self.assertGreater(plan["total_queries"], 5)

    def test_missing_targets_warn(self):
        profile = copy.deepcopy(self.profile)
        profile["job_search"]["target_titles"] = []
        profile["job_search"]["locations"] = []
        profile["basic"]["city"] = ""
        plan = build_search_plan(profile)
        self.assertEqual(plan["titles"], ["目标岗位"])
        joined = " ".join(plan["warnings"])
        self.assertIn("目标城市", joined)
        self.assertIn("目标岗位", joined)

    def test_campus_plan_has_campus_channels(self):
        plan = build_search_plan(self.profile, job_type="campus")
        queries = [q["query"] for q in plan["queries"]]
        self.assertTrue(any("site:yingjiesheng.com" in q for q in queries))
        self.assertTrue(any("site:shixiseng.com" in q for q in queries))
        self.assertTrue(any("site:nowcoder.com" in q for q in queries))
        self.assertTrue(any("site:edu.cn" in q for q in queries))
        self.assertTrue(any("校园招聘 国企" in q for q in queries))

    def test_public_sector_plan_uses_official_queries(self):
        plan = build_search_plan(self.profile, job_type="public_sector")
        purposes = [q["purpose"] for q in plan["queries"]]
        self.assertNotIn("综合搜索：确认岗位是否存在", purposes)
        for needed in ("国考/省考公告", "事业单位公开招聘", "军队文职", "基层项目"):
            self.assertIn(needed, purposes)
        self.assertEqual(len(plan["platforms"]), 6)

    def test_intern_plan(self):
        plan = build_search_plan(self.profile, job_type="intern")
        self.assertEqual(plan["job_type"], "intern")
        self.assertEqual(len(plan["platforms"]), 7)
        self.assertTrue(any("实习僧" in q["purpose"] for q in plan["queries"]))

    def test_company_type_queries(self):
        plan = build_search_plan(self.profile)
        purposes = [q["purpose"] for q in plan["queries"]]
        self.assertIn("外企专项", purposes)
        profile = copy.deepcopy(self.profile)
        profile["job_search"]["company_types"] = ["state_owned"]
        plan = build_search_plan(profile)
        self.assertIn("国企专项", [q["purpose"] for q in plan["queries"]])

    def test_queries_are_unique(self):
        plan = build_search_plan(self.profile)
        queries = [q["query"] for q in plan["queries"]]
        self.assertEqual(len(queries), len(set(queries)))


class TestRenderAndChecklist(unittest.TestCase):
    def test_render_plan(self):
        plan = build_search_plan(sample_profile("experienced"))
        text = render_search_plan(plan)
        self.assertIn("## 检索计划（社会招聘）", text)
        self.assertIn("### 检索式", text)
        self.assertIn("### 平台入口", text)
        self.assertIn("### 执行纪律", text)
        self.assertIn("BOSS直聘", text)
        self.assertIn("site:zhipin.com", text)

    def test_channel_checklists(self):
        common = channel_checklist()
        self.assertEqual(len(common), 8)
        self.assertIn("官方渠道优先", common[0])
        campus = channel_checklist("campus")
        self.assertTrue(any("三方协议" in x for x in campus))
        public = channel_checklist("public_sector")
        self.assertTrue(any("政审" in x for x in public))
        social = channel_checklist("experienced")
        self.assertTrue(any("LinkedIn" in x for x in social))


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# Tests pin the search contract: links come from a curated catalog and are URL
# quoted, dealbreakers become negative search terms, and missing targets produce
# explicit warnings instead of invented queries. No logging in tests.
