# -*- coding: utf-8 -*-
"""Interview coaching: family selection, question packs, STAR, salary, follow-ups."""
from __future__ import annotations

import copy
import unittest

import _layout  # noqa: F401  (bootstrap)

from jobhunter.interview import (bank, debrief, follow_up_text, pick_family, render_pack,
                                 salary_plan, select_questions, star_skeleton)
from jobhunter.profile import sample_profile


class TestBankAndFamily(unittest.TestCase):
    def setUp(self):
        self.profile = sample_profile("experienced")
        self.jobs = _layout.demo_jobs()

    def test_bank_sizes(self):
        data = bank()
        self.assertEqual(len(data["questions"]), 61)
        self.assertEqual(len(data["rounds"]), 11)
        self.assertEqual(len(data["salary_scripts"]), 9)
        self.assertEqual(len(data["followups"]), 6)
        self.assertEqual(len(data["ask_company"]), 7)
        for question in data["questions"]:
            self.assertTrue(question["question"])
            self.assertTrue(question["intent"])
            self.assertTrue(question["answer_hint"])

    def test_family_follows_actual_job_title(self):
        expected = ["product", "data", "marketing", "public_sector"]
        for job, family in zip(self.jobs, expected):
            self.assertEqual(pick_family(self.profile, job)[0], family, job.title)

    def test_profile_targets_used_when_job_absent(self):
        self.assertEqual(pick_family(self.profile)[0], "product")

    def test_public_sector_short_circuit(self):
        family, info, reason = pick_family(self.profile, self.jobs[3])
        self.assertEqual(family, "public_sector")
        self.assertIn("体制内", reason)
        self.assertIn("结构化面试", info.get("interview_focus"))


class TestQuestionSelection(unittest.TestCase):
    def setUp(self):
        self.profile = sample_profile("experienced")
        self.jobs = _layout.demo_jobs()

    def test_default_pack_is_capped_and_keeps_closing(self):
        pack = select_questions(self.profile, self.jobs[0])
        self.assertEqual(len(pack["questions"]), 18)
        self.assertEqual(pack["questions"][0]["category"], "开场")
        self.assertEqual(pack["questions"][-1]["category"], "收尾")
        self.assertIn("questions_to_ask", [q["id"] for q in pack["questions"]])

    def test_stage_filter(self):
        pack = select_questions(self.profile, self.jobs[0], stage="HR面")
        self.assertEqual(pack["stage"], "hr")
        for question in pack["questions"]:
            self.assertTrue({"hr", "final"} & set(question["stages"]), question["id"])
        unknown = select_questions(self.profile, self.jobs[0], stage="不存在的轮次")
        self.assertEqual(unknown["stage"], "all")

    def test_limit_keeps_closing_questions(self):
        pack = select_questions(self.profile, self.jobs[0], limit=5)
        self.assertEqual(len(pack["questions"]), 5)
        self.assertEqual(pack["questions"][-1]["category"], "收尾")

    def test_public_sector_pack(self):
        pack = select_questions(self.profile, self.jobs[3])
        self.assertEqual(pack["family"], "public_sector")
        self.assertEqual(pack["job_type"], "public_sector")
        self.assertEqual(len(pack["questions"]), 6)
        self.assertTrue(all(q["id"].startswith("public_") for q in pack["questions"]))

    def test_english_questions_only_for_english_roles(self):
        domestic = select_questions(self.profile, self.jobs[0])
        self.assertFalse(domestic["english"])
        ids = [q["id"] for q in domestic["questions"]]
        self.assertNotIn("english_intro", ids)

        foreign = select_questions(self.profile, self.jobs[2])
        self.assertTrue(foreign["english"])
        ids = [q["id"] for q in foreign["questions"]]
        self.assertIn("english_intro", ids)
        self.assertIn("global_team", ids)


