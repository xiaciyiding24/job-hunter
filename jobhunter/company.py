# -*- coding: utf-8 -*-
"""Evidence-based employer background check.

The engine does not crawl. It evaluates evidence the agent or user collected,
keeps unknown dimensions unknown, and never turns a blank search into "clean".
"""
from __future__ import annotations

import math
import re

from .util import compact, data_dir, load_json, norm_text, parse_date, today_iso

_TAXONOMY = None
_PLATFORMS = None


def _taxonomy():
    global _TAXONOMY
    if _TAXONOMY is None:
        _TAXONOMY = load_json(data_dir() / "company_risk_taxonomy.json", {}) or {}
    return _TAXONOMY


def _platforms():
    global _PLATFORMS
    if _PLATFORMS is None:
        raw = load_json(data_dir() / "platforms.json", {}) or {}
        _PLATFORMS = {p["id"]: p for p in raw.get("platforms", []) if p.get("id")}
    return _PLATFORMS


def company_types():
    return _taxonomy().get("company_types", {})


def dimensions():
    return _taxonomy().get("dimensions", [])


def checklist(company_type="unknown", company=""):
    tax = _taxonomy()
    types = tax.get("company_types", {})
    info = types.get(company_type) or types.get("unknown") or {}
    base = [
        "用公司全称在「国家企业信用信息公示系统」核对：存续状态、统一社会信用代码、法定代表人、注册资本、股东、注册地址、经营范围、行政处罚、经营异常",
        "核对招聘主体与合同主体是否一致；分公司/子公司/项目部要分别查",
        "在「信用中国」核对失信被执行人、重大税收违法、行政处罚",
        "在「中国执行信息公开网」核对被执行人、失信、限制高消费",
        "在「中国裁判文书网」检索劳动争议、合同纠纷、知识产权纠纷（注意不公开文书不代表没有）",
        "核对办公地址与面试地址是否真实；线上面试确认对方公司域名邮箱",
        "确认岗位在官网/官方公众号仍在招，薪资、地点、汇报线与招聘信息一致",
        "入职前拿到书面 offer：主体、岗位、薪资结构、试用期、社保公积金、工作地点、报到时间",
    ]
    source_gaps = ["裁判文书不公开", "招聘平台登录墙", "社交平台匿名爆料无法独立核实"]
    return {
        "company": company,
        "company_type": company_type,
        "type_name": info.get("name", company_type),
        "base_checks": base,
        "extra_checks": info.get("extra_checks", []),
        "must_ask": info.get("must_ask", []),
        "sources": info.get("sources", []),
        "source_links": verification_links(info.get("sources", [])),
        "red_lines": [v.get("label") for v in tax.get("vetoes", [])],
        "source_gaps": source_gaps,
        "note": "背调只能降低不确定性，不能保证公司没有问题；无信号必须写'未检出'，不能写'安全'。",
    }


def verification_links(source_ids):
    out = []
    seen = set()
    for sid in source_ids or []:
        p = _platforms().get(sid)
        if not p or sid in seen:
            continue
        seen.add(sid)
        out.append({"id": sid, "name": p.get("name", sid), "url": p.get("base", ""),
                    "how": p.get("search", ""), "access": p.get("access", ""),
                    "tips": p.get("tips", "")})
    return out


NEGATION_MARKERS = ("未检出", "未发现", "未见", "不存在", "没有发现",
                    "无重大", "未受到", "未被", "无任何")


def _negated(text, keyword):
    """True when every occurrence of the keyword sits inside an absence statement."""
    hay = norm_text(text)
    needle = norm_text(keyword)
    start = 0
    seen = False
    while True:
        idx = hay.find(needle, start)
        if idx < 0:
            return seen
        window = hay[max(0, idx - 18):idx]
        if not any(marker in window for marker in NEGATION_MARKERS):
            return False
        seen = True
        start = idx + len(needle)


def _all_text(evidence):
    facts = evidence.get("facts") or {}
    parts = []
    for key, value in facts.items():
        if isinstance(value, (list, tuple)):
            parts.extend(str(x) for x in value)
        elif isinstance(value, dict):
            parts.extend(str(x) for x in value.values())
        else:
            parts.append(str(value))
    for review in evidence.get("reviews") or []:
        if isinstance(review, dict):
            parts.append(str(review.get("text", "")))
        else:
            parts.append(str(review))
    parts.append(str(evidence.get("notes", "")))
    return norm_text(" ".join(parts))


