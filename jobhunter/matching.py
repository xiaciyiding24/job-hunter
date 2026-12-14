# -*- coding: utf-8 -*-
"""Explainable job-fit scoring.

Weights sum to 100 and are fixed so the same inputs always produce the same
score. Missing job data lowers confidence instead of being silently scored as
a perfect match.
"""
from __future__ import annotations

import re

from .jd import find_skills, requirement_keywords
from .profile import (all_skills, expected_annual, normalize_profile,
                      profile_text, years_experience)
from .util import clamp, norm_text, salary_band, salary_overlap, today_iso

DEGREE_RANK = {"不限": 0, "高中": 1, "中专": 2, "大专": 3, "本科": 4, "硕士": 5, "博士": 6}
WEIGHTS = {
    "skills": 30, "experience": 20, "education": 10, "location": 10,
    "salary": 10, "preference": 8, "language_cert": 6, "career": 6,
}
TIER_PRIORITY = "优先投递"
TIER_GO = "可以投递"
TIER_CAUTION = "谨慎投递"
TIER_NO = "不建议"


def _bigrams(text):
    text = re.sub(r"[^\u4e00-\u9fffa-zA-Z0-9]+", "", norm_text(text))
    if not text:
        return set()
    if re.search(r"[\u4e00-\u9fff]", text):
        if len(text) <= 2:
            return {text}
        return {text[i:i + 2] for i in range(len(text) - 1)}
    return {w for w in re.split(r"\s+", text) if w}


def similarity(a, b):
    ga, gb = _bigrams(a), _bigrams(b)
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / float(len(ga | gb))


def profile_skill_set(profile):
    declared = set(all_skills(profile))
    found = find_skills(profile_text(profile))
    return declared | set(found.keys())


def _location_primary(value):
    text = norm_text(value)
    text = re.split(r"[·,，/、|;；\s]+", text)[0]
    return re.sub(r"(市|地区|区|县)$", "", text)


def _location_match(profile, job):
    p = normalize_profile(profile)
    job_city = _location_primary(job.location)
    if not job_city:
        return None, "岗位地点未明确"
    preferred = [_location_primary(x) for x in (p["job_search"].get("locations") or [])]
    current = _location_primary(p["basic"].get("city", ""))
    if job_city in preferred or (current and job_city == current):
        return 1.0, "地点匹配"
    if job.raw_text and "远程" in job.raw_text and p["job_search"].get("remote_ok"):
        return 1.0, "远程岗位且接受远程"
    if p["job_search"].get("relocate_ok"):
        return 0.8, "可接受异地"
    return 0.3, "地点不一致且未声明可异地"


def _degree_component(profile, job):
    p = normalize_profile(profile)
    req = job.degree_req if job.degree_req in DEGREE_RANK else "不限"
    if req == "不限":
        return 6, 2, [], "学历不限"
    best = 0
    for edu in p.get("education") or []:
        degree = edu.get("degree", "")
        best = max(best, DEGREE_RANK.get(degree, 0))
    need = DEGREE_RANK.get(req, 0)
    if best >= need:
        return 7, 3 if not job.major_req else 2, [], "学历满足 %s" % req
    if best == need - 1:
        return 3, 1, ["学历比要求低一档（%s）" % req], "学历略低"
    return 0, 0, ["学历不满足要求（%s）" % req], "学历不满足"


def _major_component(profile, job):
    if not job.major_req:
        return 2, []
    p = normalize_profile(profile)
    majors = [edu.get("major", "") for edu in p.get("education") or []]
    for major in majors:
        if major and (similarity(major, job.major_req) > 0.2 or major in job.major_req or job.major_req in major):
            return 3, []
    return 0, ["专业要求：%s" % job.major_req]


