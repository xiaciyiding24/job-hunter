# -*- coding: utf-8 -*-
"""Targeted resume generation and ATS checks.

Truthfulness is enforced by construction: every bullet comes from the profile.
Job requirements that the candidate cannot prove are reported as gaps, never
quietly inserted into the resume.
"""
from __future__ import annotations

import html
import re

from .jd import find_skills
from .matching import profile_skill_set, similarity
from .profile import (all_skills, completeness, expected_annual, normalize_profile,
                      years_experience)
from .util import compact, norm_text, salary_band, unique

LABELS = {
    "zh": {
        "summary": "个人概述", "skills": "核心技能", "experience": "工作经历",
        "internships": "实习经历", "projects": "项目经历", "education": "教育背景",
        "certificates": "证书与语言", "honors": "荣誉奖项", "target": "求职意向",
        "gpa": "GPA", "courses": "主修课程", "present": "至今",
    },
    "en": {
        "summary": "Summary", "skills": "Core Skills", "experience": "Experience",
        "internships": "Internships", "projects": "Projects", "education": "Education",
        "certificates": "Certifications & Languages", "honors": "Honors",
        "target": "Target Role", "gpa": "GPA", "courses": "Relevant Coursework",
        "present": "Present",
    },
}

CATEGORY_ORDER = ["technical", "tools", "languages", "certificates", "soft"]


def _labels(lang):
    return LABELS.get(lang, LABELS["zh"])


def _date_range(item, lang="zh"):
    start = compact(item.get("start"))
    end = compact(item.get("end")) or (_labels(lang)["present"] if start else "")
    if start and end:
        return "%s - %s" % (start, end)
    return start or end


def _skill_categories(profile):
    p = normalize_profile(profile)
    categories = {key: list(p["skills"].get(key) or []) for key in CATEGORY_ORDER}
    found = find_skills(profile.get("experiences", []) and " ".join(
        " ".join(str(x) for x in (item.get("achievements") or []) + (item.get("responsibilities") or []))
        for item in p.get("experiences") or []) or "")
    for item in p.get("projects") or []:
        found.update(find_skills(" ".join(str(x) for x in (item.get("achievements") or []) + [item.get("description", "")])))
    for canonical, info in found.items():
        if canonical in all_skills(p):
            continue
        cat = info.get("category", "")
        if cat in ("语言",):
            categories["languages"].append(canonical)
        elif cat in ("证书",):
            categories["certificates"].append(canonical)
        elif cat in ("编程语言", "前端", "后端", "数据库", "云与运维", "数据与AI", "测试", "移动端", "游戏"):
            categories["technical"].append(canonical)
        else:
            categories["tools"].append(canonical)
    for key in categories:
        categories[key] = unique([x for x in categories[key] if compact(x)])
    return categories


def _ordered_skills(profile, job):
    categories = _skill_categories(profile)
    required = list(job.skills_required or [])
    preferred = list(job.skills_preferred or [])
    priority = required + preferred
    out = {}
    for key, items in categories.items():
        ranked = sorted(items, key=lambda s: (0 if s in priority else 1, priority.index(s) if s in priority else 999, items.index(s)))
        out[key] = ranked[:12]
    return out


def _summary(profile, job, lang="zh"):
    p = normalize_profile(profile)
    years = years_experience(p)
    latest = (p.get("experiences") or p.get("internships") or p.get("projects") or [{}])[0]
    title = job.title or "、".join(p["job_search"].get("target_titles") or []) or "目标岗位"
    ordered = _ordered_skills(p, job)
    top_skills = [s for items in ordered.values() for s in items][:6]
    achievement = ""
    for item in (p.get("experiences") or []) + (p.get("projects") or []) + (p.get("internships") or []):
        for bullet in (item.get("achievements") or []):
            if re.search(r"\d", str(bullet)):
                achievement = compact(bullet)
                break
        if achievement:
            break
    if lang == "en":
        parts = []
        if p["basic"].get("name"):
            parts.append(p["basic"]["name"])
        if years:
            parts.append("%.1f years of experience" % years)
        parts.append("targeting %s" % title)
        if top_skills:
            parts.append("core skills: " + ", ".join(top_skills[:5]))
        if achievement:
            parts.append("selected result: " + achievement)
        return ". ".join(x for x in parts if x).strip() + "."
    pieces = []
    head = p["basic"].get("name") or ""
    edu = (p.get("education") or [{}])[0]
    if p["job_search"].get("type") == "campus" or years < 1:
        base = "".join(x for x in [edu.get("school", ""), edu.get("major", ""), edu.get("degree", "")] if x)
        pieces.append((base or head) + "，目标岗位为%s" % title)
    else:
        pieces.append("%s，%.1f 年%s相关经验，目标岗位为%s" % (
            head or "候选人", years, (latest.get("title") or "相关领域"), title))
    if top_skills:
        pieces.append("核心能力覆盖%s" % "、".join(top_skills[:6]))
    if achievement:
        pieces.append("代表成果：%s" % achievement)
    if p["self_pr"].get("career_goal"):
        pieces.append("职业方向：%s" % compact(p["self_pr"]["career_goal"]))
    return "；".join(pieces).strip() + "。"


