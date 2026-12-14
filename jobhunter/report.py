# -*- coding: utf-8 -*-
"""Markdown reports: profile snapshot, shortlists, job detail and weekly plans."""
from __future__ import annotations

from .profile import (JOB_TYPE_LABELS, completeness, expected_annual, normalize_profile,
                      summary, validate_profile, years_experience)
from .tracker import STATUS_LABELS, render_board, stats
from .util import compact, salary_band, today_iso

TIER_ORDER = ["优先投递", "可以投递", "谨慎投递", "不建议"]


def profile_snapshot(profile):
    p = normalize_profile(profile)
    s = summary(p)
    percent, missing = completeness(p)
    validation = validate_profile(p)
    lines = ["## 求职档案", ""]
    lines.append("- 姓名：%s" % s["name"])
    lines.append("- 方向：%s；城市：%s；类型：%s" % (s["target"], s["cities"], s["job_type"]))
    if s["degree"] or s["school"]:
        lines.append("- 教育：%s %s %s" % (s["school"], s["degree"], s["major"]))
    lines.append("- 经验：%.1f 年；期望：%s" % (years_experience(p), s["salary"]))
    lines.append("- 档案完整度：%d%%" % percent)
    if s["skills"]:
        lines.append("- 技能：%s" % "、".join(s["skills"][:14]))
    if missing:
        lines.append("")
        lines.append("### 待补")
        lines += ["- %s" % x for x in missing]
    if validation["errors"]:
        lines.append("")
        lines.append("### 阻断项")
        lines += ["- %s" % x for x in validation["errors"]]
    if validation["warnings"]:
        lines.append("")
        lines.append("### 提醒")
        lines += ["- %s" % x for x in validation["warnings"]]
    lines.append("")
    lines.append("> 档案是唯一事实来源。任何简历、网申、面试内容都不得超出这里的数据。")
    return "\n".join(lines).strip() + "\n"


def _tier_cell(tier):
    return tier