def _experience_component(profile, job):
    p = normalize_profile(profile)
    years = years_experience(p)
    req = job.years_min
    if req is None:
        year_score, note = 8, "经验要求未明确"
    elif years >= req:
        year_score, note = 12, "经验年限满足（%.1f 年 / 要求 %.1f 年）" % (years, req)
    elif years >= req - 1:
        year_score, note = 8, "经验差约 1 年（%.1f / %.1f）" % (years, req)
    elif years >= req - 2:
        year_score, note = 5, "经验差约 2 年（%.1f / %.1f）" % (years, req)
    else:
        year_score, note = 2, "经验明显不足（%.1f / %.1f）" % (years, req)
    titles = p["job_search"].get("target_titles") or []
    best_title = max([similarity(t, job.title) for t in titles] or [0.0])
    if best_title >= 0.34:
        title_score = 5
    elif best_title >= 0.15:
        title_score = 3
    else:
        title_score = 1 if titles else 2
    industries = p["job_search"].get("industries") or []
    if job.industry and any(similarity(i, job.industry) > 0.2 for i in industries):
        industry_score = 3
    elif job.industry:
        industry_score = 1
    else:
        industry_score = 2
    gaps = []
    if req is not None and years < req:
        gaps.append("经验年限：%.1f 年，岗位要求 %.1f 年以上" % (years, req))
    return year_score + title_score + industry_score, gaps, note


def _salary_component(profile, job):
    p = normalize_profile(profile)
    emin, emax = expected_annual(p)
    if not emin and not emax:
        return 6, [], "未填写期望薪资"
    ratio, note = salary_overlap(emin or 0, emax or 0, job.salary)
    if ratio is None:
        return 6, [], note
    gaps = ["岗位薪资上限明显低于期望（%s）" % salary_band(job.salary)] if ratio <= 0.3 else []
    return round(10 * ratio), gaps, note


def _language_cert_component(profile, job):
    p = normalize_profile(profile)
    required = requirement_keywords(job)
    req_special = [k for k, v in required.items() if v.get("category") in ("语言", "证书")]
    if not req_special:
        return 4, [], "未要求特定语言/证书"
    have = set(all_skills(p))
    found = find_skills(profile_text(p))
    have |= set(found.keys())
    matched = [x for x in req_special if x in have]
    if len(matched) == len(req_special):
        return 6, [], "语言/证书要求满足"
    if matched:
        return 3, ["缺少部分语言/证书：%s" % "、".join(x for x in req_special if x not in have)], "部分满足"
    return 0, ["缺少语言/证书：%s" % "、".join(req_special)], "不满足"


def _career_component(profile, job):
    p = normalize_profile(profile)
    titles = p["job_search"].get("target_titles") or []
    best = max([similarity(t, job.title) for t in titles] or [0.0])
    goal = p["self_pr"].get("career_goal", "") + " " + p["self_pr"].get("motivation", "")
    if goal and (similarity(goal, job.title) > 0.1 or any(s in goal for s in (job.skills_required or [])[:4])):
        goal_score = 2
    else:
        goal_score = 1 if goal else 0
    if best >= 0.34:
        return 6, "目标岗位与 JD 方向一致"
    if best >= 0.15:
        return 4, "目标岗位与 JD 部分相关"
    return 1 + goal_score, "目标岗位与 JD 方向不一致"


def _preference_component(profile, job):
    p = normalize_profile(profile)
    types = p["job_search"].get("company_types") or []
    industries = p["job_search"].get("industries") or []
    type_score = 4 if (types and job.company_type in types) else (2 if not types or job.company_type == "unknown" else 0)
    if job.industry and industries:
        industry_score = 4 if any(similarity(i, job.industry) > 0.2 for i in industries) else 0
    elif industries:
        industry_score = 2
    else:
        industry_score = 2
    return min(8, type_score + industry_score), []


BENEFIT_TERMS = {"五险一金", "社保", "公积金", "双休", "年假", "加班费"}
BENEFIT_VIOLATIONS = {
    "五险一金": ["不缴社保", "不交社保", "无社保", "没有社保", "社保自理", "不缴公积金", "无公积金"],
    "社保": ["不缴社保", "不交社保", "无社保", "没有社保", "社保自理"],
    "公积金": ["不缴公积金", "无公积金", "没有公积金"],
    "双休": ["单休", "大小周", "996", "做六休一", "六天工作制", "每周工作6天"],
    "年假": ["没有年假", "无年假"],
    "加班费": ["没有加班费", "无加班费", "义务加班"],
}