def build_resume(profile, job, lang="zh", style="professional"):
    p = normalize_profile(profile)
    labels = _labels(lang)
    skills = _ordered_skills(p, job)
    have = profile_skill_set(p)
    required = list(job.skills_required or [])
    matched = [s for s in required if s in have]
    gaps = [s for s in required if s not in have]
    improvements = []
    for item in (p.get("experiences") or []) + (p.get("internships") or []) + (p.get("projects") or []):
        for bullet in (item.get("achievements") or []) + (item.get("responsibilities") or []):
            if bullet and not re.search(r"\d|%|万|千|倍|小时|天|人", str(bullet)):
                improvements.append("「%s」缺少量化结果，建议补充规模/比例/周期/人数" % compact(bullet)[:36])
    improvements = list(dict.fromkeys(improvements))[:8]

    resume = {
        "name": p["basic"].get("name", ""),
        "target": job.title or "、".join(p["job_search"].get("target_titles") or []),
        "contact": [x for x in (p["basic"].get("phone"), p["basic"].get("email"),
                                p["basic"].get("city")) if compact(x)],
        "links": [x for x in (p["basic"].get("links") or {}).values() if compact(x)],
        "summary": _summary(p, job, lang),
        "skills": skills,
        "required_matched": matched,
        "gaps": gaps,
        "experience": p.get("experiences") or [],
        "internships": p.get("internships") or [],
        "projects": p.get("projects") or [],
        "education": p.get("education") or [],
        "certificates": (p["skills"].get("certificates") or []) + (p["skills"].get("languages") or []),
        "honors": [h for edu in p.get("education") or [] for h in (edu.get("honors") or [])],
        "job_type": p["job_search"].get("type"),
        "lang": lang,
        "style": style,
        "improvements": improvements,
        "placeholders": [] if p["basic"].get("name") else ["姓名未填写"],
        "warnings": [],
        "labels": labels,
    }
    if lang == "en":
        resume["warnings"].append("英文内容按原样保留；如需翻译，由 Agent 在对话中逐段改写并请用户确认事实。")
    if not p.get("education"):
        resume["warnings"].append("教育经历为空，网申与校招场景通常必须补充。")
    if not resume["contact"]:
        resume["warnings"].append("缺少联系方式，简历不可投递。")
    if gaps:
        resume["warnings"].append("以下岗位要求无法从画像中证明，已列为差距而非写入简历：%s" % "、".join(gaps[:8]))
    if len(required) >= 4 and matched:
        coverage = round(100 * len(matched) / len(required))
        resume["warnings"].append("必备技能关键词覆盖 %d%%（%d/%d）" % (coverage, len(matched), len(required)))
    return resume