class TestStarAndSalary(unittest.TestCase):
    def setUp(self):
        self.profile = sample_profile("experienced")
        self.job = _layout.demo_posting()

    def test_star_skeleton_uses_profile_facts_only(self):
        star = star_skeleton(self.profile, self.job)
        self.assertEqual(star["source"], "experiences")
        self.assertIn("示例科技有限公司", star["title"])
        by_key = {b["key"]: b for b in star["bullets"]}
        self.assertFalse(by_key["situation"]["missing"])
        self.assertIn("B 端客户管理", by_key["task"]["text"])
        self.assertIn("示例数据", by_key["result"]["text"])
        self.assertTrue(by_key["reflection"]["missing"])

    def test_star_without_history_asks_for_input(self):
        profile = copy.deepcopy(self.profile)
        profile["experiences"] = []
        profile["projects"] = []
        profile["internships"] = []
        star = star_skeleton(profile)
        self.assertIn("尚无可用经历", star["title"])
        self.assertTrue(all(b["missing"] for b in star["bullets"]))
        self.assertTrue(star["coaching"])

    def test_salary_plan_from_profile_numbers(self):
        plan = salary_plan(self.profile, self.job)
        self.assertEqual(plan["expected_annual"], [252000, 350000])
        self.assertEqual(plan["walk_away"], 252000)
        self.assertEqual(plan["target"], 350000)
        self.assertEqual(plan["stretch"], 402500)
        self.assertEqual(plan["monthly"], [18000, 25000])
        self.assertEqual(plan["job_range"], [350000, 490000])
        self.assertEqual(plan["leverage"], [])
        self.assertEqual(len(plan["scripts"]), 9)
        for text in plan["scripts"].values():
            self.assertNotIn("{", text)
        self.assertIn("walk-away", " ".join(plan["principles"]))

    def test_low_expectation_flagged_against_job_range(self):
        profile = copy.deepcopy(self.profile)
        profile["job_search"]["salary_min"] = 6000
        profile["job_search"]["salary_max"] = 8000
        plan = salary_plan(profile, self.job)
        self.assertTrue(any("报价可能偏低" in x for x in plan["leverage"]))

    def test_offer_gap_and_missing_expectation(self):
        plan = salary_plan(self.profile, self.job, offer={"annual": 300000})
        self.assertIn("+48000", " ".join(plan["leverage"]))
        empty = copy.deepcopy(self.profile)
        empty["job_search"]["salary_min"] = 0
        empty["job_search"]["salary_max"] = 0
        self.assertIn("未填写期望薪资", salary_plan(empty).get("warning", ""))


class TestFollowUpAndDebrief(unittest.TestCase):
    def test_follow_up_template_fills_context(self):
        text = follow_up_text("thank_you", {"name": "林晓", "company": "示例云",
                                           "job": "产品经理"})
        self.assertIn("林晓", text)
        self.assertIn("示例云", text)
        self.assertIn("[面试官]", text)

    def test_unknown_follow_up_template_raises(self):
        with self.assertRaises(ValueError):
            follow_up_text("no_such_template")

    def test_debrief_maps_notes_to_risks(self):
        result = debrief("面试有点紧张，薪资没谈，公司有加班，说是等通知")
        joined = " ".join(result["risks"])
        self.assertIn("表达状态", joined)
        self.assertIn("薪资", joined)
        self.assertIn("工作强度", joined)
        self.assertIn("时间表", joined)
        self.assertEqual(len(result["actions"]), 8)

    def test_debrief_without_signals_returns_checklist_advice(self):
        result = debrief("整体聊得比较正常")
        self.assertTrue(any("未从记录中识别" in x for x in result["risks"]))


class TestRenderPack(unittest.TestCase):
    def test_pack_markdown_and_disclaimer(self):
        profile = sample_profile("experienced")
        job = _layout.demo_jobs()[2]
        pack = select_questions(profile, job)
        text = render_pack(pack, profile, job)
        self.assertIn("## 面试准备包", text)
        self.assertIn("### 反问清单", text)
        self.assertIn("STAR 素材", text)
        self.assertIn("_Please introduce yourself in English._", text)
        self.assertIn("不代写事实", text)
        self.assertIn("示例 CRM 重构", text)

    def test_pack_without_profile_skips_star(self):
        pack = select_questions(sample_profile("experienced"), _layout.demo_posting())
        text = render_pack(pack)
        self.assertNotIn("STAR 素材", text)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# Tests pin two coaching invariants: the interview family follows the job being
# interviewed for (not the candidate's target titles), and salary scripts only
# interpolate numbers from the user's own profile. No logging in tests.