def _review_confidences(evidence):
    out = []
    for review in evidence.get("reviews") or []:
        if isinstance(review, dict):
            try:
                conf = float(review.get("confidence", 0.5))
            except (TypeError, ValueError):
                conf = 0.5
            out.append((str(review.get("text", "")), max(0.1, min(1.0, conf))))
        else:
            out.append((str(review), 0.5))
    return out


def _explicit_signals(evidence):
    out = {}
    for item in evidence.get("signals") or []:
        if isinstance(item, str):
            out[item] = {"confidence": 0.8, "evidence": "用户/调查员标注"}
        elif isinstance(item, dict) and item.get("id"):
            try:
                conf = float(item.get("confidence", 0.8))
            except (TypeError, ValueError):
                conf = 0.8
            out[item["id"]] = {"confidence": max(0.1, min(1.0, conf)),
                               "evidence": compact(item.get("evidence", "调查员标注"))}
    return out


def _fact_signals(evidence):
    """Derive a few high-value signals from structured facts only."""
    facts = evidence.get("facts") or {}
    derived = {}
    status = norm_text(facts.get("business_status", ""))
    if any(x in status for x in ("注销", "吊销", "停业", "经营异常")):
        derived["entity_abnormal"] = {"confidence": 0.9, "evidence": "工商状态：%s" % status}
    if facts.get("dishonest") is True:
        derived["dishonest"] = {"confidence": 0.95, "evidence": "失信被执行人记录"}
    for key in ("social_insurance_count", "claimed_employees"):
        try:
            facts[key] = int(facts[key])
        except (TypeError, ValueError, KeyError):
            pass
    sic = facts.get("social_insurance_count")
    claimed = facts.get("claimed_employees")
    if isinstance(sic, int) and isinstance(claimed, int) and claimed > 0:
        ratio = sic / float(claimed)
        if sic == 0:
            derived["social_insurance_missing"] = {"confidence": 0.9, "evidence": "参保人数为 0（宣称 %d 人）" % claimed}
        elif ratio < 0.5:
            derived["social_insurance_min_base"] = {"confidence": 0.7, "evidence": "参保 %d 人 / 宣称 %d 人" % (sic, claimed)}
    labor = facts.get("labor_lawsuits")
    try:
        labor = int(labor)
    except (TypeError, ValueError):
        labor = None
    if labor is not None and labor >= 5:
        derived["labor_lawsuits_high"] = {"confidence": 0.75, "evidence": "劳动争议案件 %d 起（公开文书口径）" % labor}
    try:
        delay = int(facts.get("salary_delay_months") or 0)
    except (TypeError, ValueError):
        delay = 0
    if delay > 0:
        derived["salary_delay"] = {"confidence": 0.8, "evidence": "拖欠/缓发 %d 个月" % delay}
    hours = norm_text(facts.get("work_schedule", ""))
    if "996" in hours or "大小周" in hours or "单休" in hours:
        derived["996"] = {"confidence": 0.9, "evidence": "工时制度：%s" % hours}
    return derived