def render_markdown(resume):
    labels = resume.get("labels") or _labels("zh")
    lines = []
    name = resume.get("name") or "（姓名）"
    lines.append("# %s" % name)
    if resume.get("target"):
        lines.append("**%s：%s**" % (labels["target"], resume["target"]))
    if resume.get("contact"):
        lines.append(" | ".join(resume["contact"]))
    if resume.get("links"):
        lines.append(" | ".join(resume["links"]))
    lines += ["", "## %s" % labels["summary"], "", resume.get("summary", "")]
    lines += ["", "## %s" % labels["skills"]]
    for key in CATEGORY_ORDER:
        items = resume.get("skills", {}).get(key) or []
        if items:
            lines.append("- **%s**：%s" % (_cat_label(key, resume.get("lang")), "、".join(items)))
    order = ["internships", "projects"] if resume.get("job_type") == "campus" else ["experience", "projects", "internships"]
    if resume.get("education") and resume.get("job_type") == "campus":
        lines += _edu_section(resume, labels)
    for section in order:
        rows = resume.get(section) or []
        if rows:
            lines += ["", "## %s" % labels[section]]
            lines += _rows_markdown(rows, section, resume.get("lang"))
    if resume.get("education") and resume.get("job_type") != "campus":
        lines += _edu_section(resume, labels)
    if resume.get("certificates") or resume.get("honors"):
        lines += ["", "## %s" % labels["certificates"]]
        if resume.get("certificates"):
            lines.append("- " + "、".join(resume["certificates"]))
        if resume.get("honors"):
            lines.append("- " + "、".join(resume["honors"]))
    return "\n".join(lines).strip() + "\n"


def _cat_label(key, lang):
    labels = {
        "zh": {"technical": "专业技能", "tools": "工具", "languages": "语言", "certificates": "证书", "soft": "通用能力"},
        "en": {"technical": "Technical", "tools": "Tools", "languages": "Languages", "certificates": "Certifications", "soft": "Soft Skills"},
    }
    return labels.get(lang, labels["zh"]).get(key, key)


def _rows_markdown(rows, section, lang="zh"):
    lines = []
    for item in rows:
        title = item.get("title") or item.get("role") or item.get("name") or ""
        org = item.get("company") or ""
        dates = _date_range(item, lang)
        head = " · ".join(x for x in (org, title) if x)
        if dates:
            head += "（%s）" % dates
        if head:
            lines.append("### %s" % head)
        if section == "projects" and item.get("description"):
            lines.append(item["description"])
        bullets = (item.get("achievements") or []) + (item.get("responsibilities") or [])
        for bullet in list(dict.fromkeys(bullets))[:8]:
            lines.append("- %s" % compact(bullet))
        if item.get("link"):
            lines.append("- 链接：%s" % item["link"])
        lines.append("")
    return lines


def _edu_section(resume, labels):
    lines = ["", "## %s" % labels["education"]]
    for edu in resume.get("education") or []:
        head = " · ".join(x for x in (edu.get("school"), edu.get("major"), edu.get("degree")) if compact(x))
        dates = _date_range(edu, resume.get("lang"))
        if dates:
            head += "（%s）" % dates
        lines.append("### %s" % head if head else "### （教育经历）")
        if edu.get("gpa"):
            lines.append("- %s：%s" % (labels["gpa"], edu["gpa"]))
        if edu.get("honors"):
            lines.append("- %s：%s" % (labels["honors"], "、".join(edu["honors"])))
        if edu.get("courses"):
            lines.append("- %s：%s" % (labels["courses"], "、".join(edu["courses"])))
    return lines


def ats_check(resume_text, job, profile):
    text = norm_text(resume_text)
    required = list(job.skills_required or [])
    preferred = list(job.skills_preferred or [])
    missing_req = [s for s in required if norm_text(s) not in text]
    missing_pref = [s for s in preferred if norm_text(s) not in text]
    present_req = [s for s in required if norm_text(s) in text]
    coverage = round(100 * len(present_req) / len(required)) if required else 100
    checks = []
    score = 0
    kw_points = round(45 * coverage / 100) if required else 35
    score += kw_points
    checks.append({"item": "必备技能关键词覆盖", "pass": coverage >= 70, "detail": "%d%%（%d/%d）" % (coverage, len(present_req), len(required))})
    structure = 0
    required_sections = [("联系方式", bool(re.search(r"1[3-9]\d{9}|@", text))),
                         ("个人概述", "个人概述" in text or "summary" in text.lower()),
                         ("核心技能", "核心技能" in text or "core skills" in text.lower()),
                         ("经历", any(x in text for x in ("工作经历", "实习经历", "项目经历", "experience", "projects"))),
                         ("教育背景", "教育背景" in text or "education" in text.lower())]
    for name, ok in required_sections:
        if ok:
            structure += 5
        checks.append({"item": "结构：" + name, "pass": ok, "detail": "存在" if ok else "缺失"})
    score += structure
    numbers = len(re.findall(r"\d+(?:\.\d+)?\s*(?:%|万|千|人|天|小时|倍|个|项|次|元)", text))
    quant_points = 15 if numbers >= 4 else 10 if numbers >= 2 else 5 if numbers >= 1 else 0
    score += quant_points
    checks.append({"item": "量化结果", "pass": numbers >= 2, "detail": "检测到 %d 处数字指标" % numbers})
    clarity_hits = []
    if "精通" in text and text.count("精通") > 3:
        clarity_hits.append("'精通' 使用过多，改为可验证的熟练度")
    if text.count("负责") > 10 and numbers < 2:
        clarity_hits.append("'负责' 多但结果少，补充产出与指标")
    if "本人" in text:
        clarity_hits.append("简历中用第三人称或省略主语，不用 '本人'")
    clarity = 15 - min(9, len(clarity_hits) * 3)
    score += clarity
    checks.append({"item": "表达清晰度", "pass": not clarity_hits, "detail": "；".join(clarity_hits) or "OK"})
    return {
        "score": min(100, score),
        "keyword_coverage": coverage,
        "matched_required": present_req,
        "missing_required": missing_req,
        "missing_preferred": missing_pref,
        "checks": checks,
        "suggestions": _ats_suggestions(missing_req, numbers, clarity_hits),
        "file_name": _file_name(profile, job),
        "note": "ATS 检查基于文本匹配，不模拟任何特定厂商的解析器；投递前仍需人工核对。",
    }