def _negated(low, probe):
    return any(x in low for x in ("不" + probe, "无" + probe, "无需" + probe,
                                  "不需要" + probe, "不强制" + probe, "没有" + probe))


def _dealbreaker_hits(profile, job):
    """A dealbreaker is violated only by evidence of the bad condition.

    A JD that offers 五险一金 must not be flagged just because the user wrote
    "五险一金" as a requirement. Positive benefit terms are therefore mapped to
    their violation phrases; negative terms are matched directly, with a simple
    negation guard for "不加班"-style text.
    """
    p = normalize_profile(profile)
    terms = (p["constraints"].get("dealbreakers") or []) + (p["preferences"].get("non_negotiables") or [])
    low = norm_text(job.raw_text)
    hits = []
    for term in terms:
        key = norm_text(term)
        if not key:
            continue
        if any(benefit in key for benefit in BENEFIT_TERMS) and not key.startswith(("不", "无")):
            probes = []
            for benefit, violations in BENEFIT_VIOLATIONS.items():
                if benefit in key:
                    probes.extend(violations)
            if any(norm_text(pb) in low for pb in probes):
                hits.append(term)
            continue
        probes = [key]
        if "996" in key:
            probes += ["996", "大小周", "单休"]
        if "外包" in key or "派遣" in key:
            probes += ["外包", "派遣", "驻场"]
        if "加班" in key:
            probes += ["强制加班", "义务加班", "没有加班费", "加班"]
        if "出差" in key:
            probes += ["频繁出差", "长期出差", "出差"]
        for probe in probes:
            probe_n = norm_text(probe)
            if probe_n and probe_n in low and not _negated(low, probe_n):
                hits.append(term)
                break
    return sorted(set(hits))


