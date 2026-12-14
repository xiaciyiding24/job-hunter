# -*- coding: utf-8 -*-
"""Data catalog integrity: structure, referential keys and demo fixtures."""
from __future__ import annotations

import unittest

import _layout

from jobhunter.company import assess, checklist
from jobhunter.forms import build_fill_plan
from jobhunter.interview import bank, pick_family, select_questions
from jobhunter.jd import load_jobs
from jobhunter.matching import rank
from jobhunter.search import all_platforms, platforms_for

DATA_FILES = ["skills_lexicon.json", "platforms.json", "company_risk_taxonomy.json",
              "cities.json", "ats_platforms.json", "interview_bank.json", "demo_jobs.json",
              "timelines.json", "offer_rubric.json"]
JOB_TYPES = {"campus", "experienced", "intern", "public_sector", "part_time", "freelance"}
# "product" is a deliberate family tag in the bank: those questions only suit
# product-family interviews and are filtered by family in interview.select_questions.
MODEL_JOB_TYPES = JOB_TYPES | {"product"}
STAGES = {"hr", "hiring_manager", "cross", "executive", "technical", "case", "group",
          "public_sector", "final", "pressure", "ai_video", "assessment"}


class TestFilesAndLexicon(unittest.TestCase):
    def test_all_files_parse(self):
        for name in DATA_FILES:
            data = _layout.load_data(name)
            self.assertTrue(data, name)
            if isinstance(data, dict):
                self.assertTrue(data.get("note") or data.get("skills"), name)

    def test_skills_and_families(self):
        lex = _layout.load_data("skills_lexicon.json")
        skills = lex["skills"]
        families = lex["role_families"]
        self.assertEqual(len(skills), 200)
        self.assertEqual(len(families), 34)
        self.assertIn("general", families)
        canonicals = [s["canonical"] for s in skills]
        self.assertEqual(len(canonicals), len(set(canonicals)))
        alias_owner = {}
        for skill in skills:
            self.assertTrue(skill["category"])
            self.assertTrue(skill["aliases"])
            self.assertTrue(set(skill["families"]) <= set(families),
                            skill["canonical"])
            for alias in [skill["canonical"]] + skill["aliases"]:
                key = alias.lower()
                self.assertEqual(alias_owner.get(key, skill["canonical"]), skill["canonical"],
                                 "别名冲突：%s" % alias)
                alias_owner[key] = skill["canonical"]
        for key, info in families.items():
            self.assertTrue(info["name"])
            self.assertTrue(info["core"])
            self.assertTrue(info["interview_focus"])
            self.assertTrue(info["resume_emphasis"])

    def test_role_family_selection_is_reachable(self):
        profile = _layout.demo_profile("experienced")
        family, info, reason = pick_family(profile, {"title": "数据分析师"})
        self.assertEqual(family, "data")
        self.assertTrue(info["core"])
        self.assertIn("数据", info["name"])
        self.assertIn("岗位名称命中", reason)


class TestPlatformsAndCities(unittest.TestCase):
    def test_platforms(self):
        items = all_platforms()
        self.assertEqual(len(items), 46)
        ids = [x["id"] for x in items]
        self.assertEqual(len(ids), len(set(ids)))
        scopes = set()
        for item in items:
            self.assertTrue(item["name"])
            self.assertTrue(item["best_for"])
            self.assertTrue(item["base"])
            if item["base"].startswith("http"):
                self.assertRegex(item["base"], r"^https?://")
            scopes.update(item["scope"])
            if item.get("search", "").startswith("http"):
                self.assertIn("{query}", item["search"])
        self.assertTrue(scopes <= {"social", "campus", "intern", "public_sector",
                                   "verification"})
        self.assertEqual(sum(1 for x in items if "verification" in x["scope"]), 7)
        self.assertEqual(len(platforms_for("experienced")), 28)
        self.assertEqual(len(platforms_for("campus")), 18)
        self.assertEqual(len(platforms_for("intern")), 7)
        self.assertEqual(len(platforms_for("public_sector")), 6)
        self.assertTrue(all(x["category"] == "招聘平台" for x in platforms_for("experienced", "招聘平台")))

    def test_cities(self):
        cities = _layout.load_data("cities.json")["cities"]
        self.assertEqual(len(cities), 160)
        self.assertEqual(len(set(cities)), 160)
        self.assertIn("上海", cities)
        self.assertIn("杭州", cities)
        self.assertFalse(any(not isinstance(x, str) or not x.strip() for x in cities))


