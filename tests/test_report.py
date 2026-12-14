# -*- coding: utf-8 -*-
"""Markdown reports: profile snapshot, shortlists, details, briefs and plans."""
from __future__ import annotations

import unittest

import _layout

from jobhunter.company import assess
from jobhunter.jd import load_jobs, parse_job
from jobhunter.matching import match, rank
from jobhunter.profile import years_experience
from jobhunter.report import (company_brief, delivery_checklist, full_briefing, job_detail,
                              job_table, profile_snapshot, weekly_plan)
from jobhunter.tracker import demo_board
from jobhunter.util import today_iso


class TestProfileSnapshot(unittest.TestCase):
    def setUp(self):
        self.profile = _layout.demo_profile("experienced")
        self.text = profile_snapshot(self.profile)

    def test_header_and_core_facts(self):
        self.assertIn("## 求职档案", self.text)
        self.assertIn("- 姓名：林晓", self.text)
        self.assertIn("产品经理、数据分析师", self.text)
        self.assertIn("上海、杭州", self.text)
        self.assertIn("%.1f 年" % years_experience(self.profile), self.text)
        self.assertIn("25-35万/年", self.text)
        self.assertIn("96%", self.text)
        self.assertIn("SQL", self.text)
        self.assertIn("档案是唯一事实来源", self.text)

    def test_missing_items_listed(self):
        text = profile_snapshot({"basic": {"name": "测试"}})
        self.assertIn("### 待补", text)
        self.assertIn("基本信息", text)
        self.assertIn("技能/证书", text)
        self.assertIn("### 阻断项", text)
        self.assertIn("至少需要一个有效联系方式", text)

    def test_validation_sections(self):
        text = profile_snapshot({"basic": {"name": "林晓", "email": "bad", "phone": "123"}})
        self.assertIn("### 阻断项", text)
        self.assertIn("邮箱格式不正确", text)
        self.assertIn("### 提醒", text)
        self.assertIn("手机号格式可疑", text)

    def test_no_warning_section_when_clean(self):
        self.assertNotIn("### 提醒", self.text)
        self.assertNotIn("### 阻断项", self.text)


class TestJobTable(unittest.TestCase):
    def setUp(self):
        self.profile = _layout.demo_profile("experienced")
        self.ranked = rank(self.profile, load_jobs(_layout.data_path("demo_jobs.json")))

    def test_rows_and_distribution(self):
        text = job_table(self.ranked)
        self.assertIn("## 岗位筛选结果", text)
        self.assertIn("| 档位 | 分数 | 置信度 |", text)
        self.assertIn("示例云科技（上海）有限公司", text)
        self.assertIn("高级产品经理（B 端）", text)
        scores = [r["score"] for r in self.ranked]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual([r["tier"] for r in self.ranked],
                         ["优先投递", "优先投递", "可以投递", "不建议", "不建议", "不建议"])
        self.assertIn("分布：优先投递 2；可以投递 1；不建议 3", text)
        self.assertIn("不替代你对公司、团队与岗位的判断", text)

    def test_limit_and_empty(self):
        self.assertEqual(len([l for l in job_table(self.ranked, limit=2).splitlines()
                              if l.startswith("| ") and "---" not in l]), 3)
        empty = job_table([])
        self.assertIn("暂无岗位", empty)

    def test_blockers_rendered(self):
        bad = parse_job("高级算法专家\n上海\n60-90K\n任职要求：博士，10年以上经验")
        text = job_table([match(self.profile, bad)])
        self.assertIn("学历硬性不满足", text)


class TestJobDetail(unittest.TestCase):
    def setUp(self):
        self.profile = _layout.demo_profile("experienced")

    def test_breakdown_and_gaps(self):
        job = parse_job("高级算法专家\n上海\n60-90K\n任职要求：博士，10年以上经验，熟悉 Python、机器学习")
        result = match(self.profile, job)
        text = job_detail(result, job)
        self.assertIn("##  · 高级算法专家", text)
        self.assertIn("**不建议**", text)
        self.assertIn("### 评分拆解", text)
        for label in ("技能", "经验", "学历", "地点", "薪资", "偏好", "语言证书", "方向"):
            self.assertIn("| %s |" % label, text)
        self.assertIn("### 硬伤（先澄清或放弃）", text)
        self.assertIn("学历硬性不满足：要求 博士", text)
        self.assertIn("### 差距", text)
        self.assertIn("机器学习", text)
        self.assertIn("### 判断依据", text)
        self.assertIn("### 建议", text)
        self.assertIn("### JD 风险信号", text)
        self.assertIn("未识别到公司名", text)

    def test_without_job_skips_jd_sections(self):
        job = parse_job("数据分析师\n上海\n20-30K\n任职要求：本科，3年以上经验，熟悉 SQL、Python")
        text = job_detail(match(self.profile, job))
        self.assertIn("### 评分拆解", text)
        self.assertNotIn("### JD 风险信号", text)
        self.assertNotIn("- 门槛：", text)


