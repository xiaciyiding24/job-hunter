# -*- coding: utf-8 -*-
"""Candidate profile: schema, completeness, validation, merge and text views."""
from __future__ import annotations

import copy
import datetime as _dt
import re

from .util import (compact, load_json, norm_text, now_iso, parse_date, save_json,
                   today_iso, unique, years_between)

DEGREES = ["不限", "高中", "中专", "大专", "本科", "硕士", "博士", "MBA", "其他"]
JOB_TYPES = ["campus", "experienced", "intern", "public_sector", "part_time", "freelance"]
JOB_TYPE_LABELS = {
    "campus": "校园招聘", "experienced": "社会招聘", "intern": "实习",
    "public_sector": "公务员/事业单位", "part_time": "兼职", "freelance": "自由职业",
}


def empty_profile():
    return {
        "basic": {
            "name": "", "gender": "", "birthday": "", "phone": "", "email": "",
            "city": "", "hukou": "", "address": "", "political_status": "",
            "marital_status": "", "ethnicity": "", "nationality": "中国", "id_number": "",
            "links": {"linkedin": "", "github": "", "portfolio": ""},
        },
        "job_search": {
            "type": "experienced", "target_titles": [], "industries": [],
            "company_types": [], "locations": [], "salary_min": 0, "salary_max": 0,
            "salary_months": 12, "remote_ok": False, "relocate_ok": False,
            "availability": "", "channel": "", "referral": "",
        },
        "education": [],
        "experiences": [],
        "internships": [],
        "projects": [],
        "skills": {"technical": [], "tools": [], "languages": [],
                   "certificates": [], "soft": []},
        "preferences": {"work_mode": "", "overtime": "", "culture": "",
                        "management": "", "commute_minutes": 0, "travel": "",
                        "non_negotiables": []},
        "self_pr": {"strengths": [], "weaknesses": [], "career_goal": "",
                    "motivation": ""},
        "resume": {"path": "", "cover_letter": "", "template": "professional"},
        "constraints": {"dealbreakers": [], "notes": ""},
        "meta": {"created_at": now_iso(), "updated_at": now_iso(), "version": 1},
    }


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    if isinstance(value, list):
        return value
    if value in (None, ""):
        return []
    return [value]


def normalize_profile(data):
    """Fill missing keys without dropping user data."""
    base = empty_profile()
    data = _dict(data)
    for key, default in base.items():
        if key not in data or data[key] is None:
            data[key] = default
        elif isinstance(default, dict) and isinstance(data[key], dict):
            for sub, sub_default in default.items():
                if sub not in data[key] or data[key][sub] is None:
                    data[key][sub] = copy.deepcopy(sub_default)
        elif isinstance(default, list) and not isinstance(data[key], list):
            data[key] = _list(data[key])
    for key in ("education", "experiences", "internships", "projects"):
        if not isinstance(data[key], list):
            data[key] = []
        cleaned = []
        for item in data[key]:
            if isinstance(item, dict):
                cleaned.append(item)
        data[key] = cleaned
    for key in ("technical", "tools", "languages", "certificates", "soft"):
        data["skills"][key] = [compact(x) for x in _list(data["skills"].get(key)) if compact(x)]
    for key in ("target_titles", "industries", "company_types", "locations"):
        data["job_search"][key] = unique([compact(x) for x in _list(data["job_search"].get(key)) if compact(x)])
    for key in ("strengths", "weaknesses"):
        data["self_pr"][key] = [compact(x) for x in _list(data["self_pr"].get(key)) if compact(x)]
    data["preferences"]["non_negotiables"] = [compact(x) for x in _list(data["preferences"].get("non_negotiables")) if compact(x)]
    data["constraints"]["dealbreakers"] = [compact(x) for x in _list(data["constraints"].get("dealbreakers")) if compact(x)]
    return data


def load_profile(path):
    return normalize_profile(load_json(path, {}))


def save_profile(path, profile):
    profile = normalize_profile(profile)
    profile.setdefault("meta", {})["updated_at"] = now_iso()
    return save_json(path, profile)


def _deep_merge(base, patch):
    out = copy.deepcopy(base)
    for key, value in patch.items():
        if value is None:
            continue
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def merge_profile(base, patch):
    """Deep-merge a patch. Lists in the patch replace base lists."""
    base = normalize_profile(base)
    patch = _dict(patch)
    return normalize_profile(_deep_merge(base, patch))


def _basic_complete(profile):
    b = profile["basic"]
    fields = [b.get("name"), b.get("phone"), b.get("email"), b.get("city")]
    return sum(1 for x in fields if compact(x))


def _education_score(profile):
    edu = profile.get("education") or []
    if not edu:
        return 0.0
    best = 0.0
    for item in edu:
        parts = [item.get("school"), item.get("major"), item.get("degree"),
                 item.get("start"), item.get("end")]
        best = max(best, sum(1 for x in parts if compact(x)) / len(parts))
    return best


