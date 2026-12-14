# -*- coding: utf-8 -*-
"""Web application forms: field matching, fill plans, consent and verification.

The module never touches a browser by itself. It produces a deterministic plan
that the agent executes step by step, and it refuses to include sensitive values
unless the user granted consent for those exact keys.
"""
from __future__ import annotations

import re
from pathlib import Path

from .profile import JOB_TYPE_LABELS, expected_annual, normalize_profile
from .util import data_dir, load_json, norm_key, norm_text, parse_date, compact

_CATALOG = None

PLATFORM_HOSTS = {
    "beisen": ("zhiye.com", "beisen.com", "italent"),
    "moka": ("mokahr.com", "moka.com"),
    "dayee": ("dayee.com",),
    "zhaopin": ("zhaopin.com",),
    "51job": ("51job.com", "51jobcdn.com"),
    "liepin": ("liepin.com",),
    "boss": ("zhipin.com",),
    "workday": ("myworkdayjobs.com", "workday.com", "wd1.myworkday"),
    "taleo": ("taleo.net", "tbe.taleo.net"),
    "successfactors": ("successfactors.com", "sapsf.com", "sapsf.eu"),
    "greenhouse": ("greenhouse.io", "boards.greenhouse.io"),
    "lever": ("lever.co", "jobs.lever.co"),
    "icims": ("icims.com",),
    "smartrecruiters": ("smartrecruiters.com", "jobs.smartrecruiters.com"),
    "feishu": ("feishu.cn", "people.feishu.cn", "jobs.feishu.cn"),
    "jobvite": ("jobvite.com",),
    "recruitee": ("recruitee.com",),
    "bamboohr": ("bamboohr.com",),
}

ACTION_LABELS = {
    "fill": "自动填写",
    "select": "选择选项",
    "upload": "上传附件",
    "leave_blank": "留空",
    "ask_user": "需用户确认",
    "skip": "跳过",
}


def catalog():
    global _CATALOG
    if _CATALOG is None:
        _CATALOG = load_json(data_dir() / "ats_platforms.json", {}) or {}
    return _CATALOG


def canonical_fields():
    return catalog().get("fields", [])


def sensitive_keys():
    return list(catalog().get("sensitive_keys", []))


def submission_policy():
    return list(catalog().get("submission_policy", []))


def platform_for_url(url):
    """Return catalog platform info plus id for a URL, else None."""
    raw = norm_text(url).lower()
    if not raw:
        return None
    host = re.sub(r"^[a-z]+://", "", raw).split("/")[0]
    for pid, needles in PLATFORM_HOSTS.items():
        if any(n in host for n in needles):
            info = dict((catalog().get("platforms") or {}).get(pid) or {})
            info["id"] = pid
            info.setdefault("name", pid)
            return info
    return None


def _education(profile):
    edu = profile.get("education") or []
    for item in edu:
        if compact(item.get("school")):
            return item
    return edu[0] if edu else {}


def _experience(profile):
    exp = profile.get("experiences") or []
    return exp[0] if exp else {}


def _fmt_date(value, keep_day=False):
    year, month = parse_date(value)
    if not year:
        return compact(value)
    text = "%04d-%02d" % (year, month or 1)
    if keep_day and re.match(r"^\d{4}-\d{1,2}-\d{1,2}$", compact(value)):
        text = compact(value)
    return text


def _join(items, sep="、"):
    if isinstance(items, (list, tuple)):
        return sep.join(compact(x) for x in items if compact(x))
    return compact(items)