def job_table(ranked, limit=15):
    rows = (ranked or [])[:limit]
    if not rows:
        return "暂无岗位。先用检索计划收集真实岗位，再运行匹配。\n"
    lines = ["## 岗位筛选结果", ""]
    lines.append("| 档位 | 分数 | 置信度 | 公司 | 岗位 | 地点 | 薪资 | 硬伤 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        blockers = "；".join(r.get("blockers") or []) or "-"
        lines.append("| %s | %d | %d | %s | %s | %s | %s | %s |" % (
            _tier_cell(r.get("tier", "")), r.get("score", 0), r.get("confidence", 0),
            (r.get("company") or "-").replace("|", "/"),
            (r.get("job_title") or "-").replace("|", "/"),
            (r.get("location") or "-").replace("|", "/"),
            r.get("salary_band") or "-",
            blockers.replace("|", "/")))
    counts = {}
    for r in ranked or []:
        counts[r.get("tier")] = counts.get(r.get("tier"), 0) + 1
    lines.append("")
    lines.append("分布：%s" % "；".join("%s %d" % (t, counts[t]) for t in TIER_ORDER if t in counts))
    lines.append("")
    lines.append("> 分数是可解释的初筛分，不替代你对公司、团队与岗位的判断。置信度低于 55 时先补信息。")
    return "\n".join(lines).strip() + "\n"


def job_detail(match, job=None):
    r = match or {}
    lines = ["## %s · %s" % (r.get("company") or "", r.get("job_title") or ""), ""]
    lines.append("- 结论：**%s**（%d 分，置信度 %d）" % (r.get("tier"), r.get("score", 0), r.get("confidence", 0)))
    if r.get("location") or r.get("salary_band"):
        lines.append("- 地点/薪资：%s / %s" % (r.get("location") or "-", r.get("salary_band") or "-"))
    if job is not None:
        if job.degree_req or job.years_min is not None:
            lines.append("- 门槛：%s / %s 年" % (job.degree_req or "不限",
                                              job.years_min if job.years_min is not None else "不限"))
        if job.skills_required:
            lines.append("- 要求技能：%s" % "、".join(job.skills_required))
        if job.url:
            lines.append("- 来源：%s（%s）" % (job.url, job.source or "未标注"))
        if job.deadline:
            lines.append("- 截止：%s" % job.deadline)
    if r.get("components"):
        lines.append("")
        lines.append("### 评分拆解")
        lines.append("")
        lines.append("| 维度 | 得分 | 权重 |")
        lines.append("| --- | --- | --- |")
        labels = {"skills": "技能", "experience": "经验", "education": "学历", "location": "地点",
                  "salary": "薪资", "preference": "偏好", "language_cert": "语言证书", "career": "方向"}
        for key, value in r["components"].items():
            lines.append("| %s | %.1f | %s |" % (labels.get(key, key), value, r["weights"].get(key, "")))
        lines.append("")
    if r.get("blockers"):
        lines.append("### 硬伤（先澄清或放弃）")
        lines += ["- %s" % x for x in r["blockers"]]
        lines.append("")
    if r.get("gaps"):
        lines.append("### 差距")
        lines += ["- %s" % x for x in r["gaps"]]
        lines.append("")
    if r.get("reasons"):
        lines.append("### 判断依据")
        lines += ["- %s" % x for x in r["reasons"] if x]
        lines.append("")
    if r.get("recommendations"):
        lines.append("### 建议")
        lines += ["- %s" % x for x in r["recommendations"]]
        lines.append("")
    if job is not None and job.warnings:
        lines.append("### JD 风险信号")
        lines += ["- %s" % w.get("label") for w in job.warnings]
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def company_brief(assess_data):
    d = assess_data or {}
    lines = ["## 背调速览 · %s" % (d.get("company") or "未命名"), ""]
    lines.append("- 等级：**%s**（%s），风险分 %d，数据覆盖 %d%%" % (
        d.get("grade"), d.get("grade_label"), d.get("score", 0), d.get("data_quality", 0)))
    if d.get("veto_hits"):
        lines.append("- 一票否决：%s" % "；".join(x["label"] for x in d["veto_hits"]))
    hits = [f for f in d.get("findings") or [] if f.get("points", 0) > 0][:5]
    if hits:
        lines.append("- 主要发现：")
        for f in hits:
            lines.append("  - [%s] %s（置信度 %.2f）：%s" % (
                f.get("severity"), f.get("label"), f.get("confidence", 0), f.get("evidence", "")))
    if d.get("unknown_dimensions"):
        lines.append("- 未知维度：%s" % "、".join(d["unknown_dimensions"]))
    if d.get("interview_questions"):
        lines.append("- 面试必问：%s" % "；".join(d["interview_questions"][:5]))
    lines.append("- 免责：%s" % d.get("disclaimer", ""))
    return "\n".join(lines).strip() + "\n"


def delivery_checklist(profile, job=None, match=None):
    p = normalize_profile(profile)
    job = job
    rows = [
        ("档案信息已核对（姓名/手机/邮箱/时间线）", not validate_profile(p)["errors"]),
        ("目标岗位与 JD 一致", bool(job and job.title)),
        ("简历已按 JD 定制且无虚构", None),
        ("期望薪资与岗位区间已评估", bool(expected_annual(p)[0] or expected_annual(p)[1])),
        ("公司主体与岗位真实性已核验", None),
        ("通勤/地点/出差/加班等约束已确认", bool(p["preferences"].get("work_mode") or p["preferences"].get("overtime"))),
        ("社保公积金与合同主体已问清", None),
        ("网申敏感字段已逐项同意", None),
        ("投递后 3 天跟进已排期", None),
    ]
    lines = ["## 投递前检查清单", ""]
    for name, state in rows:
        mark = "x" if state is True else (" " if state is None else "!")
        lines.append("- [%s] %s" % (mark, name))
    if match and match.get("blockers"):
        lines.append("")
        lines.append("**当前存在硬伤，完成澄清前不要投递：**")
        lines += ["- %s" % x for x in match["blockers"]]
    lines.append("")
    lines.append("> `[!]` 表示需要人工确认；Agent 不得替用户判断为通过。")
    return "\n".join(lines).strip() + "\n"


def weekly_plan(profile, ranked, board=None, limit=8):
    p = normalize_profile(profile)
    lines = ["## 本周行动建议", ""]
    if board is not None:
        from .tracker import due, stale
        due_rows = due(board)
        stale_rows = stale(board)
        if due_rows:
            lines.append("### 跟进（已到期）")
            for app in due_rows[:6]:
                lines.append("- %s · %s：%s（%s）" % (
                    app.get("company"), app.get("title"), app.get("next_action"),
                    app.get("next_action_at")))
            lines.append("")
        if stale_rows:
            lines.append("### 沉默超 7 天，发一封礼貌跟进")
            for app in stale_rows[:6]:
                lines.append("- %s · %s：已投 %d 天" % (
                    app.get("company"), app.get("title"), app.get("silent_days")))
            lines.append("")
    shortlist = [r for r in ranked or [] if r.get("tier") in ("优先投递", "可以投递")][:limit]
    if shortlist:
        lines.append("### 本周投递优先级")
        for i, r in enumerate(shortlist, 1):
            lines.append("%d. **%s · %s**（%s，%d 分）— %s" % (
                i, r.get("company"), r.get("job_title"), r.get("tier"), r.get("score"),
                "先补：" + "、".join(r.get("gaps", [])[:3]) if r.get("gaps") else "直接定制简历"))
        lines.append("")
    if not shortlist and not (board and (due_rows or stale_rows)):
        lines.append("当前没有可投递的岗位。先补充检索渠道、放宽城市或岗位关键词，再重新匹配。")
        lines.append("")
    lines.append("### 固定节奏")
    lines.append("- 每天 30 分钟：新增 3-5 个真实岗位并录入")
    lines.append("- 每周二/四：集中投递与跟进，避免周末邮件被埋")
    lines.append("- 每次面试后 24 小时内：感谢信 + 复盘记录")
    return "\n".join(lines).strip() + "\n"


def full_briefing(profile, ranked=None, board=None):
    p = normalize_profile(profile)
    lines = ["# 求职作战简报", "", "生成日期：%s" % today_iso(), ""]
    lines.append(profile_snapshot(p).rstrip())
    lines.append("")
    if ranked is not None:
        lines.append(job_table(ranked).rstrip())
        lines.append("")
        lines.append(weekly_plan(p, ranked, board).rstrip())
        lines.append("")
    if board is not None:
        lines.append(render_board(board).rstrip())
        s = stats(board)
        lines.append("")
        lines.append("漏斗：投递 %d → 面试 %d → offer %d；响应率 %.1f%%" % (
            s["applied"], s["interviews"], s["offers"], s["response_rate"]))
    return "\n".join(lines).strip() + "\n"


def write_report(path, content):
    from .util import write_text
    return write_text(path, content)


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. Reports are plain Markdown so they can be pasted into notes, email or
# a chat without a renderer. Three-state checklists use [x]/[ ]/[!] because "unknown"
# is materially different from "failed" in a delivery gate.