def _experience_score(profile):
    exp = profile.get("experiences") or []
    intern = profile.get("internships") or []
    projects = profile.get("projects") or []
    rows = exp or intern or projects
    if not rows:
        return 0.0
    best = 0.0
    for item in rows:
        parts = [item.get("company") or item.get("name"), item.get("title") or item.get("role"),
                 item.get("start"), item.get("end")]
        detail = item.get("achievements") or item.get("responsibilities") or [item.get("description")]
        filled = sum(1 for x in parts if compact(x))
        if any(compact(x) for x in detail):
            filled += 1
        best = max(best, filled / (len(parts) + 1))
    return best


def completeness(profile):
    """Return (percent, missing list) with weighted sections."""
    p = normalize_profile(profile)
    scores = {
        "基本信息": (_basic_complete(p) / 4) * 12,
        "求职意向": (sum(1 for x in (p["job_search"].get("target_titles"),
                                   p["job_search"].get("locations"),
                                   p["job_search"].get("salary_min"),
                                   p["job_search"].get("type")) if x) / 4) * 12,
        "教育经历": _education_score(p) * 16,
        "经历/项目": _experience_score(p) * 24,
        "技能证书": (sum(1 for k in ("technical", "tools", "languages", "certificates")
                        if p["skills"].get(k)) / 4) * 16,
        "自我认知": (sum(1 for x in (p["self_pr"].get("strengths"),
                                    p["self_pr"].get("career_goal"),
                                    p["self_pr"].get("motivation")) if x) / 3) * 10,
        "偏好约束": (sum(1 for x in (p["preferences"].get("work_mode"),
                                    p["preferences"].get("overtime"),
                                    p["preferences"].get("non_negotiables"),
                                    p["constraints"].get("dealbreakers")) if x) / 4) * 6,
        "简历资产": (1 if p["resume"].get("path") or p["resume"].get("cover_letter") else 0) * 4,
    }
    total = int(round(sum(scores.values())))
    missing = []
    if _basic_complete(p) < 4:
        missing.append("基本信息：姓名/手机/邮箱/现居城市")
    if not p["job_search"].get("target_titles"):
        missing.append("求职意向：目标岗位")
    if not p["job_search"].get("locations"):
        missing.append("求职意向：目标城市")
    if not p["job_search"].get("salary_min") and not p["job_search"].get("salary_max"):
        missing.append("求职意向：期望薪资")
    if not p.get("education"):
        missing.append("教育经历")
    if not (p.get("experiences") or p.get("internships") or p.get("projects")):
        missing.append("经历/实习/项目（校招可用项目替代）")
    if not any(p["skills"].get(k) for k in ("technical", "tools", "languages", "certificates")):
        missing.append("技能/证书")
    if not p["self_pr"].get("strengths"):
        missing.append("自我评价/优势")
    return min(total, 100), missing


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[+\d][\d\s\-()]{6,20}$")


def validate_profile(profile):
    """Return {'errors': [...], 'warnings': [...]}. Errors block final delivery."""
    p = normalize_profile(profile)
    errors, warnings = [], []
    b = p["basic"]
    if not compact(b.get("name")):
        errors.append("缺少姓名")
    if b.get("email") and not EMAIL_RE.match(str(b.get("email"))):
        errors.append("邮箱格式不正确")
    if b.get("phone") and not PHONE_RE.match(str(b.get("phone"))):
        warnings.append("手机号格式可疑，请核对")
    if not b.get("phone") and not b.get("email"):
        errors.append("至少需要一个有效联系方式（手机或邮箱）")
    js = p["job_search"]
    smin, smax = js.get("salary_min"), js.get("salary_max")
    try:
        smin = float(smin or 0)
        smax = float(smax or 0)
    except (TypeError, ValueError):
        errors.append("期望薪资必须是数字")
        smin = smax = 0
    if smin and smax and smin > smax:
        errors.append("期望薪资下限大于上限")
    if js.get("type") not in JOB_TYPES:
        warnings.append("求职类型不在建议枚举中：%s" % js.get("type"))
    for i, edu in enumerate(p["education"], 1):
        sy, _ = parse_date(edu.get("start"))
        ey, _ = parse_date(edu.get("end"))
        if sy and ey and sy > ey:
            errors.append("第 %d 段教育经历开始时间晚于结束时间" % i)
        if edu.get("degree") and edu["degree"] not in DEGREES:
            warnings.append("第 %d 段学历值非常见枚举：%s" % (i, edu["degree"]))
    for i, exp in enumerate(p["experiences"], 1):
        sy, _ = parse_date(exp.get("start"))
        ey, _ = parse_date(exp.get("end"))
        if sy and ey and sy > ey:
            errors.append("第 %d 段工作经历开始时间晚于结束时间" % i)
        if not compact(exp.get("company")):
            warnings.append("第 %d 段工作经历缺公司名" % i)
    if p["job_search"].get("type") == "campus" and p.get("experiences"):
        warnings.append("求职类型为校招但存在正式工作经历，确认是否按社招投递")
    return {"errors": errors, "warnings": warnings}