class TestCompanyTaxonomy(unittest.TestCase):
    def setUp(self):
        self.tax = _layout.load_data("company_risk_taxonomy.json")

    def test_grades_and_dimensions(self):
        grades = self.tax["grades"]
        self.assertEqual([g["id"] for g in grades], ["A", "B", "C", "D", "E"])
        self.assertEqual([g["max"] for g in grades], sorted(g["max"] for g in grades))
        self.assertEqual(grades[-1]["max"], 100)
        dims = self.tax["dimensions"]
        self.assertEqual(len(dims), 12)
        ids = [d["id"] for d in dims]
        self.assertEqual(len(ids), len(set(ids)))
        for dim in dims:
            self.assertTrue(dim["name"])
            self.assertTrue(dim["question"])
            self.assertTrue(dim["signals"])
            for signal in dim["signals"]:
                self.assertIn(signal["severity"], self.tax["severity_factors"])
                self.assertTrue(signal["keywords"])

    def test_vetoes_and_company_types(self):
        signals = {s["id"] for d in self.tax["dimensions"] for s in d["signals"]}
        vetoes = self.tax["vetoes"]
        self.assertEqual(len(vetoes), 7)
        for veto in vetoes:
            self.assertIn(veto["id"], signals)
            self.assertTrue(veto["label"])
            self.assertTrue(veto["advice"])
        types = self.tax["company_types"]
        self.assertEqual(len(types), 14)
        for key, info in types.items():
            self.assertTrue(info["name"])
            self.assertTrue(info["extra_checks"])
            self.assertTrue(info["must_ask"])
            self.assertTrue(info["sources"])
        self.assertEqual(assess({"company": "甲", "signals": ["fee_any"]})["grade"], "E")
        data = checklist("private", "甲")
        self.assertTrue(data["base_checks"])
        self.assertIn("甲", data["company"])


class TestAtsCatalog(unittest.TestCase):
    def setUp(self):
        self.ats = _layout.load_data("ats_platforms.json")

    def test_fields(self):
        fields = self.ats["fields"]
        keys = [f["key"] for f in fields]
        self.assertEqual(len(fields), 46)
        self.assertEqual(len(keys), len(set(keys)))
        for field in fields:
            self.assertTrue(field["label"])
            self.assertIn(field["type"], {"text", "email", "tel", "date", "select",
                                          "radio", "checkbox", "textarea", "file",
                                          "number", "url"})
            self.assertTrue(field["aliases"])

    def test_sensitive_and_platforms(self):
        sensitive = self.ats["sensitive_keys"]
        self.assertEqual(len(sensitive), 15)
        self.assertEqual(len(set(sensitive)), 15)
        for key in ("id_number", "political_status", "marital_status", "health"):
            self.assertIn(key, sensitive)
        platforms = self.ats["platforms"]
        self.assertEqual(len(platforms), 18)
        for info in platforms.values():
            self.assertTrue(info["name"])
            self.assertTrue(info["scope"])
            self.assertTrue(info["notes"])
            self.assertTrue(info["quirks"])
        policy = " ".join(self.ats["submission_policy"])
        self.assertIn("最终", policy)
        self.assertIn("验证码", policy)
        profile = _layout.demo_profile("experienced")
        plan = build_fill_plan(profile, [{"label": "身份证号", "name": "id_number",
                                          "type": "text"}])
        item = next(x for x in plan["fields"] if x["key"] == "id_number")
        self.assertTrue(item["sensitive"])
        self.assertEqual(item["value"], "")


class TestInterviewBank(unittest.TestCase):
    def setUp(self):
        self.bank = _layout.load_data("interview_bank.json")

    def test_questions(self):
        questions = self.bank["questions"]
        self.assertEqual(len(questions), 61)
        ids = [q["id"] for q in questions]
        self.assertEqual(len(ids), len(set(ids)))
        for q in questions:
            self.assertTrue(q["question"])
            self.assertTrue(q["intent"])
            self.assertTrue(q["answer_hint"])
            self.assertTrue(set(q["stages"]) <= STAGES, q["id"])
            self.assertTrue(set(q["job_types"]) <= MODEL_JOB_TYPES, q["id"])
        self.assertEqual(len(self.bank["rounds"]), 11)
        self.assertEqual(len(self.bank["ask_company"]), 7)
        self.assertTrue(all(x["questions"] for x in self.bank["ask_company"]))

    def test_scripts_and_followups(self):
        scripts = self.bank["salary_scripts"]
        self.assertEqual(len(scripts), 9)
        for text in scripts.values():
            for token in ("{min}", "{max}", "{months}", "{target}"):
                text = text.replace(token, "")
            self.assertNotIn("{", text)
        followups = self.bank["followups"]
        self.assertEqual(len(followups), 6)
        self.assertIn("{name}", followups["thank_you"])
        self.assertIn("{company}", followups["thank_you"])
        self.assertEqual(len(self.bank["debrief"]), 6)
        self.assertEqual(bank()["questions"][0]["id"], "self_intro")


class TestDemoJobs(unittest.TestCase):
    def test_demo_jobs_flow(self):
        raw = _layout.load_data("demo_jobs.json")
        self.assertEqual(len(raw), 6)
        for item in raw:
            self.assertEqual(set(item) >= {"company", "location", "salary_text",
                                           "company_type", "raw_text", "url"}, True)
            self.assertTrue(item["url"].startswith("https://"))
        jobs = load_jobs(_layout.data_path("demo_jobs.json"))
        self.assertEqual(len(jobs), 6)
        results = rank(_layout.demo_profile("experienced"), jobs)
        self.assertEqual(results[0]["score"], 90)
        self.assertEqual(results[0]["tier"], "优先投递")
        self.assertEqual(results[-1]["tier"], "不建议")
        pack = select_questions(_layout.demo_profile("experienced"), jobs[0].to_dict())
        self.assertEqual(pack["job_type"], "experienced")
        self.assertTrue(pack["questions"])


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. These tests pin data shape and referential integrity instead of exact
# strings, so content edits are allowed while alias collisions, invalid scopes or
# broken cross-references fail loudly. Counts mirror scripts/selfcheck.py on purpose.