def assess(evidence):
    evidence = evidence or {}
    tax = _taxonomy()
    dims = tax.get("dimensions", [])
    sev_factor = tax.get("severity_factors", {"high": 1.0, "medium": 0.6, "low": 0.3})
    veto_ids = {v["id"] for v in tax.get("vetoes", [])}
    text = _all_text(evidence)
    reviews = _review_confidences(evidence)
    explicit = _explicit_signals(evidence)
    explicit.update({k: v for k, v in _fact_signals(evidence).items() if k not in explicit})
    source_status = {}
    for src in evidence.get("sources") or []:
        if isinstance(src, dict) and src.get("name"):
            source_status[src["name"]] = compact(src.get("result", "checked"))

    dim_results = []
    total_raw = 0.0
    all_findings = []
    veto_hits = []
    for dim in dims:
        matched = []
        positive = []
        unknown_reason = ""
        for sig in dim.get("signals", []):
            hit = None
            if sig["id"] in explicit:
                hit = dict(sig, confidence=explicit[sig["id"]]["confidence"],
                           evidence=explicit[sig["id"]]["evidence"], source="explicit")
            else:
                for review_text, conf in reviews:
                    kw = next((k for k in sig.get("keywords", [])
                               if norm_text(k) in norm_text(review_text)
                               and not _negated(review_text, k)), None)
                    if kw:
                        hit = dict(sig, confidence=conf, evidence=compact(review_text)[:160], source="review")
                        break
                if hit is None and text:
                    for kw in sig.get("keywords", []):
                        idx = text.find(norm_text(kw))
                        if idx >= 0 and not _negated(text, kw):
                            hit = dict(sig, confidence=0.55, evidence=compact(text[max(0, idx - 30):idx + 50]),
                                       source="text")
                            break
            if hit:
                matched.append(hit)
                w = float(hit.get("weight", 1))
                sf = float(sev_factor.get(hit.get("severity", "medium"), 0.6))
                pts = w * sf * hit.get("confidence", 0.5)
                total_raw += pts
                all_findings.append({
                    "dimension": dim["name"], "id": hit["id"], "label": hit["label"],
                    "severity": hit.get("severity", "medium"), "confidence": round(hit.get("confidence", 0.5), 2),
                    "evidence": hit.get("evidence", ""), "points": round(pts, 2),
                })
                if hit["id"] in veto_ids:
                    veto_hits.append(hit)
        for pos in dim.get("positive", []):
            hit = None
            if pos["id"] in explicit:
                hit = dict(pos, confidence=explicit[pos["id"]]["confidence"],
                           evidence=explicit[pos["id"]]["evidence"], source="explicit")
            if hit is None:
                for review_text, conf in reviews:
                    kw = next((k for k in pos.get("keywords", [])
                               if norm_text(k) in norm_text(review_text)
                               and not _negated(review_text, k)), None)
                    if kw:
                        hit = dict(pos, confidence=conf, evidence=compact(review_text)[:160])
                        break
            if hit is None and text:
                for kw in pos.get("keywords", []):
                    if norm_text(kw) in text and not _negated(text, kw):
                        hit = dict(pos, confidence=0.5, evidence=kw)
                        break
            if hit:
                positive.append(hit)
                total_raw -= 0.35 * float(hit.get("weight", 1)) * hit.get("confidence", 0.5)
        total_raw = max(0.0, total_raw)
        dim_raw = sum(float(h.get("weight", 1)) * float(sev_factor.get(h.get("severity", "medium"), 0.6)) *
                      h.get("confidence", 0.5) for h in matched)
        dim_raw -= 0.35 * sum(float(p.get("weight", 1)) * p.get("confidence", 0.5) for p in positive)
        dim_raw = max(0.0, dim_raw)
        dim_score = round(100 * (1 - math.exp(-0.35 * dim_raw))) if dim_raw else 0
        known = bool(matched or positive)
        if not known:
            src_checked = [s for s in dim.get("sources", []) if s in source_status]
            unknown_reason = "已查来源均无命中（不等于没有问题）" if src_checked else "未采集到该维度证据"
        dim_results.append({
            "id": dim["id"], "name": dim["name"], "weight": dim.get("weight", 1),
            "score": dim_score, "grade": _grade_for(dim_score),
            "known": known, "signals": [h["label"] for h in matched],
            "positive": [p["label"] for p in positive],
            "unknown_reason": unknown_reason,
            "sources": dim.get("sources", []),
        })

    known_count = sum(1 for d in dim_results if d["known"])
    data_quality = round(100 * known_count / len(dim_results)) if dim_results else 0
    if veto_hits:
        overall_score = 100
        grade = "E"
    else:
        overall_score = round(100 * (1 - math.exp(-0.12 * total_raw))) if total_raw > 0 else 0
        grade = _grade_for(overall_score)
    grade_info = next((g for g in tax.get("grades", []) if g["id"] == grade), {})
    grade_cap_note = ""
    if not veto_hits and data_quality < 30:
        grade = "U"
        grade_info = {"label": "证据不足，无法评级",
                      "advice": "先补齐工商主体、社保人数、司法记录三类证据，再做判断"}
        grade_cap_note = "数据覆盖仅 %d%%，不足以给出 A–E 评级。" % data_quality
    elif not veto_hits and grade in ("A", "B") and data_quality < 50:
        grade = "C"
        grade_info = {"label": "中等风险（证据不足，降级）",
                      "advice": "可继续沟通，但签约前必须补齐未查维度"}
        grade_cap_note = "原始风险分不高，但数据覆盖仅 %d%%，按 C 级保守处理。" % data_quality
    all_findings.sort(key=lambda x: x["points"], reverse=True)
    unknown_dims = [d["name"] for d in dim_results if not d["known"]]
    source_gaps = []
    for src in evidence.get("sources") or []:
        if isinstance(src, dict) and src.get("result") in ("blocked", "unavailable", "not_checked"):
            source_gaps.append("%s：%s" % (src.get("name", "来源"), src.get("result")))
    if not evidence.get("sources"):
        source_gaps.append("未提供来源清单；结论只能按用户粘贴材料计算")
    type_info = company_types().get(evidence.get("company_type", "unknown")) or company_types().get("unknown", {})
    questions = []
    for dim in dims:
        if any(f["dimension"] == dim["name"] for f in all_findings):
            questions.extend(dim.get("interview_questions", [])[:2])
    questions.extend(type_info.get("must_ask", []))
    questions = list(dict.fromkeys(questions))[:10]
    return {
        "company": compact(evidence.get("company", "")),
        "company_type": evidence.get("company_type", "unknown"),
        "type_name": type_info.get("name", "类型未判定"),
        "grade": grade,
        "grade_label": grade_info.get("label", ""),
        "score": overall_score,
        "advice": grade_info.get("advice", ""),
        "veto_hits": [{"id": h["id"], "label": h["label"], "evidence": h.get("evidence", "")} for h in veto_hits],
        "dimensions": dim_results,
        "findings": all_findings[:20],
        "unknown_dimensions": unknown_dims,
        "data_quality": data_quality,
        "grade_cap_note": grade_cap_note,
        "source_gaps": source_gaps,
        "interview_questions": questions,
        "method": "维度分=100×(1-exp(-0.35×加权命中))；总分=100×(1-exp(-0.12×加权命中))；一票否决直接 E。",
        "disclaimer": "本报告只对已采集证据负责。'未检出'不等于'安全'；入职前请以官方登记、书面 offer 与合同为准。",
    }