def value_for(key, profile, job=None):
    """Return the candidate value for a canonical form key (string)."""
    p = normalize_profile(profile)
    b = p["basic"]
    js = p["job_search"]
    edu = _education(p)
    exp = _experience(p)
    links = b.get("links") or {}
    if key == "name":
        return compact(b.get("name"))
    if key == "gender":
        return compact(b.get("gender"))
    if key == "ethnicity":
        return compact(b.get("ethnicity"))
    if key == "birthday":
        return _fmt_date(b.get("birthday"), keep_day=True)
    if key == "phone":
        return compact(b.get("phone"))
    if key == "email":
        return compact(b.get("email"))
    if key == "city":
        return compact(b.get("city"))
    if key == "hukou":
        return compact(b.get("hukou"))
    if key == "address":
        return compact(b.get("address"))
    if key == "political_status":
        return compact(b.get("political_status"))
    if key == "marital_status":
        return compact(b.get("marital_status"))
    if key == "id_number":
        return compact(b.get("id_number"))
    if key == "nationality":
        return compact(b.get("nationality"))
    if key == "target_title":
        if job and compact(job.get("title")):
            return compact(job.get("title"))
        return _join(js.get("target_titles"))
    if key == "expected_city":
        if job and compact(job.get("location")):
            return compact(job.get("location"))
        return _join(js.get("locations"))
    if key == "expected_salary":
        lo, hi = expected_annual(p)
        months = js.get("salary_months") or 12
        if lo or hi:
            return "%d-%d元/月·%d薪（年约%d-%d万）" % (
                round(lo / months), round(hi / months), months,
                round(lo / 10000), round(hi / 10000))
        return "面议"
    if key == "availability":
        return compact(js.get("availability"))
    if key == "job_type":
        return JOB_TYPE_LABELS.get(js.get("type"), compact(js.get("type")))
    if key == "school":
        return compact(edu.get("school"))
    if key == "major":
        return compact(edu.get("major"))
    if key == "degree":
        return compact(edu.get("degree"))
    if key == "education_start":
        return _fmt_date(edu.get("start"))
    if key == "education_end":
        return _fmt_date(edu.get("end"))
    if key == "gpa":
        return compact(edu.get("gpa"))
    if key == "company":
        return compact(exp.get("company"))
    if key == "work_title":
        return compact(exp.get("title"))
    if key == "work_start":
        return _fmt_date(exp.get("start"))
    if key == "work_end":
        return _fmt_date(exp.get("end"))
    if key == "work_desc":
        lines = []
        lines.extend(compact(x) for x in exp.get("responsibilities") or [] if compact(x))
        lines.extend(compact(x) for x in exp.get("achievements") or [] if compact(x))
        return "\n".join(lines)
    if key in ("current_company", "current_title"):
        current = next((x for x in p.get("experiences") or []
                        if not compact(x.get("end")) or "至今" in compact(x.get("end"))),
                       exp)
        return compact(current.get("company" if key == "current_company" else "title"))
    if key == "notice_period":
        return compact(js.get("availability"))
    if key == "project_experience":
        rows = []
        for item in p.get("projects") or []:
            head = " · ".join(x for x in (compact(item.get("name")),
                                          compact(item.get("role"))) if x)
            detail = "；".join(compact(x) for x in (item.get("achievements") or [])
                              if compact(x))
            desc = compact(item.get("description"))
            text = "：".join(x for x in (head, desc or detail) if x)
            if text:
                rows.append(text)
        return "\n".join(rows)
    if key == "language_level":
        return _join(p["skills"].get("languages"))
    if key in ("wechat", "current_salary", "criminal_record"):
        return ""
    if key == "skills":
        return _join([x for k in ("technical", "tools", "soft") for x in p["skills"].get(k) or []])
    if key == "certificates":
        return _join(p["skills"].get("certificates"))
    if key == "languages":
        return _join(p["skills"].get("languages"))
    if key == "self_evaluation":
        strengths = _join(p["self_pr"].get("strengths"), "；")
        goal = compact(p["self_pr"].get("career_goal"))
        return "；".join(x for x in (strengths, goal) if x)
    if key == "career_goal":
        return compact(p["self_pr"].get("career_goal"))
    if key == "resume_file":
        return compact(p["resume"].get("path"))
    if key == "cover_letter":
        return compact(p["resume"].get("cover_letter"))
    if key == "portfolio":
        return compact(links.get("portfolio") or links.get("github") or links.get("linkedin"))
    if key == "referral":
        return compact(js.get("referral"))
    if key == "source_channel":
        return compact(js.get("channel"))
    return ""


def _label_text(field):
    parts = [field.get("label"), field.get("placeholder"), field.get("name"),
             field.get("id"), field.get("aria_label")]
    return norm_text(" ".join(str(x) for x in parts if x))


