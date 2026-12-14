# -*- coding: utf-8 -*-
"""Search planning: turn a profile into platform links and web-search queries."""
from __future__ import annotations

import urllib.parse

from .profile import JOB_TYPE_LABELS, normalize_profile
from .util import compact, data_dir, load_json, unique

_PLATFORMS = None


def all_platforms():
    global _PLATFORMS
    if _PLATFORMS is None:
        data = load_json(data_dir() / "platforms.json", {}) or {}
        _PLATFORMS = data.get("platforms") or []
    return _PLATFORMS


def platforms_for(job_type="experienced", category=None):
    out = []
    for item in all_platforms():
        scope = item.get("scope") or []
        if job_type == "campus" and "campus" not in scope and "intern" not in scope:
            continue
        if job_type == "experienced" and "social" not in scope:
            continue
        if job_type == "intern" and "intern" not in scope:
            continue
        if job_type == "public_sector" and "public_sector" not in scope:
            continue
        if category and item.get("category") != category:
            continue
        out.append(item)
    return out


def _quote(text):
    return urllib.parse.quote_plus(text)


def _keyword_clusters(profile):
    p = normalize_profile(profile)
    js = p["job_search"]
    titles = unique(js.get("target_titles") or []) or ["目标岗位"]
    cities = unique(js.get("locations") or []) or [p["basic"].get("city") or ""]
    cities = [c for c in cities if c]
    industries = unique(js.get("industries") or [])
    skills = [s for s in (p["skills"].get("technical") or []) + (p["skills"].get("tools") or [])][:6]
    return titles, cities, industries, skills


def build_search_plan(profile, job_type=None, max_queries=14):
    p = normalize_profile(profile)
    jt = job_type or p["job_search"].get("type") or "experienced"
    titles, cities, industries, skills = _keyword_clusters(p)
    city_text = " ".join(cities)
    company_types = unique(p["job_search"].get("company_types") or [])
    dealbreakers = unique(p["constraints"].get("dealbreakers") or [])
    negatives = []
    for word in dealbreakers:
        low = word.lower()
        if "外包" in low or "派遣" in low:
            negatives.extend(["-外包", "-派遣"])
        if "996" in low:
            negatives.append('-"996"')
    # The platform list is curated; unknown channels are added by the agent only
    # after checking the page actually exists.
    links = []
    for item in platforms_for(jt):
        template = item.get("search") or ""
        query = " ".join(titles[:2])
        if template.startswith("http"):
            links.append({"id": item["id"], "name": item["name"], "url": template.replace(
                "{query}", _quote(query)), "best_for": item.get("best_for", ""),
                "access": item.get("access", ""), "tips": item.get("tips", "")})
        else:
            links.append({"id": item["id"], "name": item["name"], "url": item.get("base", ""),
                          "best_for": item.get("best_for", ""), "access": item.get("access", ""),
                          "tips": item.get("tips", "")})
    queries = []
    for title in titles[:3]:
        base = "%s %s" % (title, city_text)
        queries.append({"purpose": "综合搜索：确认岗位是否存在", "query": compact(base)})
        if industries:
            queries.append({"purpose": "行业限定搜索", "query": compact("%s %s %s" % (title, industries[0], city_text))})
        if skills:
            queries.append({"purpose": "技能限定搜索", "query": compact("%s %s %s" % (title, skills[0], city_text))})
    site_pairs = [("BOSS直聘", "zhipin.com"), ("智联招聘", "zhaopin.com"),
                  ("前程无忧", "51job.com"), ("猎聘", "liepin.com")]
    if jt in ("campus", "intern"):
        site_pairs = [("应届生求职网", "yingjiesheng.com"), ("实习僧", "shixiseng.com"),
                      ("牛客网", "nowcoder.com"), ("BOSS直聘", "zhipin.com")]
    for name, host in site_pairs:
        queries.append({"purpose": "站内检索：%s" % name,
                        "query": compact("%s %s site:%s %s" % (titles[0], city_text, host, " ".join(negatives)))})
    if jt == "campus":
        queries.append({"purpose": "高校就业网与宣讲会",
                        "query": compact("%s %s 校园招聘 宣讲会 site:edu.cn" % (titles[0], city_text))})
        queries.append({"purpose": "国企校招",
                        "query": compact("%s %s 校园招聘 国企" % (titles[0], city_text))})
    if jt == "public_sector":
        queries = [q for q in queries if q["purpose"] != "综合搜索：确认岗位是否存在"]
        queries.extend([
            {"purpose": "国考/省考公告", "query": compact("公务员 招考公告 %s 报名" % city_text)},
            {"purpose": "事业单位公开招聘", "query": compact("事业单位 公开招聘 %s %s" % (city_text, titles[0]))},
            {"purpose": "军队文职", "query": "军队文职 招考公告 报名"},
            {"purpose": "基层项目", "query": compact("三支一扶 西部计划 社区工作者 %s" % city_text)},
        ])
    if company_types:
        label_map = {"foreign": "外企", "private": "民营企业", "state_owned": "国企", "soe": "国企",
                     "joint_venture": "合资", "public_institution": "事业单位",
                     "government": "政府机关", "ngo": "公益组织", "startup": "创业公司"}
        for ctype in company_types[:3]:
            label = label_map.get(ctype, ctype)
            if label and any(c in ("外企", "国企", "合资") for c in (label,)):
                queries.append({"purpose": "%s专项" % label,
                                "query": compact("%s %s %s 招聘" % (label, titles[0], city_text))})
    seen, deduped = set(), []
    for q in queries:
        if q["query"] and q["query"] not in seen:
            seen.add(q["query"])
            deduped.append(q)
    plan = {
        "job_type": jt,
        "job_type_label": JOB_TYPE_LABELS.get(jt, jt),
        "titles": titles,
        "cities": cities,
        "industries": industries,
        "skills": skills,
        "platforms": links,
        "queries": deduped[:max_queries],
        "total_queries": len(deduped),
        "protocol": [
            "先用 2-3 条综合查询确认岗位真实存在，再进平台站内搜索",
            "每条岗位记录标题、公司全称、地点、薪资原文、发布/截止时间、链接与来源",
            "同一岗位多平台出现时合并为一条，保留官方投递链接",
            "投递前确认仍在招、公司主体与官网一致；不把过期或无法验证的岗位推荐给用户",
            "搜不到时如实说明渠道限制，不虚构岗位、薪资或公司信息",
        ],
        "warnings": [],
    }
    if not cities:
        plan["warnings"].append("未填写目标城市：先补 locations，否则搜索结果会分散")
    if not p["job_search"].get("target_titles"):
        plan["warnings"].append("未填写目标岗位：先用现有经历生成 3 个候选方向再搜")
    return plan