def _rows(profile, keys=("experiences", "internships", "projects")):
    out = []
    for key in keys:
        for item in profile.get(key) or []:
            if isinstance(item, dict):
                out.append(item)
    return out


def years_experience(profile):
    """Union of full-time experience month ranges; internships count at 50%.

    An empty end date means "still there" and is capped at the current month;
    the sentinel must never reach the sum or tenure explodes.
    """
    p = normalize_profile(profile)
    now = _dt.date.today()
    now_idx = now.year * 12 + now.month - 1
    intervals = []
    for item in p.get("experiences") or []:
        sy, sm = parse_date(item.get("start"))
        ey, em = parse_date(item.get("end"))
        if sy:
            start = sy * 12 + (sm or 1) - 1
            end = (ey * 12 + (em or 12) - 1) if ey else now_idx
            intervals.append((start, max(start, end)))
    full_months = _merged_months(intervals)
    intern_intervals = []
    for item in p.get("internships") or []:
        sy, sm = parse_date(item.get("start"))
        ey, em = parse_date(item.get("end"))
        if sy:
            start = sy * 12 + (sm or 1) - 1
            end = (ey * 12 + (em or 12) - 1) if ey else now_idx
            intern_intervals.append((start, max(start, end)))
    intern_months = _merged_months(intern_intervals) * 0.5
    return round((full_months + intern_months) / 12.0, 1)


def _merged_months(intervals):
    if not intervals:
        return 0
    intervals = sorted(intervals)
    total = 0
    cur_start, cur_end = intervals[0]
    for start, end in intervals[1:]:
        if start <= cur_end:
            cur_end = max(cur_end, end)
        else:
            total += max(0, cur_end - cur_start)
            cur_start, cur_end = start, end
    total += max(0, cur_end - cur_start)
    return total


def all_skills(profile):
    p = normalize_profile(profile)
    skills = []
    for key in ("technical", "tools", "languages", "certificates", "soft"):
        skills.extend(p["skills"].get(key) or [])
    return unique(skills)


def expected_annual(profile):
    p = normalize_profile(profile)
    js = p["job_search"]
    months = js.get("salary_months") or 12
    try:
        months = int(months)
    except (TypeError, ValueError):
        months = 12
    smin = float(js.get("salary_min") or 0) * months
    smax = float(js.get("salary_max") or 0) * months
    return int(smin), int(smax)


def profile_text(profile):
    p = normalize_profile(profile)
    parts = [p["basic"].get("city", ""), p["basic"].get("hukou", "")]
    parts.extend(p["job_search"].get("target_titles") or [])
    parts.extend(p["job_search"].get("industries") or [])
    parts.extend(all_skills(p))
    for edu in p.get("education") or []:
        parts.extend([edu.get("school", ""), edu.get("major", ""), edu.get("degree", "")])
    for item in _rows(p):
        parts.extend([item.get("company", ""), item.get("name", ""),
                      item.get("title", ""), item.get("role", ""),
                      item.get("description", "")])
        parts.extend(item.get("responsibilities") or [])
        parts.extend(item.get("achievements") or [])
    parts.extend(p["self_pr"].get("strengths") or [])
    parts.append(p["self_pr"].get("career_goal", ""))
    return norm_text(" ".join(str(x) for x in parts if x))


def summary(profile):
    p = normalize_profile(profile)
    years = years_experience(p)
    edu = (p.get("education") or [{}])[0]
    titles = "、".join(p["job_search"].get("target_titles") or []) or "未填写目标岗位"
    cities = "、".join(p["job_search"].get("locations") or []) or "未填写城市"
    smin, smax = expected_annual(p)
    salary = "面议" if not (smin or smax) else "%d-%d万/年" % (round(smin / 10000), round(smax / 10000))
    return {
        "name": p["basic"].get("name") or "（未填写姓名）",
        "years": years,
        "degree": edu.get("degree", ""),
        "school": edu.get("school", ""),
        "major": edu.get("major", ""),
        "target": titles,
        "cities": cities,
        "salary": salary,
        "job_type": JOB_TYPE_LABELS.get(p["job_search"].get("type"), p["job_search"].get("type")),
        "skills": all_skills(p),
        "completeness": completeness(p)[0],
    }