class TestCompanyBrief(unittest.TestCase):
    def test_low_coverage_unknown_grade(self):
        text = company_brief(assess({"company": "示例公司", "facts": {"work_schedule": "996"}}))
        self.assertIn("## 背调速览 · 示例公司", text)
        self.assertIn("**U**", text)
        self.assertIn("数据覆盖 8%", text)
        self.assertIn("[high] 996/007/大小周", text)
        self.assertIn("未知维度", text)
        self.assertIn("面试必问", text)
        self.assertIn("未检出", text)
        self.assertIn("不等于", text)

    def test_veto_grade_e(self):
        text = company_brief(assess({"company": "风险公司", "signals": ["fee_any"]}))
        self.assertIn("**E**", text)
        self.assertIn("一票否决", text)
        self.assertIn("要求候选人支付任何费用", text)

    def test_empty_input_survives(self):
        self.assertIn("未命名", company_brief({}))


class TestDeliveryChecklist(unittest.TestCase):
    def test_three_state_marks(self):
        profile = _layout.demo_profile("experienced")
        job = parse_job("产品经理\n上海\n25-35K\n任职要求：本科，5年以上经验，熟悉 SQL")
        text = delivery_checklist(profile, job, match(profile, job))
        self.assertIn("- [x] 档案信息已核对", text)
        self.assertIn("- [ ] 简历已按 JD 定制且无虚构", text)
        self.assertIn("`[!]` 表示需要人工确认", text)

    def test_invalid_profile_shows_bang(self):
        text = delivery_checklist({"basic": {"name": "林晓", "email": "bad"}})
        self.assertIn("- [!] 档案信息已核对", text)

    def test_blockers_warn_before_applying(self):
        profile = _layout.demo_profile("experienced")
        job = parse_job("高级算法专家\n上海\n60-90K\n任职要求：博士，10年以上经验")
        text = delivery_checklist(profile, job, match(profile, job))
        self.assertIn("当前存在硬伤，完成澄清前不要投递", text)
        self.assertIn("学历硬性不满足", text)


class TestWeeklyPlan(unittest.TestCase):
    def setUp(self):
        self.profile = _layout.demo_profile("experienced")
        self.ranked = rank(self.profile, load_jobs(_layout.data_path("demo_jobs.json")))

    def test_shortlist_order_and_gaps(self):
        text = weekly_plan(self.profile, self.ranked, limit=2)
        self.assertIn("## 本周行动建议", text)
        self.assertIn("### 本周投递优先级", text)
        self.assertIn("1. **示例云科技（上海）有限公司 · 高级产品经理（B 端）**", text)
        self.assertIn("2. **示例数据服务有限公司 · 数据分析师**", text)
        self.assertNotIn("示例省属事业单位", text)
        self.assertIn("### 固定节奏", text)

    def test_due_and_stale_from_board(self):
        text = weekly_plan(self.profile, self.ranked, demo_board())
        self.assertIn("### 跟进（已到期）", text)
        self.assertIn("高级产品经理", text)
        self.assertIn("### 沉默超 7 天，发一封礼貌跟进", text)
        self.assertIn("已投", text)

    def test_empty_shortlist_message(self):
        text = weekly_plan(self.profile, [], None)
        self.assertIn("当前没有可投递的岗位", text)
        self.assertIn("放宽城市或岗位关键词", text)
        self.assertNotIn("### 本周投递优先级", text)


class TestFullBriefing(unittest.TestCase):
    def test_sections_and_funnel(self):
        profile = _layout.demo_profile("experienced")
        ranked = rank(profile, load_jobs(_layout.data_path("demo_jobs.json")))
        text = full_briefing(profile, ranked, demo_board())
        self.assertTrue(text.startswith("# 求职作战简报"))
        self.assertIn("生成日期：%s" % today_iso(), text)
        self.assertIn("## 求职档案", text)
        self.assertIn("## 岗位筛选结果", text)
        self.assertIn("## 本周行动建议", text)
        self.assertIn("## 投递看板", text)
        self.assertIn("漏斗：投递 2 → 面试 1 → offer 0；响应率 50.0%", text)

    def test_profile_only(self):
        text = full_briefing(_layout.demo_profile("campus"))
        self.assertIn("## 求职档案", text)
        self.assertNotIn("## 岗位筛选结果", text)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. Report assertions target stable phrases and the fixed demo board rather
# than byte-for-byte output, so wording can improve without breaking the suite. Date
# checks use today_iso() for the same reason.