def _ats_suggestions(missing_req, numbers, clarity_hits):
    out = []
    if missing_req:
        out.append("若确有相关经历，把以下关键词自然写进项目/经历：%s；没有就保持缺失，不要编造。" % "、".join(missing_req[:8]))
    if numbers < 2:
        out.append("至少补充 2 处可验证的数字：用户量、金额、比例、周期、团队规模。")
    out.extend(clarity_hits)
    if not out:
        out.append("关键词与结构基本达标；按岗位微调概述与技能排序即可。")
    return out


def _file_name(profile, job):
    name = compact(profile.get("basic", {}).get("name")) or "姓名"
    title = compact(job.title) or "目标岗位"
    return "%s-%s-简历.md" % (name, title.replace("/", "-"))


def render_html(resume):
    labels = resume.get("labels") or _labels("zh")
    esc = html.escape
    parts = ["<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">",
             "<title>%s - 简历</title>" % esc(resume.get("name") or "简历"),
             "<style>",
             "@page{size:A4;margin:16mm}body{font-family:'Microsoft YaHei','PingFang SC',Arial,sans-serif;color:#20242a;line-height:1.6;max-width:820px;margin:0 auto;padding:24px}",
             "h1{font-size:26px;margin:0 0 4px;letter-spacing:1px}h2{font-size:15px;border-bottom:2px solid #1f3a5f;padding-bottom:4px;margin:22px 0 10px;color:#1f3a5f}",
             "h3{font-size:13.5px;margin:14px 0 6px}.meta{color:#5b6573;font-size:12.5px}.target{color:#1f3a5f;font-weight:700;margin:4px 0 6px}",
             "ul{margin:4px 0 0 18px;padding:0}li{margin:2px 0;font-size:13px}.skill{font-size:13px;margin:2px 0}",
             "@media print{body{padding:0}}","</style></head><body>"]
    parts.append("<h1>%s</h1>" % esc(resume.get("name") or "（姓名）"))
    if resume.get("target"):
        parts.append("<div class=\"target\">%s：%s</div>" % (esc(labels["target"]), esc(resume["target"])))
    if resume.get("contact") or resume.get("links"):
        parts.append("<div class=\"meta\">%s</div>" % esc(" | ".join((resume.get("contact") or []) + (resume.get("links") or []))))
    parts.append("<h2>%s</h2><p>%s</p>" % (esc(labels["summary"]), esc(resume.get("summary", ""))))
    parts.append("<h2>%s</h2>" % esc(labels["skills"]))
    for key in CATEGORY_ORDER:
        items = resume.get("skills", {}).get(key) or []
        if items:
            parts.append("<div class=\"skill\"><strong>%s</strong>：%s</div>" % (esc(_cat_label(key, resume.get("lang"))), esc("、".join(items))))
    order = ["internships", "projects"] if resume.get("job_type") == "campus" else ["experience", "projects", "internships"]
    if resume.get("education") and resume.get("job_type") == "campus":
        parts.append(_edu_html(resume, labels, esc))
    for section in order:
        rows = resume.get(section) or []
        if not rows:
            continue
        parts.append("<h2>%s</h2>" % esc(labels[section]))
        for item in rows:
            head = " · ".join(x for x in (item.get("company"), item.get("title") or item.get("role") or item.get("name")) if compact(x))
            dates = _date_range(item, resume.get("lang"))
            parts.append("<h3>%s <span class=\"meta\">%s</span></h3>" % (esc(head), esc(dates)))
            if section == "projects" and item.get("description"):
                parts.append("<p>%s</p>" % esc(item["description"]))
            bullets = list(dict.fromkeys((item.get("achievements") or []) + (item.get("responsibilities") or [])))[:8]
            if bullets:
                parts.append("<ul>" + "".join("<li>%s</li>" % esc(compact(b)) for b in bullets) + "</ul>")
    if resume.get("education") and resume.get("job_type") != "campus":
        parts.append(_edu_html(resume, labels, esc))
    if resume.get("certificates") or resume.get("honors"):
        parts.append("<h2>%s</h2>" % esc(labels["certificates"]))
        if resume.get("certificates"):
            parts.append("<div class=\"skill\">%s</div>" % esc("、".join(resume["certificates"])))
        if resume.get("honors"):
            parts.append("<div class=\"skill\">%s</div>" % esc("、".join(resume["honors"])))
    parts.append("</body></html>")
    return "".join(parts)