def redacted(profile):
    p = normalize_profile(profile)
    out = copy.deepcopy(p)
    for key in ("id_number", "address", "hukou", "political_status", "birthday",
                "marital_status", "ethnicity"):
        out["basic"][key] = "***" if out["basic"].get(key) else ""
    out["basic"]["phone"] = re.sub(r"(\d{3})\d{4}(\d{4})", r"\1****\2", str(out["basic"].get("phone", "")))
    return out


def sample_profile(kind="experienced"):
    """Clearly fictional demo data used by --demo and examples."""
    base = empty_profile()
    base["basic"].update({
        "name": "林晓", "gender": "女", "birthday": "1996-04", "phone": "13800000000",
        "email": "linxiao@example.com", "city": "上海", "hukou": "江苏南京",
        "political_status": "群众", "links": {"linkedin": "", "github": "", "portfolio": ""},
    })
    base["job_search"].update({
        "type": kind, "target_titles": ["产品经理", "数据分析师"],
        "industries": ["互联网", "企业服务"], "company_types": ["private", "foreign"],
        "locations": ["上海", "杭州"], "salary_min": 18000, "salary_max": 25000,
        "salary_months": 14, "remote_ok": True, "relocate_ok": False,
        "availability": "一个月内", "channel": "内推",
    })
    base["education"] = [{
        "school": "华东理工大学", "degree": "本科", "major": "信息管理与信息系统",
        "start": "2014-09", "end": "2018-06", "gpa": "3.6/4.0",
        "honors": ["校级奖学金"], "courses": ["数据库", "统计学"],
    }]
    base["experiences"] = [{
        "company": "示例科技有限公司", "title": "产品经理", "start": "2021-03",
        "end": "至今", "location": "上海", "industry": "企业服务",
        "company_type": "private",
        "responsibilities": ["负责 B 端客户管理模块的需求分析与迭代", "协调设计、研发、测试推进版本上线"],
        "achievements": ["将客户配置流程从 6 步压缩到 3 步，试用转付费率提升 8%（示例数据）"],
    }, {
        "company": "示例数据服务公司", "title": "数据分析师", "start": "2018-07",
        "end": "2021-02", "location": "南京", "industry": "互联网",
        "company_type": "private",
        "responsibilities": ["搭建核心业务指标看板", "输出周度经营分析"],
        "achievements": ["把月度报表产出时间从 3 天缩短到 4 小时（示例数据）"],
    }]
    base["internships"] = []
    base["projects"] = [{
        "name": "示例 CRM 重构", "role": "产品负责人", "start": "2023-04",
        "end": "2023-10", "description": "重构客户管理模块的信息架构与权限体系",
        "achievements": ["上线后工单量下降 20%（示例数据）"], "link": "",
    }]
    base["skills"].update({
        "technical": ["SQL", "Python", "数据分析", "需求分析", "Axure"],
        "tools": ["Excel", "Tableau", "Figma", "Jira"],
        "languages": ["英语 CET-6"],
        "certificates": ["PMP"],
        "soft": ["跨团队沟通", "结构化表达"],
    })
    base["preferences"].update({
        "work_mode": "混合办公", "overtime": "可接受阶段性加班，不接受长期 996",
        "culture": "重视用户与数据", "management": "授权型", "commute_minutes": 60,
        "travel": "可接受偶尔出差", "non_negotiables": ["双休", "五险一金"],
    })
    base["self_pr"].update({
        "strengths": ["能把模糊需求拆成可交付的版本计划", "数据与业务之间能双向翻译"],
        "weaknesses": ["公开表达偏谨慎，正在通过主持评审改进"],
        "career_goal": "三年内成为能独立负责一条 B 端产品线的产品经理",
        "motivation": "希望在企业服务领域做深",
    })
    base["constraints"] = {"dealbreakers": ["长期 996", "不缴社保"], "notes": "示例数据，仅用于演示"}
    if kind == "campus":
        base["basic"]["birthday"] = "2002-06"
        base["job_search"]["type"] = "campus"
        base["experiences"] = []
        base["internships"] = [{
            "company": "示例互联网公司", "title": "产品实习生", "start": "2023-07",
            "end": "2023-12", "location": "上海", "industry": "互联网",
            "responsibilities": ["协助整理用户反馈与竞品资料", "跟进小功能上线验收"],
            "achievements": ["整理 200+ 条反馈并产出优先级清单（示例数据）"],
        }]
        base["education"][0]["end"] = "2024-06"
        base["job_search"]["salary_min"] = 8000
        base["job_search"]["salary_max"] = 12000
        base["job_search"]["salary_months"] = 12
    return normalize_profile(base)


def touch_meta(profile):
    p = normalize_profile(profile)
    p["meta"]["updated_at"] = now_iso()
    p["meta"].setdefault("created_at", today_iso())
    return p


# LOGGING_AND_COMMENTS_DECISIONS
# no logging in library code. Completeness weights are deliberately explicit and
# sum to 100; changing them changes the "profile ready" gate, so tests pin them.