def _alias_hit(text, alias):
    alias_n = norm_text(alias)
    if not alias_n:
        return 0
    if text == alias_n:
        return 100
    if re.search(r"(?:^|[^a-z0-9])%s(?:$|[^a-z0-9])" % re.escape(alias_n), text):
        return 90 if len(alias_n) >= 3 else 82
    if alias_n in text:
        return 70 if len(alias_n) >= 2 else 55
    return 0


def match_field(field, used_keys=None):
    """Match a DOM field descriptor to a canonical key.

    Returns {'key','confidence','alias'} or None. Confidence is a label score
    adjusted by input type; ties are resolved by order in the catalog.
    """
    used_keys = set(used_keys or [])
    text = _label_text(field)
    if not text:
        return None
    ftype = norm_text(field.get("type")).lower()
    best = None
    for spec in canonical_fields():
        score = max((_alias_hit(text, a) for a in spec.get("aliases", [])), default=0)
        if not score:
            continue
        if spec.get("type") == ftype:
            score += 8
        elif spec.get("type") in ("text", "textarea") and ftype in ("text", "textarea", ""):
            score += 4
        if spec.get("key") in used_keys:
            score -= 45
        if best is None or score > best["confidence"]:
            best = {"key": spec["key"], "confidence": min(score, 99), "alias": spec.get("label")}
    if best and best["confidence"] < 55:
        return None
    return best


def _option_value(field, value):
    options = field.get("options") or []
    labels = []
    for opt in options:
        if isinstance(opt, dict):
            labels.append(compact(opt.get("label") or opt.get("value")))
        else:
            labels.append(compact(opt))
    if not labels or not value:
        return value, None
    target = norm_key(value)
    for label in labels:
        if norm_key(label) and (norm_key(label) in target or target in norm_key(label)):
            return label, label
    return value, None


def build_fill_plan(profile, form_fields, consent=None, job=None, url="", platform=None):
    """Build a step-by-step fill plan. Never includes unconsented sensitive data."""
    p = normalize_profile(profile)
    consent = set(consent or [])
    sens = set(sensitive_keys())
    plat = platform or platform_for_url(url)
    used = set()
    items, unknown = [], []
    for idx, field in enumerate(form_fields or []):
        selector = compact(field.get("selector") or field.get("name") or field.get("id")) or "field[%d]" % idx
        label = compact(field.get("label") or field.get("placeholder") or field.get("name") or selector)
        matched = match_field(field, used)
        item = {
            "selector": selector,
            "label": label,
            "type": norm_text(field.get("type")).lower() or "text",
            "required": bool(field.get("required")),
            "key": matched["key"] if matched else "",
            "confidence": matched["confidence"] if matched else 0,
            "sensitive": bool(matched and matched["key"] in sens),
            "value": "",
            "action": "ask_user",
            "reason": "",
            "options": [compact(o.get("label") or o.get("value")) if isinstance(o, dict) else compact(o)
                        for o in field.get("options") or []],
        }
        if not matched:
            item["reason"] = "未匹配到字段字典，需确认是否填写"
            unknown.append(item)
            items.append(item)
            continue
        used.add(matched["key"])
        value = value_for(matched["key"], p, job)
        if item["sensitive"] and matched["key"] not in consent:
            item["reason"] = "敏感字段，需用户逐项同意后才填"
            item["value"] = ""
            items.append(item)
            continue
        if not value:
            item["action"] = "leave_blank"
            item["reason"] = "用户档案未提供该信息，留空并请用户补充"
            items.append(item)
            continue
        if item["type"] in ("select", "radio", "checkbox"):
            chosen, opt_label = _option_value(field, value)
            item["value"] = chosen
            item["action"] = "select"
            item["reason"] = "按选项匹配到「%s」" % opt_label if opt_label else "按档案值选择；若无匹配项请人工确认"
            if not opt_label:
                item["action"] = "ask_user"
            items.append(item)
            continue
        if item["type"] == "file":
            exists = Path(value).expanduser().is_file()
            item["value"] = value if exists else ""
            item["action"] = "upload" if exists else "ask_user"
            item["reason"] = "上传本地文件：%s" % value if exists else "附件路径不存在或尚未生成，需先生成简历"
            items.append(item)
            continue
        item["value"] = value
        item["action"] = "fill"
        item["reason"] = "来自档案 %s" % matched["key"]
        items.append(item)

    planned = [x for x in items if x["action"] in ("fill", "select", "upload")]
    pending = [x for x in items if x["action"] == "ask_user"]
    blanks = [x for x in items if x["action"] == "leave_blank"]
    return {
        "platform": plat or {},
        "policy": submission_policy(),
        "fields": items,
        "filled": len(planned),
        "needs_user": pending,
        "blank": blanks,
        "unknown": unknown,
        "counts": {"total": len(items), "fill": len(planned),
                   "ask": len(pending), "blank": len(blanks)},
        "submit_rule": "填写完成后先向用户展示摘要；最终提交按钮只能由用户本人点击。",
        "next_step": "逐项执行 fill/select/upload，遇到验证码、短信码、登录、最终提交即暂停并告知用户。",
    }


