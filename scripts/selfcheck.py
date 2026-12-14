# -*- coding: utf-8 -*-
"""Offline self-check: versions, data scale, demo flow and MCP surface.

Run from anywhere:
    python scripts/selfcheck.py
    python scripts/selfcheck.py --json

Exit code 0 only when every check passes. No network access, no writes outside
a temporary directory.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from jobhunter import __version__  # noqa: E402
from jobhunter.calendar import build_calendar  # noqa: E402
from jobhunter.company import assess, checklist  # noqa: E402
from jobhunter.forms import (build_fill_plan, consent_list, render_plan,  # noqa: E402
                             verify_report)
from jobhunter.interview import (render_pack, salary_plan,  # noqa: E402
                                 select_questions, star_skeleton)
from jobhunter.jd import load_jobs, parse_job  # noqa: E402
from jobhunter.matching import rank  # noqa: E402
from jobhunter.mcp_server import TOOLS  # noqa: E402
from jobhunter.offer import compare as offer_compare  # noqa: E402
from jobhunter.profile import (completeness, sample_profile,  # noqa: E402
                               validate_profile)
from jobhunter.timeline import plan as timeline_plan  # noqa: E402
from jobhunter.report import full_briefing  # noqa: E402
from jobhunter.resume import ats_check, build_resume, render_markdown  # noqa: E402
from jobhunter.tracker import (add_application, empty_board, stats,  # noqa: E402
                               update_status)
from jobhunter.util import data_dir, load_json  # noqa: E402

EXPECTED = {
    "skills": 200,
    "role_families": 34,
    "platforms": 46,
    "cities": 160,
    "dimensions": 12,
    "company_types": 14,
    "vetoes": 7,
    "ats_fields": 46,
    "ats_sensitive": 15,
    "ats_platforms": 18,
    "interview_questions": 61,
    "interview_rounds": 11,
    "demo_jobs": 6,
    "timeline_types": 6,
    "offer_dimensions": 8,
    "mcp_tools": 23,
}

DATA_FILES = [
    "skills_lexicon.json", "platforms.json", "company_risk_taxonomy.json",
    "cities.json", "ats_platforms.json", "interview_bank.json", "demo_jobs.json",
    "timelines.json", "offer_rubric.json",
]


def _frontmatter_version(path):
    text = path.read_text(encoding="utf-8")
    match = re.search(r"^version:\s*([0-9.]+)\s*$", text, re.M)
    return match.group(1) if match else ""


def _check_versions(checks):
    meta = load_json(ROOT / "_meta.json", {}) or {}
    if meta.get("version") != __version__:
        raise AssertionError("_meta.json 版本 %s != 引擎 %s" % (meta.get("version"), __version__))
    checks.append("_meta.json 版本链：%s" % __version__)

    skill_version = _frontmatter_version(ROOT / "SKILL.md")
    if skill_version != __version__:
        raise AssertionError("SKILL.md 版本 %s != 引擎 %s" % (skill_version, __version__))
    checks.append("SKILL.md 版本链：%s" % skill_version)

    package_root = ROOT.parents[1]
    manifest_path = package_root / ".codebuddy-plugin" / "plugin.json"
    if manifest_path.is_file():
        manifest = load_json(manifest_path, {}) or {}
        if manifest.get("version") != __version__:
            raise AssertionError("plugin.json 版本 %s != 引擎 %s" % (manifest.get("version"), __version__))
        checks.append("plugin.json 版本链：%s" % __version__)


def _check_data(checks):
    counts = {}
    for name in DATA_FILES:
        path = data_dir() / name
        if not path.is_file():
            raise AssertionError("缺少数据文件：%s" % name)
        try:
            data = load_json(path, None)
        except Exception as exc:
            raise AssertionError("数据文件不是合法 JSON：%s（%s）" % (name, exc))
        if data is None:
            raise AssertionError("数据文件为空：%s" % name)
    lexicon = load_json(data_dir() / "skills_lexicon.json", {})
    counts["skills"] = len(lexicon.get("skills") or [])
    counts["role_families"] = len(lexicon.get("role_families") or {})
    platforms = load_json(data_dir() / "platforms.json", {})
    counts["platforms"] = len(platforms.get("platforms") or [])
    cities = load_json(data_dir() / "cities.json", {})
    counts["cities"] = len(cities.get("cities") or [])
    tax = load_json(data_dir() / "company_risk_taxonomy.json", {})
    counts["dimensions"] = len(tax.get("dimensions") or [])
    counts["company_types"] = len(tax.get("company_types") or {})
    counts["vetoes"] = len(tax.get("vetoes") or [])
    ats = load_json(data_dir() / "ats_platforms.json", {})
    counts["ats_fields"] = len(ats.get("fields") or [])
    counts["ats_sensitive"] = len(ats.get("sensitive_keys") or [])
    counts["ats_platforms"] = len(ats.get("platforms") or {})
    bank = load_json(data_dir() / "interview_bank.json", {})
    counts["interview_questions"] = len(bank.get("questions") or [])
    counts["interview_rounds"] = len(bank.get("rounds") or {})
    demo = load_json(data_dir() / "demo_jobs.json", [])
    counts["demo_jobs"] = len(demo) if isinstance(demo, list) else len(demo.get("jobs") or [])
    timeline = load_json(data_dir() / "timelines.json", {})
    counts["timeline_types"] = len(timeline.get("types") or {})
    offer = load_json(data_dir() / "offer_rubric.json", {})
    counts["offer_dimensions"] = len(offer.get("dimensions") or [])
    counts["mcp_tools"] = len(TOOLS)
    for key, expected in EXPECTED.items():
        if counts.get(key) != expected:
            raise AssertionError("数据量 %s=%s，期望 %s" % (key, counts.get(key), expected))
    checks.append("数据量：%s" % "、".join("%s=%s" % (k, counts[k]) for k in EXPECTED))


def _check_mcp(checks):
    names = [tool["name"] for tool in TOOLS]
    if len(names) != len(set(names)):
        raise AssertionError("MCP 工具名重复")
    if len(names) != EXPECTED["mcp_tools"]:
        raise AssertionError("MCP 工具 %d 个，期望 %d" % (len(names), EXPECTED["mcp_tools"]))
    for tool in TOOLS:
        if not tool.get("description") or not isinstance(tool.get("inputSchema"), dict):
            raise AssertionError("工具缺少描述或 schema：%s" % tool.get("name"))
    checks.append("MCP 工具：%d 个，名称唯一" % len(names))


def _check_flow(checks):
    profile = sample_profile("experienced")
    percent, missing = completeness(profile)
    if percent < 80:
        raise AssertionError("演示档案完整度仅 %d%%（缺 %s）" % (percent, missing))
    if validate_profile(profile)["errors"]:
        raise AssertionError("演示档案校验失败：%s" % validate_profile(profile)["errors"])
    checks.append("演示档案：完整度 %d%%" % percent)

    jobs = load_jobs(data_dir() / "demo_jobs.json")
    if len(jobs) != EXPECTED["demo_jobs"]:
        raise AssertionError("演示岗位解析数量异常：%d" % len(jobs))
    results = rank(profile, jobs)
    if not results or results[0]["tier"] != "优先投递":
        raise AssertionError("演示岗位排序异常：%s" % (results[:1],))
    if any(not (0 <= r["score"] <= 100) for r in results):
        raise AssertionError("匹配分数越界")
    checks.append("匹配：%s %d 分 %s" % (
        results[0]["company"], results[0]["score"], results[0]["tier"]))

    top_job = next(job for job in jobs if job.id == results[0]["job_id"])
    resume = build_resume(profile, top_job)
    markdown = render_markdown(resume)
    ats = ats_check(markdown, top_job, profile)
    if ats["score"] < 60:
        raise AssertionError("演示简历 ATS 分数过低：%d" % ats["score"])
    checks.append("简历：ATS %d 分，关键词 %d%%" % (ats["score"], ats["keyword_coverage"]))

    fields = [
        {"label": "姓名", "name": "name", "type": "text", "required": True},
        {"label": "身份证号", "name": "id_number", "type": "text"},
        {"label": "学历", "name": "degree", "type": "select", "options": ["本科", "硕士"]},
        {"label": "期望薪资", "name": "expected_salary", "type": "text"},
    ]
    plan = build_fill_plan(profile, fields, url="https://example.mokahr.com/apply")
    id_item = next(x for x in plan["fields"] if x["key"] == "id_number")
    if id_item["action"] != "ask_user" or id_item["value"]:
        raise AssertionError("未同意的身份证字段不应填写")
    if not render_plan(plan):
        raise AssertionError("填写计划渲染为空")
    consented_profile = dict(profile)
    consented_profile["basic"] = dict(profile["basic"], id_number="310000000000000000")
    consented = build_fill_plan(consented_profile, fields, consent=["id_number"],
                                url="https://example.mokahr.com/apply")
    id_item = next(x for x in consented["fields"] if x["key"] == "id_number")
    if id_item["action"] != "fill" or not id_item["value"]:
        raise AssertionError("同意后的身份证字段未填写")
    if not consent_list(plan):
        raise AssertionError("敏感字段列表为空")
    observed = {x["selector"]: x["value"] for x in plan["fields"]
                if x["action"] in ("fill", "select", "upload")}
    report = verify_report(plan, observed)
    if not report["ok"]:
        raise AssertionError("回读校验失败：%s" % report)
    checks.append("网申：敏感字段默认留空，同意后填写，回读一致")

    low = assess({"company": "示例公司", "company_type": "private",
                  "facts": {"business_status": "存续"}})
    if low["grade"] != "U" or not low.get("grade_cap_note"):
        raise AssertionError("低覆盖证据未给出 U 级：%s" % low["grade"])
    veto = assess({"company": "示例公司", "signals": ["fee_any"]})
    if veto["grade"] != "E" or not veto["veto_hits"]:
        raise AssertionError("一票否决未生效")
    checks.append("背调：低覆盖 U 级、一票否决 E 级")

    pack = select_questions(profile, top_job.to_dict(), "business", 12)
    if not pack["questions"] or len(pack["questions"]) > 12:
        raise AssertionError("面试题包数量异常")
    if not render_pack(pack, profile, top_job.to_dict()):
        raise AssertionError("面试题包渲染为空")
    star = star_skeleton(profile, top_job.to_dict())
    if not star["bullets"]:
        raise AssertionError("STAR 骨架为空")
    salary = salary_plan(profile, top_job.to_dict())
    if not salary["target"] or not salary["scripts"]:
        raise AssertionError("谈薪计划为空")
    checks.append("面试：%s 岗位族，%d 题，STAR 与谈薪就绪" % (
        pack["family_name"], len(pack["questions"])))

    board = empty_board()
    app = add_application(board, top_job.to_dict(), status="applied")
    update_status(board, app["id"], "interview", note="自检")
    if stats(board)["applied"] != 1:
        raise AssertionError("看板统计异常")
    briefing = full_briefing(profile, results, board)
    if "求职作战简报" not in briefing:
        raise AssertionError("简报未生成")
    checks.append("看板与简报：投递/面试状态与漏斗正常")

    scam = parse_job("高薪招聘 兼职 日结 押金 培训费 不交社保", {"company": "某公司"})
    if not any(f["id"] == "fee_any" for f in scam.red_flags):
        raise AssertionError("招聘红旗未识别")
    checks.append("JD 解析：招聘红旗识别")

    compared = offer_compare([
        {"company": "示例 A", "base_monthly": 30000, "months": 14, "bonus_months": 2,
         "ratings": {"growth": 4, "team": 3, "stability": 4, "workload": 3, "risk": 3},
         "commute_minutes": 40},
        {"company": "示例 B", "title": "未给薪资"},
    ], profile)
    if not compared["ranking"] or compared["ranking"][0]["company"] != "示例 A":
        raise AssertionError("offer 对比排序异常：%s" % compared["ranking"])
    unknown = next(o for o in compared["offers"] if o["company"] == "示例 B")
    if unknown["total_ongoing"] is not None or "月薪/年薪" not in unknown["missing"]:
        raise AssertionError("缺失薪资的 offer 不应被计算总包")
    if unknown["weight_coverage"] >= 100:
        raise AssertionError("缺失项的权重覆盖率未下降")

    tl = timeline_plan("campus", "2026-12-01", 16)
    if len(tl["phases"]) < 4 or tl["phases"][0]["start"] != "2026-12-01":
        raise AssertionError("时间线阶段异常：%s" % tl["phases"][:1])
    if "官方公告" not in " ".join(tl["warnings"]):
        raise AssertionError("时间线缺少官方公告口径")

    ics_dir = Path(tempfile.mkdtemp(prefix="jobhunter-ics-"))
    ics = build_calendar(board, ics_dir / "board.ics")
    if not ics["events"] or "BEGIN:VEVENT" not in ics["content"]:
        raise AssertionError("日历导出未生成事件")
    if "\r\n" not in ics["content"] or (ics_dir / "board.ics").read_bytes()[:15] != b"BEGIN:VCALENDAR":
        raise AssertionError("日历文件行尾或内容异常")
    checks.append("offer/时间线/日历：总包对比、缺失不计分、日期化阶段与 ICS 正常")


def run_checks():
    checks = []
    errors = []
    for name, fn in (("版本", _check_versions), ("数据", _check_data),
                     ("MCP", _check_mcp), ("流程", _check_flow)):
        try:
            fn(checks)
        except Exception as exc:
            errors.append("%s：%s" % (name, exc))
    return {"ok": not errors, "version": __version__, "checks": checks,
            "errors": errors, "python": sys.version.split()[0],
            "root": str(ROOT)}


def main(argv=None):
    parser = argparse.ArgumentParser(description="job-hunter 离线自检")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    result = run_checks()
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("job-hunter v%s 自检（Python %s）" % (result["version"], result["python"]))
        for line in result["checks"]:
            print("  [OK] %s" % line)
        for line in result["errors"]:
            print("  [FAIL] %s" % line)
        print("结论：%s" % ("通过" if result["ok"] else "失败"))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# Prints a self-check report only. Imports are all local; no network, no profile or
# board writes. Counts are pinned on purpose: they turn documentation drift and
# accidental data truncation into a build failure instead of a silent regression.