def _grade_for(score):
    for item in (_taxonomy().get("grades") or []):
        if score <= item.get("max", 100):
            return item["id"]
    return "E"


def render_checklist(data):
    lines = ["# 背调核查清单 · %s" % (data.get("company") or "（未命名公司）"), ""]
    lines.append("类型：%s" % data.get("type_name", ""))
    lines.append("口径：%s" % data.get("note", ""))
    lines += ["", "## 通用核查"]
    lines += ["- [ ] %s" % x for x in data.get("base_checks", [])]
    lines += ["", "## 类型专项"]
    lines += ["- [ ] %s" % x for x in data.get("extra_checks", [])]
    lines += ["", "## 面试必问"]
    lines += ["- [ ] %s" % x for x in data.get("must_ask", [])]
    lines += ["", "## 红线（命中即停止）"]
    lines += ["- %s" % x for x in data.get("red_lines", [])]
    if data.get("source_links"):
        lines += ["", "## 核查入口"]
        for link in data["source_links"]:
            lines.append("- %s：%s（%s）" % (link["name"], link["url"], link.get("tips", "")))
    lines += ["", "## 数据缺口（要如实告知用户）"]
    lines += ["- %s" % x for x in data.get("source_gaps", [])]
    return "\n".join(lines).strip() + "\n"


def render_assessment(data):
    lines = ["# 雇主背调 · %s" % (data.get("company") or "（未命名公司）"), ""]
    lines.append("**结论：%s 级 · %s**（风险分 %d/100；数据覆盖 %d%%）" % (
        data.get("grade"), data.get("grade_label"), data.get("score"), data.get("data_quality")))
    if data.get("veto_hits"):
        lines.append("")
        lines.append("**一票否决：**")
        for hit in data["veto_hits"]:
            lines.append("- %s（%s）" % (hit["label"], hit.get("evidence", "")))
    lines += ["", "## 维度结果"]
    lines.append("| 维度 | 风险分 | 等级 | 状态 | 命中 |")
    lines.append("|---|---|---|---|---|")
    for dim in data.get("dimensions", []):
        status = "有证据" if dim["known"] else "未检出/未知"
        hits = "、".join(dim["signals"][:3]) or "-"
        lines.append("| %s | %d | %s | %s | %s |" % (dim["name"], dim["score"], dim["grade"], status, hits))
    if data.get("findings"):
        lines += ["", "## 主要发现（按权重）"]
        for f in data["findings"][:10]:
            lines.append("- [%s/%s] %s：%s（置信度 %.2f）" % (
                f["dimension"], f["severity"], f["label"], f["evidence"], f["confidence"]))
    lines += ["", "## 未覆盖维度"]
    lines += ["- %s" % x for x in (data.get("unknown_dimensions") or ["无"])]
    lines += ["", "## 面试必问"]
    lines += ["- %s" % x for x in data.get("interview_questions", [])]
    if data.get("source_gaps"):
        lines += ["", "## 数据缺口"]
        lines += ["- %s" % x for x in data["source_gaps"]]
    lines += ["", "## 口径", data.get("method", ""), "", data.get("disclaimer", "")]
    return "\n".join(lines).strip() + "\n"


# LOGGING_AND_COMMENTS_DECISIONS
# no logging; this module is called from MCP where stdout is reserved for frames.
# The unknown-vs-clean distinction and veto list are core safety guarantees.