def render_plan(plan):
    """Markdown plan for the chat, grouped so the user can confirm quickly."""
    lines = ["## 网申填写计划", ""]
    plat = plan.get("platform") or {}
    if plat.get("name"):
        lines.append("- 平台：%s%s" % (plat["name"], "（%s）" % "、".join(plat.get("scope") or []) if plat.get("scope") else ""))
    counts = plan.get("counts") or {}
    lines.append("- 字段：共 %d，自动 %d，待确认 %d，留空 %d" % (
        counts.get("total", 0), counts.get("fill", 0), counts.get("ask", 0), counts.get("blank", 0)))
    lines.append("")
    labels = ACTION_LABELS
    for group, title in (("fields", "逐项明细"),):
        rows = [x for x in plan.get(group) or [] if x["action"] in ("fill", "select", "upload")]
        if rows:
            lines.append("### %s" % title)
            lines.append("")
            lines.append("| 字段 | 值 | 动作 | 置信度 |")
            lines.append("| --- | --- | --- | --- |")
            for item in rows:
                value = item["value"].replace("\n", " / ")
                if len(value) > 60:
                    value = value[:57] + "…"
                lines.append("| %s | %s | %s | %d |" % (
                    item["label"].replace("|", "/"), value.replace("|", "/"),
                    labels.get(item["action"], item["action"]), item["confidence"]))
            lines.append("")
    if plan.get("needs_user"):
        lines.append("### 需要你确认或补充")
        lines.append("")
        for item in plan["needs_user"]:
            lines.append("- %s：%s" % (item["label"], item["reason"]))
        lines.append("")
    if plan.get("blank"):
        lines.append("### 将留空")
        lines.append("")
        lines.append("、".join(x["label"] for x in plan["blank"]))
        lines.append("")
    lines.append("> %s" % plan.get("submit_rule", ""))
    return "\n".join(lines).strip() + "\n"


def verify_report(plan, observed):
    """Compare a post-fill snapshot with the plan.

    `observed` maps selector -> value read back from the page. Returns a report
    that separates confirmed, mismatched and still-empty fields.
    """
    observed = observed or {}
    confirmed, mismatched, missing = [], [], []
    for item in plan.get("fields") or []:
        if item["action"] not in ("fill", "select", "upload"):
            continue
        sel = item["selector"]
        seen = observed.get(sel)
        if seen is None:
            missing.append(item)
        elif norm_key(seen) == norm_key(item["value"]):
            confirmed.append(item)
        else:
            mismatched.append({"field": item, "observed": seen})
    ok = not mismatched and not missing
    return {
        "ok": ok,
        "confirmed": len(confirmed),
        "mismatched": mismatched,
        "missing": missing,
        "message": ("页面回读与计划一致，共 %d 项。" % len(confirmed)) if ok else
                   ("有 %d 项被页面改写、%d 项未回读到，需人工核对。" % (len(mismatched), len(missing))),
    }


def consent_list(plan):
    return [
        {"key": x["key"], "label": x["label"]}
        for x in plan.get("fields") or [] if x.get("sensitive")
    ]


# LOGGING_AND_COMMENTS_DECISIONS
# no logging: plan generation may contain personal data and must not leak to stdout
# logs. Sensitive fields are withheld by default; the only path to include them is
# an explicit per-key consent list passed by the caller. Option matching prefers
# contains over fuzzy edit distance so a wrong option is never silently chosen.