def match(profile, job):
    p = normalize_profile(profile)
    if not job.id:
        from .util import stable_id
        job.id = stable_id(job.company, job.title, job.raw_text[:500])
    have = profile_skill_set(p)
    required = [s for s in job.skills_required if s]
    preferred = [s for s in job.skills_preferred if s]
    matched_req = [s for s in required if s in have]
    matched_pref = [s for s in preferred if s in have]
    req_ratio = (len(matched_req) / len(required)) if required else None
    pref_ratio = (len(matched_pref) / len(preferred)) if preferred else None
    if required:
        skill_score = 22 * req_ratio
    else:
        skill_score = 18  # neutral when the JD does not state skills
    skill_score += 8 * (pref_ratio if pref_ratio is not None else 0.5)
    skill_score = clamp(skill_score, 0, 30)
    gaps = [s for s in required if s not in have]
    strengths = ["匹配技能：%s" % "、".join(matched_req[:8])] if matched_req else []

    exp_score, exp_gaps, exp_note = _experience_component(p, job)
    gaps += exp_gaps
    edu_base, major_score, edu_gaps, edu_note = _degree_component(p, job)
    major_extra, major_gaps = _major_component(p, job)
    gaps += edu_gaps + major_gaps

    loc_ratio, loc_note = _location_match(p, job)
    loc_score = 6 if loc_ratio is None else round(10 * loc_ratio)
    sal_score, sal_gaps, sal_note = _salary_component(p, job)
    gaps += sal_gaps
    pref_score, _ = _preference_component(p, job)
    lang_score, lang_gaps, lang_note = _language_cert_component(p, job)
    gaps += lang_gaps
    career_score, career_note = _career_component(p, job)

    blockers, warnings = [], []
    if job.red_flags:
        hard_ids = {"fee_any", "training_loan", "pyramid", "overseas_scam", "deposit_contract"}
        hard = [f for f in job.red_flags if f.get("id") in hard_ids]
        if hard:
            blockers.append("招聘真实性红旗：%s" % hard[0].get("label"))
        for flag in job.red_flags:
            if flag not in hard:
                warnings.append("JD 风险信号：%s" % flag.get("label"))
    if job.degree_req and DEGREE_RANK.get(job.degree_req, 0) > max([DEGREE_RANK.get(e.get("degree", ""), 0) for e in p.get("education") or [] if e.get("degree")] or [0]) + 1:
        blockers.append("学历硬性不满足：要求 %s" % job.degree_req)
    if job.years_min is not None and years_experience(p) < job.years_min - 2:
        blockers.append("经验年限差距超过 2 年")
    if loc_ratio is not None and loc_ratio < 0.5 and not p["job_search"].get("relocate_ok"):
        warnings.append("工作地点与期望不一致，且未声明可异地")
    if job.deadline and job.deadline < today_iso():
        warnings.append("岗位截止日期已过：%s" % job.deadline)
    if job.job_type == "public_sector" and p["job_search"].get("type") != "public_sector":
        warnings.append("体制内岗位，考试与政审流程不同于企业招聘")
    for hit in _dealbreaker_hits(p, job):
        blockers.append("命中用户底线：%s" % hit)

    components = {
        "skills": round(skill_score, 1),
        "experience": round(exp_score, 1),
        "education": round(edu_base + major_extra, 1),
        "location": round(loc_score, 1),
        "salary": round(sal_score, 1),
        "preference": round(pref_score, 1),
        "language_cert": round(lang_score, 1),
        "career": round(career_score, 1),
    }
    score = int(round(sum(components.values())))
    score = int(clamp(score, 0, 100))

    known = [bool(job.title), bool(job.company), bool(job.location),
             bool(job.salary.get("min_monthly") or job.salary.get("negotiable")),
             bool(job.degree_req), job.years_min is not None,
             bool(required), bool(job.requirements)]
    job_conf = sum(1 for x in known if x) / len(known)
    from .profile import completeness
    prof_conf = completeness(p)[0] / 100.0
    confidence = int(round(100 * (0.55 * job_conf + 0.45 * prof_conf)))

    if blockers:
        tier = TIER_NO
    elif score >= 82 and confidence >= 55:
        tier = TIER_PRIORITY
    elif score >= 70:
        tier = TIER_GO
    elif score >= 58:
        tier = TIER_CAUTION
    else:
        tier = TIER_NO

    reasons = ["技能覆盖 %d/%d" % (len(matched_req), len(required)) if required else "JD 未列明技能要求",
               exp_note, edu_note, loc_note, sal_note, lang_note, career_note]
    recommendations = []
    if gaps:
        recommendations.append("简历与面试前补强：%s" % "、".join(gaps[:6]))
    if job.warnings:
        recommendations.append("投递前确认：%s" % "、".join(w.get("label", "") for w in job.warnings[:4]))
    if blockers:
        recommendations.append("存在硬伤，建议先澄清或放弃：" + "；".join(blockers))
    if confidence < 60:
        recommendations.append("岗位/画像信息不足，分数仅作初筛参考")
    if not recommendations:
        recommendations.append("可投递；按 JD 关键词定制简历并准备匹配项目的故事")

    result = {
        "job_id": job.id,
        "job_title": job.title,
        "company": job.company,
        "score": score,
        "tier": tier,
        "confidence": confidence,
        "components": components,
        "weights": dict(WEIGHTS),
        "blockers": blockers,
        "warnings": warnings,
        "gaps": gaps,
        "strengths": strengths,
        "recommendations": recommendations,
        "reasons": reasons,
        "matched_required": matched_req,
        "matched_preferred": matched_pref,
        "salary_band": salary_band(job.salary),
        "location": job.location,
        "job_type": job.job_type,
    }
    return result


def rank(profile, jobs):
    results = [match(profile, job) for job in jobs]
    results.sort(key=lambda r: (r["score"], r["confidence"]), reverse=True)
    return results


# LOGGING_AND_COMMENTS_DECISIONS
# pure scoring, no logging. Weights and confidence formula are intentionally
# explicit and documented in the match report so users can audit a number.