def render_search_plan(plan):
    lines = ["## 检索计划（%s）" % plan.get("job_type_label", ""), ""]
    lines.append("- 目标岗位：%s" % "、".join(plan.get("titles") or []))
    lines.append("- 目标城市：%s" % ("、".join(plan.get("cities") or []) or "未填写"))
    if plan.get("skills"):
        lines.append("- 可用的技能限定词：%s" % "、".join(plan["skills"]))
    if plan.get("warnings"):
        for w in plan["warnings"]:
            lines.append("- 注意：%s" % w)
    lines.append("")
    lines.append("### 检索式")
    lines.append("")
    for q in plan.get("queries") or []:
        lines.append("- `%s` — %s" % (q["query"], q["purpose"]))
    lines.append("")
    lines.append("### 平台入口")
    lines.append("")
    for item in plan.get("platforms") or []:
        extra = ("（%s）" % item["access"]) if item.get("access") else ""
        lines.append("- [%s](%s) — %s%s" % (item["name"], item["url"],
                                            item.get("best_for", ""), extra))
    lines.append("")
    lines.append("### 执行纪律")
    lines.append("")
    for rule in plan.get("protocol") or []:
        lines.append("- %s" % rule)
    return "\n".join(lines).strip() + "\n"


def channel_checklist(job_type="experienced"):
    common = [
        "官方渠道优先：企业官网 careers 页 / 官方公众号 / 官方招聘平台账号",
        "核对岗位发布时间与截止时间，优先 30 天内发布",
        "核对工作地点与岗位归属主体（总部/分公司/外包）",
        "记录 HR 或团队成员的公开联系方式，便于后续跟进",
    ]
    if job_type == "campus":
        return common + [
            "学校就业信息网与宣讲会日历（本校 + 目标城市高校）",
            "应届生求职网、牛客网、实习僧；关注提前批与暑期实习转正",
            "国企/央企校招统一入口（国聘、国资委专题）与地方人才引进",
            "三方协议、违约金、落户与档案接收政策提前问清",
        ]
    if job_type == "public_sector":
        return common + [
            "国家公务员局专题（国考）、各省人事考试网（省考）",
            "人社厅/人社局事业单位公开招聘公告、军队人才网",
            "三支一扶、西部计划、社区工作者、选调生等基层项目",
            "报名条件、专业目录、服务期、体检与政审要求逐条核对",
        ]
    return common + [
        "企业官网直招与官方公众号（最可靠）",
        "BOSS直聘/智联/前程无忧/猎聘站内搜索，注意代招与派遣标注",
        "国聘与国资委专题（国企/央企）、地方人才集团",
        "LinkedIn / Indeed / Glassdoor（外企与海外岗位）",
    ]


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. Search links are generated from a curated catalog and URL-quoted; the
# module never claims to have searched. The agent performs retrieval with its own
# tools and must record real URLs, so an empty result stays empty instead of being
# padded with invented postings.