def _edu_html(resume, labels, esc):
    parts = ["<h2>%s</h2>" % esc(labels["education"])]
    for edu in resume.get("education") or []:
        head = " · ".join(x for x in (edu.get("school"), edu.get("major"), edu.get("degree")) if compact(x))
        parts.append("<h3>%s <span class=\"meta\">%s</span></h3>" % (esc(head), esc(_date_range(edu, resume.get("lang")))))
        for key in ("gpa", "honors", "courses"):
            value = edu.get(key)
            if value:
                shown = "、".join(value) if isinstance(value, list) else str(value)
                parts.append("<div class=\"skill\">%s：%s</div>" % (esc(key.upper() if key == "gpa" else key), esc(shown)))
    return "".join(parts)


def cover_letter(profile, job, lang="zh"):
    p = normalize_profile(profile)
    have = profile_skill_set(p)
    matched = [s for s in (job.skills_required or []) if s in have][:5]
    achievement = ""
    for item in (p.get("experiences") or []) + (p.get("projects") or []) + (p.get("internships") or []):
        for bullet in (item.get("achievements") or []):
            if re.search(r"\d", str(bullet)):
                achievement = compact(bullet)
                break
        if achievement:
            break
    name = p["basic"].get("name") or "（姓名）"
    company = job.company or "贵司"
    title = job.title or "该岗位"
    if lang == "en":
        return ("Dear Hiring Manager,\n\nI am writing to apply for the %s role at %s. "
                "My background covers %s.%s\n\nI would welcome the chance to discuss how I can contribute. "
                "Thank you for your time.\n\nSincerely,\n%s" % (
                    title, company, ", ".join(matched) or "the core requirements of the role",
                    (" A relevant result: " + achievement + ".") if achievement else "",
                    name))
    lines = ["尊敬的%s招聘负责人：" % company, ""]
    lines.append("您好！我应聘%s岗位。%s" % (
        title,
        ("我的经历覆盖%s等核心要求，" % "、".join(matched)) if matched else ""))
    if achievement:
        lines.append("其中一项与岗位相关的成果是：%s。" % achievement)
    lines.append("我希望把%s方面的经验用在%s的业务中，也愿意在入职后尽快补足%s。" % (
        "、".join(matched[:3]) or "相关领域", company,
        "、".join([s for s in (job.skills_required or []) if s not in have][:3]) or "岗位需要的具体流程"))
    lines.append("")
    lines.append("感谢您的时间，期待有机会进一步沟通。")
    lines += ["", "此致", "敬礼", "", name, p["basic"].get("phone", "")]
    return "\n".join(lines).strip() + "\n"


# LOGGING_AND_COMMENTS_DECISIONS
# deterministic text generation; no logging. The gaps/placeholders lists exist so
# the agent can ask for missing facts instead of inventing them in the resume.
